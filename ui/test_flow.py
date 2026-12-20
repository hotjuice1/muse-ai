"""Run from ui after npm run build. In-process HTTP fixture, no live RunPod calls."""
import base64
import io
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch
from PIL import Image
from playwright.sync_api import sync_playwright
from fastapi.testclient import TestClient

root = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, RUNPOD_API_KEY='fake'):
    os.environ.pop('RUNPOD_INPUT_MODE', None)
    os.chdir(tmp)
    import server
    client=TestClient(server.app)
    jpg=io.BytesIO()
    Image.new('RGB',(512,720),'navy').save(jpg,'JPEG')
    result={'status':'COMPLETED','output':{'images':[{'data':base64.b64encode(jpg.getvalue()).decode()}]}}
    def serve(route):
        req=route.request
        if req.url=='http://localhost/':
            route.fulfill(path=root/'ui/dist/index.html')
            return
        assert req.url.startswith('http://localhost/api/')
        res=client.request(req.method,req.url.removeprefix('http://localhost'),content=req.post_data,
                           headers={'content-type':'application/json'})
        route.fulfill(status=res.status_code,body=res.content,content_type=res.headers['content-type'])

    with patch('runpod_client.request',return_value=result) as transport,sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path='/usr/bin/chromium', args=['--no-sandbox'])
        page=browser.new_page(viewport=dict(width=390,height=844))
        page.set_default_timeout(5000)
        page.route('**/*',serve)
        page.goto('http://localhost/')
        page.locator('nav button').nth(1).click()
        page.locator('header .primary').click()
        page.locator('form input').first.fill('Мира')
        page.get_by_label('Цвет глаз').select_option('green')
        page.locator('form .primary').click()
        page.locator('article img').first.wait_for()
        page.wait_for_function("document.querySelector('article img')?.naturalWidth===512")
        assert 'Приватный' in page.locator('article').first.inner_text()
        assert client.get('/api/gallery').json()==[]
        transport.assert_called_once()
        path,payload=transport.call_args.args
        assert path=='runsync' and set(payload['input'])=={'workflow','images'}
        graph=payload['input']['workflow']
        assert 'Green' in graph['79']['inputs']['eyes_color']
        assert graph['41']['inputs']['batch_size']==1
        assert 'Мира' not in str(payload)
        browser.close()
        print('Vue → FastAPI → simulated RunPod → private JPEG OK')
