import base64
import io
from unittest import TestCase
from unittest.mock import patch
from tempfile import TemporaryDirectory
from fastapi.testclient import TestClient
import server as s

class Integration(TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        for ctx in (patch.object(s,'DB',temp.name+'/db'),patch.dict(s.os.environ,RUNPOD_API_KEY='fake')):
            ctx.start()
            self.addCleanup(ctx.stop)
        s.init()
        self.owner,self.other=TestClient(s.app),TestClient(s.app)
        buf=io.BytesIO()
        s.Image.new('RGB',(16,16)).save(buf,'PNG')
        self.image=base64.b64encode(buf.getvalue()).decode()
        self.completed={'status':'COMPLETED','output':{'images':[{'data':self.image}]}}
        self.data=dict(name='A',hair='black',place='studio',private=False,portrait=False)

    @patch.object(s.worker,'status')
    @patch.object(s.worker,'submit')
    def test_isolation(self,submit,status):
        submit.return_value=self.completed
        ids=[]
        for private,portrait in [(True,False),(False,True),(False,False)]:
            payload=dict(self.data,private=private,portrait=portrait)
            reply=self.owner.post('/api/jobs',json=payload).json()
            job=reply['id']
            ids.append(job)
            self.assertEqual(self.other.get('/api/jobs/'+job).status_code,404)
            self.assertEqual(self.owner.get('/api/jobs/'+job).json()['state'],'ready')
            self.assertEqual(self.owner.get('/api/image/'+job).status_code,200)
        status.assert_not_called()
        self.assertEqual(self.other.get('/api/gallery').json(),[])
        s.query('UPDATE jobs SET approved=1')
        self.assertEqual([x['id'] for x in self.other.get('/api/gallery').json()],ids[2:])
        for job in ids[:2]:
            self.assertEqual(self.other.get('/api/image/'+job).status_code,404)

    @patch.object(s.worker,'status')
    @patch.object(s.worker,'submit')
    def test_queued(self,submit,status):
        submit.return_value={'status':'IN_QUEUE','id':'remote-id'}
        job=self.owner.post('/api/jobs',json=self.data).json()['id']
        status.return_value={'status':'COMPLETED','output':{'image':'data:image/png;base64,'+self.image}}
        self.assertEqual(self.owner.get('/api/jobs/'+job).json()['state'],'ready')
        status.assert_called_once_with('remote-id')
        submit.assert_called_once()

    @patch.object(s.worker,'submit')
    def test_no_retry(self,submit):
        for i,err in enumerate([TimeoutError(),s.HTTPError('url',403,'forbidden',{},None)]):
            submit.side_effect=err
            payload=dict(self.data,request_id=str(i)*32)
            self.assertEqual(self.owner.post('/api/jobs',json=payload).status_code,502)
            self.assertEqual(self.owner.post('/api/jobs',json=payload).status_code,409)
        self.assertEqual(submit.call_count,2)

    @patch.object(s.worker,'submit')
    def test_validation(self,submit):
        self.assertEqual(self.owner.post('/api/jobs',json=dict(self.data,age=15)).status_code,422)
        with patch.dict(s.os.environ,RUNPOD_API_KEY=''):
            self.assertEqual(self.owner.post('/api/jobs',json=self.data).status_code,503)
        submit.assert_not_called()
