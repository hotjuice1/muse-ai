"""One POST per explicit submission. No redirects, retries or format fallback."""
import base64
import json
from pathlib import Path
import os
import re
from urllib.request import HTTPRedirectHandler, Request, build_opener
from presets import Settings

ENDPOINT = 'iuxs4jl8r4sma3'

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None

def build(settings,seed,mode='workflow'):
    if mode=='prompt':
        return {'input': {'prompt': settings.prompt()}}
    if mode=='workflow':
        graph = settings.graph(seed)
        pose = Path(__file__).with_name('pose.png').read_bytes()
        image = {'name': graph['67']['inputs']['image'],
                 'image': base64.b64encode(pose).decode('ascii')}
        return {'input': {'workflow': graph, 'images': [image]}}
    raise ValueError('Invalid RUNPOD_INPUT_MODE')

def request(path, payload=None):
    endpoint = os.getenv('RUNPOD_IMAGE_ENDPOINT_ID', ENDPOINT)
    if not re.fullmatch(r'[a-zA-Z0-9_-]+', endpoint):
        raise ValueError('Invalid endpoint ID')
    req = Request(f'https://api.runpod.ai/v2/{endpoint}/{path}',
                  data=json.dumps(payload).encode() if payload is not None else None,
                  headers={'Authorization': 'Bearer ' + os.environ['RUNPOD_API_KEY'].strip(),
                           'Content-Type': 'application/json'})
    with build_opener(NoRedirect()).open(req, timeout=120 if payload else 30) as response:
        return json.load(response)

def submit(settings,seed):
    return request('runsync',build(settings,seed,os.getenv('RUNPOD_INPUT_MODE','workflow')))

def status(job_id):
    if not isinstance(job_id,str) or not re.fullmatch(r'[a-zA-Z0-9_-]{1,160}',job_id):
        raise ValueError('Invalid job ID')
    return request('status/'+job_id)

if __name__ == '__main__':
    import sys
    settings = Settings(portrait=True,hair='auburn',place='studio',eyes='green')
    print(json.dumps(build(settings,42,'prompt' if '--prompt' in sys.argv else 'workflow'),indent=2))
