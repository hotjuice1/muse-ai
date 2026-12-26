import base64
import io
import json
import unittest
from unittest.mock import patch

from PIL import Image

import runpod_client as api
from presets import CAT, ROOT, Settings, options


class Contract(unittest.TestCase):
    def setUp(self):
        self.p = Settings.character({"hair_color": "Auburn", "age": 30})
        self.image = (ROOT / "ui/src/sample.png").read_bytes()

    def check_graph(self, data):
        graph = data["workflow"]
        visited = set()

        def visit(key, ancestors):
            self.assertNotIn(key, ancestors)
            visited.add(key)
            for value in graph[key]["inputs"].values():
                if isinstance(value, list):
                    visit(value[0], ancestors | {key})

        visit("95", set())
        self.assertEqual(visited, set(graph))
        self.assertEqual(
            len([v for v in graph.values() if v["class_type"] == "SaveImage"]), 1
        )
        self.assertEqual(
            [x["name"] for x in data.get("images", [])],
            [
                n["inputs"]["image"]
                for n in graph.values()
                if n["class_type"] == "LoadImage"
            ],
        )
        self.assertEqual(graph["79"]["inputs"]["hair_color"], "Auburn")
        self.assertEqual(graph["80"]["inputs"]["settings1"], ["81", 0])
        self.assertEqual(graph["81"]["inputs"]["settings_in"], ["79", 0])
        self.assertEqual(
            set(graph["81"]["inputs"]), set(CAT["fashionKeys"]) | {"settings_in"}
        )
        self.assertEqual(len(graph["80"]["inputs"]), 33)
        self.assertEqual(graph["80"]["inputs"]["engine_glow_intensity"], "moderate")
        if "98" in graph:
            original = json.loads((ROOT / "face_swap_workflow.json").read_text())
            for key in ("98", "88", "45", "47"):
                self.assertEqual(graph[key], original[key])
            for node in graph.values():
                self.assertIn("class_type", node)
                self.assertFalse(any(k.startswith("UNKNOWN") for k in node["inputs"]))
        else:
            self.assertEqual(graph["45"]["inputs"]["text"], ["80", 0])
        self.assertEqual(graph["44"]["inputs"]["seed"], 42)

    def test_portrait(self):
        data = api.build(self.p, 42)["input"]
        self.check_graph(data)
        self.assertEqual(data["workflow"]["41"]["inputs"]["batch_size"], 1)
        self.assertEqual(
            base64.b64decode(data["images"][0]["image"]),
            (ROOT / "pose.png").read_bytes(),
        )

    def test_reference(self):
        for shot in ("close-up", "medium close up", "medium", "full"):
            settings = Settings.photo(
                self.p.person,
                {"dresses": "Shirt dress"},
                {"camera_shot": shot},
                self.image,
            )
            data = api.build(settings, 42)["input"]
            self.check_graph(data)
            graph = data["workflow"]
            self.assertEqual(graph["81"]["inputs"]["tops"], "-")
            self.assertEqual(graph["44"]["inputs"]["latent_image"], ["41", 0])
            self.assertEqual(graph["98"]["class_type"], "ReActorFaceSwap")
            self.assertEqual(graph["98"]["inputs"]["input_image"], ["66", 0])
            self.assertEqual(graph["98"]["inputs"]["source_image"], ["99", 0])
            self.assertEqual(graph["98"]["inputs"]["swap_model"], "inswapper_128.onnx")
            self.assertEqual(graph["90"]["inputs"]["image"], ["98", 0])
            self.assertEqual(graph["95"]["inputs"]["images"], ["90", 0])
            self.assertIn("fully clothed", graph["80"]["inputs"]["prompt_prefix"])
            self.assertIn("nudity", graph["65"]["inputs"]["text"])
            im = Image.open(io.BytesIO(base64.b64decode(data["images"][0]["image"])))
            source = Image.open(io.BytesIO(self.image)).convert("RGB")
            self.assertEqual(im.size, source.size)
            self.assertEqual(im.convert("RGB").tobytes(), source.tobytes())

    def test_no_reference(self):
        settings = Settings.photo(
            self.p.person,
            {"tops": "Blazer", "pants": "Skirt"},
            {"weather": "Rainy"},
            None,
        )
        data = api.build(settings, 42)["input"]
        self.check_graph(data)
        self.assertNotIn("images", data)
        self.assertNotIn("98", data["workflow"])
        self.assertEqual(data["workflow"]["81"]["inputs"]["dresses"], "-")
        self.assertEqual(data["workflow"]["80"]["inputs"]["weather"], "Rainy")

    def test_invalid(self):
        with self.assertRaises(ValueError):
            api.status("../run")
        with self.assertRaises(ValueError):
            self.p.graph(-1)
        for group, values in [
            ("person", {"age": 17}),
            ("person", {"age": True}),
            ("scene", {"location": "arbitrary"}),
            ("fashion", {"dresses": "unknown"}),
        ]:
            with self.assertRaises(ValueError):
                options(group, values)
        with self.assertRaises(ValueError):
            Settings.photo(
                self.p.person, {"tops": "Blazer", "dresses": "Midi dress"}, {}, None
            )

    @patch.dict("os.environ", {"RUNPOD_API_KEY": "fake"}, clear=True)
    @patch("runpod_client.build_opener")
    def test_transport(self, opener):
        send = opener.return_value.open
        send.return_value.__enter__.return_value.read.return_value = (
            b'{"id":"job-1","status":"COMPLETED"}'
        )
        payload = api.build(self.p, 42)
        self.assertEqual(api.submit(payload)["status"], "COMPLETED")
        send.assert_called_once()
        post = send.call_args.args[0]
        self.assertEqual(
            post.full_url, "https://api.runpod.ai/v2/iuxs4jl8r4sma3/runsync"
        )
        self.assertEqual(post.get_header("Authorization"), "Bearer fake")
        self.assertEqual(json.loads(post.data), payload)
        send.side_effect = TimeoutError
        with self.assertRaises(TimeoutError):
            api.submit(payload)
        self.assertEqual(send.call_count, 2)
