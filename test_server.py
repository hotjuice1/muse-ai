from unittest import TestCase
from unittest.mock import patch
from tempfile import TemporaryDirectory
from fastapi.testclient import TestClient
import server as s

class Privacy(TestCase):
    def test_isolation(self):
        with TemporaryDirectory() as t, patch.object(s,'DB',t+'/db'), patch.dict(s.os.environ,RUNPOD_API_KEY='fake',RUNPOD_IMAGE_ENDPOINT_ID='test'), patch.object(s.worker,'submit',side_effect=['a','b','c']),patch.object(s.worker,'status') as status:
            s.init()
            owner,other=TestClient(s.app),TestClient(s.app)
            buf=s.io.BytesIO()
            s.Image.new('RGB',(16,16)).save(buf,'PNG')
            status.return_value={'status':'COMPLETED','output':{'images':[{'data':s.base64.b64encode(buf.getvalue()).decode()}]}}
            for job,private,portrait in [('a',True,False),('b',False,True),('c',False,False)]:
                payload=dict(name='A',hair='black',place='studio',private=private,portrait=portrait)
                self.assertEqual(owner.post('/api/jobs',json=payload).json()['id'],job)
                self.assertEqual(other.get('/api/jobs/'+job).status_code,404)
                self.assertEqual(owner.get('/api/jobs/'+job).json()['state'],'ready')
                self.assertEqual(owner.get('/api/image/'+job).status_code,200)
            self.assertEqual(other.get('/api/gallery').json(),[])
            s.query('UPDATE jobs SET approved=1')
            self.assertEqual(other.get('/api/gallery').json(),[{'id':'c','p':'A'}])
            for job in ['a','b']:
                self.assertEqual(other.get('/api/image/'+job).status_code,404)
