import json
import unittest
from unittest.mock import patch
import runpod_client as api

class Contract(unittest.TestCase):
    def test_remix(self):
        a,b = [api.build("copper bob", place, "portrait", 42)["input"]["workflow"]
               for place in ("Paris", "Rome")]
        self.assertIn("Paris", a["2"]["inputs"]["text"])
        self.assertIn("Rome", b["2"]["inputs"]["text"])
        self.assertEqual([k for k in a if a[k]!=b[k]], ["2"])
        for node in a.values():
            for value in node["inputs"].values():
                if isinstance(value,list):
                    self.assertIn(value[0], a)

    def test_invalid(self):
        with self.assertRaises(ValueError):
            api.status("../run")
        with self.assertRaises(ValueError):
            api.build("a", "b", "c", -1)

    @patch.dict("os.environ", RUNPOD_IMAGE_ENDPOINT_ID="demo", RUNPOD_API_KEY="fake")
    @patch("runpod_client.urlopen")
    def test_transport(self, mock):
        stream = mock.return_value.__enter__.return_value
        stream.read.side_effect = [b'{"id":"job-1"}', b'{"status":"COMPLETED"}']
        job = api.submit("a","b","c",1)
        self.assertEqual(api.status(job)["status"],"COMPLETED")
        post,get = [call.args[0] for call in mock.call_args_list]
        self.assertEqual(post.full_url,"https://api.runpod.ai/v2/demo/run")
        self.assertEqual(json.loads(post.data)["input"]["workflow"]["5"]["inputs"]["seed"],1)
        self.assertEqual(get.get_method(),"GET")
        self.assertTrue(get.full_url.endswith("/status/job-1"))
