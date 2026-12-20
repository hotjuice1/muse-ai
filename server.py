"""Local development server. Never expose a paid endpoint without auth and quotas."""

import json
import os
import secrets
import sqlite3
from contextlib import closing
from typing import Annotated, Literal
from urllib.error import HTTPError

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from PIL import Image
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StringConstraints

import runpod_client as worker
from images import decode
from presets import CAT, ROOT, Settings

app = FastAPI()
DB = os.getenv("MUSE_DB", "muse.sqlite")


def query(sql, params=()):
    with closing(sqlite3.connect(DB)) as db, db:
        db.row_factory = sqlite3.Row
        return [dict(row) for row in db.execute(sql, params)]


def init():
    query("""CREATE TABLE IF NOT EXISTS jobs(
        id TEXT PRIMARY KEY, owner TEXT, name TEXT, portrait INTEGER,
        hidden INTEGER, state TEXT, image BLOB, approved INTEGER DEFAULT 0)""")
    columns = {row["name"] for row in query("PRAGMA table_info(jobs)")}
    for name, kind in [
        ("hair", "TEXT"),
        ("place", "TEXT"),
        ("age", "INTEGER"),
        ("length", "TEXT"),
        ("eyes", "TEXT"),
        ("light", "TEXT"),
        ("remote", "TEXT"),
        ("character_id", "TEXT"),
        ("settings", "TEXT"),
        ("use_reference", "INTEGER DEFAULT 0"),
        ("seed", "INTEGER"),
    ]:
        if name not in columns:
            query(f"ALTER TABLE jobs ADD COLUMN {name} {kind}")
    query("CREATE INDEX IF NOT EXISTS jobs_owner ON jobs(owner, portrait, state)")
    # Legacy asynchronous jobs used the RunPod ID as the primary key.
    query("UPDATE jobs SET remote=id WHERE state='pending' AND remote IS NULL")


init()


@app.middleware("http")
async def session(req: Request, call_next):
    if req.method == "POST" and req.headers.get("sec-fetch-site") == "cross-site":
        return Response(status_code=403)
    req.state.uid = req.cookies.get("muse") or secrets.token_hex(32)
    res = await call_next(req)
    if "muse" not in req.cookies:
        res.set_cookie(
            "muse",
            req.state.uid,
            httponly=True,
            secure=req.url.scheme == "https",
            samesite="strict",
            max_age=2592000,
        )
    res.headers["Cache-Control"] = "no-store"
    return res


@app.get("/")
def home():
    return FileResponse(ROOT / "ui/dist/index.html")


class Action(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    request_id: str = Field(pattern=r"^[a-f0-9]{32}$")


class Portrait(Action):
    kind: Literal["portrait"]
    name: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)
    ]
    person: dict = Field(default_factory=dict)


class Photo(Action):
    kind: Literal["photo"]
    character_id: str = Field(min_length=1, max_length=160)
    private: StrictBool
    use_reference: StrictBool
    fashion: dict
    scene: dict


def appearance(row):
    if row["settings"]:
        return json.loads(row["settings"])["person"]
    # Preserve the four legacy appearance fields for portraits made before this schema.
    eyes = {
        "green": "Natural Green",
        "blue": "Natural Blue",
        "brown": "Natural Medium Brown",
        "grey": "Natural Grey",
    }
    color = eyes.get(row["eyes"], "Natural Medium Brown")
    return Settings.character(
        {
            "hair_color": (row["hair"] or "brown").title(),
            "age": row["age"] or 30,
            "hair_length": row["length"] or "Shoulder length",
            "eyes_color": next(
                k for k in CAT["person"]["eyes_color"]["options"] if k.startswith(color)
            ),
        }
    ).person


@app.get("/api/catalog")
def catalog():
    return CAT


@app.get("/api/characters")
def characters(request: Request):
    rows = query(
        """SELECT id,name AS p,settings,hair,age,length,eyes FROM jobs
                  WHERE owner=? AND portrait=1 AND state='ready' AND image IS NOT NULL
                  ORDER BY rowid DESC""",
        (request.state.uid,),
    )
    return [{"id": r["id"], "p": r["p"], "person": appearance(r)} for r in rows]


def resolve(data, owner):
    if isinstance(data, Portrait):
        return data.name, Settings.character(data.person)
    rows = query(
        """SELECT name,settings,hair,age,length,eyes,image FROM jobs
                  WHERE id=? AND owner=? AND portrait=1 AND state='ready' AND image IS NOT NULL""",
        (data.character_id, owner),
    )
    if not rows:
        raise HTTPException(404, "Готовый портрет этого персонажа недоступен")
    source = rows[0]
    return source["name"], Settings.photo(
        appearance(source),
        data.fashion,
        data.scene,
        source["image"] if data.use_reference else None,
    )


