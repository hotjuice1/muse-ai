"""Local development server. Never expose a paid endpoint without auth and quotas."""
import os, secrets, sqlite3, base64, io
from contextlib import closing
from typing import Literal
from fastapi import FastAPI, Request, Response, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, StrictBool
from PIL import Image
import runpod_client as worker

app = FastAPI()
DB = 'muse.sqlite'
def query(sql, params=()):
    with closing(sqlite3.connect(DB)) as db, db:
        db.row_factory = sqlite3.Row
        return [dict(row) for row in db.execute(sql, params)]

def init():
    query('''CREATE TABLE IF NOT EXISTS jobs(
        id TEXT PRIMARY KEY, owner TEXT, name TEXT, portrait INTEGER,
        hidden INTEGER, state TEXT, image BLOB, approved INTEGER DEFAULT 0,hair TEXT,place TEXT)''')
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

class Job(BaseModel):
    name: str = Field(min_length=1,max_length=60)
    portrait: StrictBool
    private: StrictBool
    hair: Literal['black','blonde','auburn','brown']
    place: Literal['studio','garden','city','beach']

@app.post('/api/jobs')
def create(data:Job,request:Request):
    if not all(os.getenv(k) for k in ('RUNPOD_API_KEY','RUNPOD_IMAGE_ENDPOINT_ID')):
        raise HTTPException(503,'RunPod ещё не подключён')
    try:
        job=worker.submit(data.hair+' hair, blue jacket',data.place,
                          'headshot' if data.portrait else 'medium shot',secrets.randbits(48))
    except Exception:
        raise HTTPException(502,'Ошибка отправки в RunPod')
    query("INSERT INTO jobs(id,owner,name,portrait,hidden,state,hair,place) VALUES(?,?,?,?,?,'pending',?,?)",
          (job,request.state.uid,data.name,data.portrait,data.private or data.portrait,data.hair,data.place))
    return {'id':job}

@app.get('/api/jobs/{job}')
def status(job:str,request:Request):
    rows=query('SELECT state FROM jobs WHERE id=? AND owner=?',(job,request.state.uid))
    if not rows: raise HTTPException(404)
    if rows[0]['state']!='pending': return rows[0]
    result=worker.status(job)
    state=result['status']
    if state=='COMPLETED':
        try:
            item=result['output']['images'][0]
            raw=base64.b64decode(item['data'],validate=True)
            out=io.BytesIO()
            with Image.open(io.BytesIO(raw)) as im:
                if max(im.size)>4096: raise ValueError()
                im.convert('RGB').save(out,'JPEG',quality=92)
            query("UPDATE jobs SET image=?,state='ready' WHERE id=?",(out.getvalue(),job))
            return {'state':'ready'}
        except (ValueError, KeyError, TypeError, IndexError, OSError):
            state='FAILED'
    if state in ('FAILED','CANCELLED','TIMED_OUT'):
        query("UPDATE jobs SET state='failed' WHERE id=?",(job,))
        return {'state':'failed'}
    return rows[0]

PUBLIC="state='ready' AND hidden=0 AND portrait=0 AND approved=1 AND image IS NOT NULL"
@app.get('/api/gallery')
def gallery():
    return query('SELECT id,name AS p FROM jobs WHERE '+PUBLIC+' ORDER BY rowid DESC')

@app.get('/api/mine')
def mine(request:Request):
    return query('SELECT id,name AS p,portrait,state,hidden,hair,place FROM jobs WHERE owner=? ORDER BY rowid DESC',(request.state.uid,))

@app.get('/api/image/{job}')
def image(job:str,request:Request):
    rows=query("SELECT image FROM jobs WHERE id=? AND state='ready' AND (owner=? OR ("+PUBLIC+"))",(job,request.state.uid))
    if not rows: raise HTTPException(404)
    return Response(rows[0]['image'],media_type='image/jpeg')
