import base64
import io
import secrets
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient

import server as s


class Integration(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        for ctx in (
            patch.object(s, "DB", temp.name + "/db"),
            patch.dict(s.os.environ, RUNPOD_API_KEY="fake"),
        ):
            ctx.start()
            self.addCleanup(ctx.stop)
        s.init()
        self.owner, self.other = TestClient(s.app), TestClient(s.app)
        canvas = s.Image.new("RGB", (512, 720), "grey")
        canvas.paste(s.Image.open(s.ROOT / "ui/src/sample.png"))
        buf = io.BytesIO()
        canvas.save(buf, "PNG")
        self.image = base64.b64encode(buf.getvalue()).decode()
        self.completed = {
            "status": "COMPLETED",
            "output": {"images": [{"data": self.image}]},
        }
        self.data = {
            "kind": "portrait",
            "name": "Мира",
            "person": {"age": 30, "face_shape": "Oval", "hair_color": "Auburn"},
        }

    def post(self, data, client=None):
        return (client or self.owner).post(
            "/api/jobs", json={"request_id": secrets.token_hex(16), **data}
        )

    def photo(self, source, **kwargs):
        return dict(
            {
                "kind": "photo",
                "character_id": source,
                "use_reference": True,
                "private": True,
                "fashion": {"tops": "Sweater", "tops_color": "Emerald"},
                "scene": {"weather": "Sunny"},
            },
            **kwargs,
        )

    @patch.object(s.worker, "status")
    @patch.object(s.worker, "submit")
    def test_isolation(self, submit, status):
        submit.return_value = self.completed
        portrait = self.post(self.data).json()["id"]
        source = self.owner.get("/api/characters").json()[0]
        self.assertEqual(source["id"], portrait)
        self.assertEqual(source["person"]["age"], 30)
        self.assertEqual(self.other.get("/api/characters").json(), [])
        self.assertEqual(self.post(self.photo(portrait), self.other).status_code, 404)
        self.assertEqual(
            self.post(self.photo(portrait, person={"age": 35})).status_code, 422
        )
        self.assertEqual(
            self.post(self.photo(portrait, scene={"seed": 13})).status_code, 422
        )
        submit.assert_called_once()
        job = self.post(self.photo(portrait)).json()["id"]
        payload = submit.call_args.args[0]["input"]
        self.assertNotIn("Мира", str(payload))
        self.assertEqual(payload["workflow"]["79"]["inputs"]["face_shape"], "Oval")
        self.assertEqual(payload["images"][0]["name"], "face.png")
        self.assertEqual(payload["workflow"]["98"]["class_type"], "ReActorFaceSwap")
        self.assertEqual(payload["workflow"]["90"]["inputs"]["image"], ["98", 0])
        stored = s.query("SELECT image FROM jobs WHERE id=?", (job,))[0]["image"]
        self.assertEqual(stored, s.decode(self.completed["output"]))
        self.assertEqual(self.post(self.photo(job)).status_code, 404)
        published = self.post(
            self.photo(portrait, private=False, use_reference=False)
        ).json()["id"]
        self.assertNotIn("images", submit.call_args.args[0]["input"])
        self.assertEqual(self.other.get("/api/gallery").json(), [])
        s.query("UPDATE jobs SET approved=1")
        self.assertEqual(
            self.other.get("/api/gallery").json(), [{"id": published, "p": "Мира"}]
        )
        self.assertEqual(self.other.get("/api/image/" + published).status_code, 200)
        for key in [portrait, job]:
            self.assertEqual(self.other.get("/api/jobs/" + key).status_code, 404)
            self.assertEqual(self.other.get("/api/image/" + key).status_code, 404)
            self.assertEqual(self.owner.get("/api/image/" + key).status_code, 200)
        self.assertEqual(
            self.owner.get("/api/mine").json()[0]["character_id"], portrait
        )
        status.assert_not_called()
        self.assertEqual(submit.call_count, 3)

    @patch.object(s.worker, "status")
    @patch.object(s.worker, "submit")
    def test_queued(self, submit, status):
        submit.return_value = {"status": "IN_QUEUE", "id": "remote-id"}
        job = self.post(self.data).json()["id"]
        self.assertEqual(self.post(self.photo(job)).status_code, 404)
        self.assertEqual(self.owner.get("/api/characters").json(), [])
        status.return_value = {
            "status": "COMPLETED",
            "output": {"image": "data:image/png;base64," + self.image},
        }
        self.assertEqual(self.owner.get("/api/jobs/" + job).json()["state"], "ready")
        status.assert_called_once_with("remote-id")
        submit.assert_called_once()

    @patch.object(s.worker, "submit")
    def test_missing_face(self, submit):
        buf = io.BytesIO()
        s.Image.new("RGB", (512, 720), "grey").save(buf, "PNG")
        submit.return_value = {
            "status": "COMPLETED",
            "output": base64.b64encode(buf.getvalue()).decode(),
        }
        job = self.post(self.data).json()["id"]
        self.assertEqual(self.post(self.photo(job)).status_code, 422)
        submit.assert_called_once()

    @patch.object(s.worker, "submit")
    def test_no_retry(self, submit):
        for i, err in enumerate(
            [TimeoutError(), s.HTTPError("url", 403, "forbidden", {}, None)]
        ):
            submit.side_effect = err
            payload = dict(self.data, request_id=str(i) * 32)
            self.assertEqual(self.post(payload).status_code, 502)
            self.assertEqual(self.post(payload).status_code, 409)
        self.assertEqual(submit.call_count, 2)

    @patch.object(s.worker, "submit")
    def test_validation(self, submit):
        self.assertEqual(
            self.post(dict(self.data, person={"age": 15})).status_code, 422
        )
        self.assertEqual(self.post(dict(self.data, name="   ")).status_code, 422)
        with patch.dict(s.os.environ, RUNPOD_API_KEY=""):
            self.assertEqual(self.post(self.data).status_code, 503)
        submit.assert_not_called()
