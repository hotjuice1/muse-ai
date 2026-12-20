import base64
from pathlib import Path
import json
import unittest
from unittest.mock import patch
import runpod_client as api
from presets import Settings

class Contract(unittest.TestCase):
    def setUp(self):
        self.p = Settings(portrait=True,hair='auburn',place='studio',eyes='green')

    def test_graph(self):
        graph=api.build(self.p,42,'workflow')['input']['workflow']
        self.assertEqual(graph['79']['inputs']['hair_color'],'Auburn')
        self.assertEqual(graph['80']['inputs']['settings1'],['79',0])
        self.assertEqual(graph['41']['inputs']['batch_size'],1)
        self.assertEqual(graph['45']['inputs']['text'],['80',0])
        self.assertEqual(graph['44']['inputs']['seed'],42)
        self.assertEqual(graph['67']['inputs']['image'],'pose.png')
        scene=graph['80']['inputs']
        for field in ('spaceship_background','spaceship_environment','spaceship_lighting'):
            self.assertEqual(scene[field],'-')
        self.assertEqual(scene['engine_glow_intensity'],'moderate')
        self.assertEqual(scene['scene_color_palette'],'None/Natural')
        for node in graph.values():
            for value in node['inputs'].values():
                if isinstance(value,list):
                    self.assertIn(value[0],graph)

    def test_invalid(self):
        with self.assertRaises(ValueError): api.status('../run')
        with self.assertRaises(ValueError): self.p.graph(-1)
        with self.assertRaises(ValueError): Settings(portrait=True,hair='black',place='city',age=17)
        with self.assertRaises(ValueError): api.build(self.p,0,'auto')

    @patch.dict('os.environ',{'RUNPOD_API_KEY':'fake'},clear=True)
    @patch('runpod_client.build_opener')
    def test_transport(self,opener):
        send=opener.return_value.open
        send.return_value.__enter__.return_value.read.return_value=b'{"id":"job-1","status":"COMPLETED"}'
        self.assertEqual(api.submit(self.p,1)['status'],'COMPLETED')
        send.assert_called_once()
        post=send.call_args.args[0]
        self.assertEqual(post.full_url,'https://api.runpod.ai/v2/iuxs4jl8r4sma3/runsync')
        self.assertEqual(post.get_header('Authorization'),'Bearer fake')
        payload=json.loads(post.data)['input']
        self.assertEqual(payload['workflow'],self.p.graph(1))
        pose,=payload['images']
        self.assertEqual(pose['name'],payload['workflow']['67']['inputs']['image'])
        self.assertEqual(base64.b64decode(pose['image'],validate=True),Path('pose.png').read_bytes())
        self.assertEqual(api.build(self.p,1,'prompt'),{'input':{'prompt':self.p.prompt()}})
        self.assertIn('green eyes',self.p.prompt())
        send.side_effect=TimeoutError
        with self.assertRaises(TimeoutError): api.submit(self.p,1)
        self.assertEqual(send.call_count,2)