def finish(job, result):
    state = result.get("status")
    if state in ("IN_QUEUE", "IN_PROGRESS") and result.get("id"):
        query(
            "UPDATE jobs SET state='pending',remote=? WHERE id=?", (result["id"], job)
        )
        return {"state": "pending"}
    if state == "COMPLETED":
        try:
            image = decode(result.get("output"))
            original = query(
                """SELECT parent.image, child.settings FROM jobs child
                    JOIN jobs parent ON child.character_id=parent.id AND parent.owner=child.owner
                    WHERE child.id=? AND child.use_reference=1 AND parent.portrait=1""",
                (job,),
            )
            if original:
                from reference import finish_face

                source = original[0]
                shot = json.loads(source["settings"])["scene"]["camera_shot"]
                image = finish_face(source["image"], shot, image)
        except (ValueError, OSError, Image.DecompressionBombError):
            query("UPDATE jobs SET state='invalid_image' WHERE id=?", (job,))
            return {"state": "invalid_image"}
        query("UPDATE jobs SET image=?,state='ready' WHERE id=?", (image, job))
        return {"state": "ready"}
    state = "failed" if state in ("FAILED", "CANCELLED", "TIMED_OUT") else "unknown"
    query("UPDATE jobs SET state=? WHERE id=?", (state, job))
    return {"state": state}


@app.post("/api/jobs")
def create(
    data: Annotated[Portrait | Photo, Field(discriminator="kind")], request: Request
):
    owner = request.state.uid
    job = data.request_id
    seed = secrets.randbits(48)
    try:
        name, settings = resolve(data, owner)
        if not os.getenv("RUNPOD_API_KEY", "").strip():
            raise HTTPException(503, "На сервере не настроен ключ RunPod")
        payload = worker.build(settings, seed)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    except ImportError:
        raise HTTPException(503, "На сервере не установлен OpenCV для поиска лица")
    snapshot = json.dumps(
        {
            "person": settings.person,
            "fashion": settings.fashion,
            "scene": settings.scene,
        }
    )
    try:
        query(
            """INSERT INTO jobs(id,owner,name,portrait,hidden,state,character_id,settings,use_reference,seed)
                 VALUES(?,?,?,?,?,'sending',?,?,?,?)""",
            (
                job,
                owner,
                name,
                settings.portrait,
                settings.portrait or data.private,
                None if settings.portrait else data.character_id,
                snapshot,
                settings.reference is not None,
                seed,
            ),
        )
    except sqlite3.IntegrityError:
        raise HTTPException(409, "Этот запрос уже отправлен. Проверьте «Мои кадры».")
    try:
        result = worker.submit(payload)
        if not isinstance(result, dict):
            raise TypeError("Invalid response")
    except HTTPError as exc:
        state = "denied" if exc.code in (401, 403) else "unknown"
        query("UPDATE jobs SET state=? WHERE id=?", (state, job))
        if state == "denied":
            raise HTTPException(
                502, f"RunPod отказал в доступе ({exc.code}). Проверьте права ключа."
            )
        raise HTTPException(
            502, f"RunPod HTTP {exc.code}. Не повторяйте запрос до проверки в панели."
        )
    except (OSError, ValueError, TypeError):
        query("UPDATE jobs SET state='unknown' WHERE id=?", (job,))
        raise HTTPException(
            502, "Статус неизвестен. Проверьте задание в RunPod перед повтором."
        )
    return {"id": job, **finish(job, result)}


@app.get("/api/jobs/{job}")
def status(job: str, request: Request):
    rows = query(
        "SELECT state,remote FROM jobs WHERE id=? AND owner=?", (job, request.state.uid)
    )
    if not rows:
        raise HTTPException(404)
    if rows[0]["state"] != "pending":
        return {"state": rows[0]["state"]}
    if not os.getenv("RUNPOD_API_KEY"):
        raise HTTPException(503, "Нет ключа RunPod")
    remote = rows[0]["remote"]
    try:
        result = worker.status(remote)
        if not isinstance(result, dict) or result.get("id", remote) != remote:
            raise TypeError("Invalid response")
    except (OSError, ValueError, TypeError):
        raise HTTPException(502, "Не удалось получить статус RunPod")
    return finish(job, dict(result, id=remote))


PUBLIC = (
    "state='ready' AND hidden=0 AND portrait=0 AND approved=1 AND image IS NOT NULL"
)


@app.get("/api/gallery")
def gallery():
    return query(
        "SELECT id,name AS p FROM jobs WHERE " + PUBLIC + " ORDER BY rowid DESC"
    )


@app.get("/api/mine")
def mine(request: Request):
    rows = query(
        """SELECT id,name AS p,portrait,state,hidden,approved,character_id,settings,use_reference
                  FROM jobs WHERE owner=? ORDER BY rowid DESC""",
        (request.state.uid,),
    )
    for row in rows:
        row["settings"] = json.loads(row["settings"]) if row["settings"] else {}
    return rows


@app.get("/api/image/{job}")
def image(job: str, request: Request):
    rows = query(
        "SELECT image FROM jobs WHERE id=? AND state='ready' AND (owner=? OR ("
        + PUBLIC
        + "))",
        (job, request.state.uid),
    )
    if not rows:
        raise HTTPException(404)
    return Response(rows[0]["image"], media_type="image/jpeg")
