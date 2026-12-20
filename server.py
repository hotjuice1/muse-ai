"""Local development server. Never expose a paid endpoint without auth and quotas."""
import os
import secrets
import sqlite3
from contextlib import closing
from urllib.error import HTTPError

from fastapi import FastAPI, Request, Response, HTTPException
from fastapi.responses import FileResponse
from pydantic import Field, StrictBool
from PIL import Image

import runpod_client as worker
from images import decode
from presets import Settings

app = FastAPI()
DB = 'muse.sqlite'

def query(sql, params=()):
    with closing(sqlite3.connect(DB)) as db, db:
        db.row_factory = sqlite3.Row
        return [dict(row) for row in db.execute(sql, params)]

def init():
    query('''CREATE TABLE IF NOT EXISTS jobs(
        id TEXT PRIMARY KEY, owner TEXT, name TEXT, portrait INTEGER,
        hidden INTEGER, state TEXT, image BLOB, approved INTEGER DEFAULT 0)''')
    columns = {row['name'] for row in query('PRAGMA table_info(jobs)')}
    for name, kind in [('hair','TEXT'),('place','TEXT'),('age','INTEGER'),('length','TEXT'),
                       ('eyes','TEXT'),('light','TEXT'),('remote','TEXT')]:
        if name not in columns:
            query(f'ALTER TABLE jobs ADD COLUMN {name} {kind}')
    # Legacy asynchronous jobs used the RunPod ID as the primary key.
    query("UPDATE jobs SET remote=id WHERE state='pending' AND remote IS NULL")
init()

@app.middleware('http')
async def session(req:Request, call_next):
    req.state.uid = req.cookies.get('muse') or secrets.token_hex(32)
    res = await call_next(req)
    res.set_cookie('muse', req.state.uid, httponly=True, samesite='strict',max_age=2592000)
    res.headers['Cache-Control']='no-store'
    return res

@app.get('/')
def home():
    return FileResponse('ui/dist/index.html')

class Job(Settings):
    name: str = Field(min_length=1,max_length=60,pattern=r'\S')
    private: StrictBool
    request_id: str = Field(default_factory=lambda:secrets.token_hex(16),pattern=r'^[a-f0-9]{32}$')

def finish(job,result):
    state = result.get('status')
    if state in ('IN_QUEUE','IN_PROGRESS') and result.get('id'):
        query("UPDATE jobs SET state='pending',remote=? WHERE id=?",(result['id'],job))
        return {'state':'pending'}
    if state=='COMPLETED':
        try:
            image=decode(result.get('output'))
        except (ValueError,OSError,Image.DecompressionBombError):
            query("UPDATE jobs SET state='invalid_image' WHERE id=?",(job,))
            return {'state':'invalid_image'}
        query("UPDATE jobs SET image=?,state='ready' WHERE id=?",(image,job))
        return {'state':'ready'}
    state='failed' if state in ('FAILED','CANCELLED','TIMED_OUT') else 'unknown'
    query('UPDATE jobs SET state=? WHERE id=?',(state,job))
    return {'state':state}

@app.post('/api/jobs')
def create(data:Job,request:Request):
    if not os.getenv('RUNPOD_API_KEY','').strip():
        raise HTTPException(503,'На сервере не настроен ключ RunPod')
    if os.getenv('RUNPOD_INPUT_MODE','workflow') not in ('prompt','workflow'):
        raise HTTPException(503,'Проверьте RUNPOD_INPUT_MODE')
    job=data.request_id
    # Reserve the action before any network I/O, including concurrent or repeated POSTs.
    try:
        query("""INSERT INTO jobs(id,owner,name,portrait,hidden,state,hair,place,age,length,eyes,light)
                 VALUES(?,?,?,?,?,'sending',?,?,?,?,?,?)""",
              (job,request.state.uid,data.name,data.portrait,data.private or data.portrait,
               data.hair,data.place,data.age,data.length,data.eyes,data.light))
    except sqlite3.IntegrityError:
        raise HTTPException(409,'Этот запрос уже отправлен. Проверьте «Мои кадры».')
    try:
        result=worker.submit(data,secrets.randbits(48))
        if not isinstance(result,dict):
            raise ValueError('Invalid response')
    except HTTPError as exc:
        state='denied' if exc.code in (401,403) else 'unknown'
        query('UPDATE jobs SET state=? WHERE id=?',(state,job))
        if state=='denied':
            raise HTTPException(502,f'RunPod отказал в доступе ({exc.code}). Проверьте права ключа.')
        raise HTTPException(502,f'RunPod HTTP {exc.code}. Не повторяйте запрос до проверки в панели.')
    except (OSError,ValueError):
        query("UPDATE jobs SET state='unknown' WHERE id=?",(job,))
        raise HTTPException(502,'Статус неизвестен. Проверьте задание в RunPod перед повтором.')
    return {'id':job,**finish(job,result)}

@app.get('/api/jobs/{job}')
def status(job:str,request:Request):
    rows=query('SELECT state,remote FROM jobs WHERE id=? AND owner=?',(job,request.state.uid))
    if not rows: raise HTTPException(404)
    if rows[0]['state']!='pending':
        return {'state':rows[0]['state']}
    if not os.getenv('RUNPOD_API_KEY'):
        raise HTTPException(503,'Нет ключа RunPod')
    remote=rows[0]['remote']
    try:
        result=worker.status(remote)
        if not isinstance(result,dict) or result.get('id',remote)!=remote:
            raise ValueError('Invalid response')
    except (OSError,ValueError):
        raise HTTPException(502,'Не удалось получить статус RunPod')
    return finish(job,dict(result,id=remote))

PUBLIC="state='ready' AND hidden=0 AND portrait=0 AND approved=1 AND image IS NOT NULL"
@app.get('/api/gallery')
def gallery():
    return query('SELECT id,name AS p,hair,place,age,length,eyes,light FROM jobs WHERE '+PUBLIC+' ORDER BY rowid DESC')

@app.get('/api/mine')
def mine(request:Request):
    return query('SELECT id,name AS p,portrait,state,hidden,hair,place,age,length,eyes,light FROM jobs WHERE owner=? ORDER BY rowid DESC',(request.state.uid,))

@app.get('/api/image/{job}')
def image(job:str,request:Request):
    rows=query("SELECT image FROM jobs WHERE id=? AND state='ready' AND (owner=? OR ("+PUBLIC+"))",(job,request.state.uid))
    if not rows: raise HTTPException(404)
    return Response(rows[0]['image'],media_type='image/jpeg')
