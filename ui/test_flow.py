"""Vue → HTTP API with real session isolation and an offline RunPod fixture."""

import base64
import io
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from PIL import Image
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
with (
    tempfile.TemporaryDirectory() as tmp,
    patch.dict(os.environ, RUNPOD_API_KEY="fake"),
):
    os.chdir(tmp)
    import server

    client = TestClient(server.app)
    jpg = io.BytesIO()
    canvas = Image.new("RGB", (512, 720), "grey")
    canvas.paste(Image.open(root / "ui/src/sample.png"))
    canvas.save(jpg, "JPEG", quality=95)

    def completed(raw):
        return {
            "status": "COMPLETED",
            "output": {"images": [{"data": base64.b64encode(raw).decode()}]},
        }

    def serve(route):
        req = route.request
        assert req.url.startswith("http://localhost/")
        res = client.request(
            req.method,
            req.url.removeprefix("http://localhost"),
            content=req.post_data,
            headers={"content-type": "application/json"},
        )
        route.fulfill(
            status=res.status_code,
            body=res.content,
            content_type=res.headers["content-type"],
        )

    results = [
        completed(jpg.getvalue()),
        completed((root / "ui/src/cafe.jpg").read_bytes()),
    ]
    with (
        patch("runpod_client.request", side_effect=results) as transport,
        sync_playwright() as pw,
    ):
        browser = pw.chromium.launch(
            executable_path=os.getenv("CHROMIUM_PATH", "/usr/bin/chromium") or None, args=["--no-sandbox"]
        )
        page = browser.new_page(viewport={"width": 390, "height": 844})
        page.set_default_timeout(8000)
        page.route("**/*", serve)
        page.goto("http://localhost/")
        page.locator("nav button").nth(1).click()
        page.locator("header .primary").click()
        page.locator("form input").first.fill("Мира")
        page.get_by_label("Цвет глаз").select_option(label="Зелёные")
        page.get_by_label("Тип внешности").select_option("Italian")
        page.locator("form .primary").click()
        page.get_by_text("Приватный портрет", exact=False).wait_for()
        page.locator(".close").click()
        page.reload()
        page.locator("nav button").nth(1).click()
        page.locator(".person .primary").click()
        page.get_by_role("button", name="Платье").click()
        page.locator("select[name=dresses]").select_option("Midi dress")
        page.locator("select[name=preset_location]").select_option(label="Японский сад")
        page.get_by_label("Приватный снимок").check()
        page.locator("form .primary").click()
        page.get_by_text("Японский сад · Приватный снимок").wait_for()
        assert client.get("/api/gallery").json() == []
        assert transport.call_count == 2
        portrait, photo = [c.args[1]["input"] for c in transport.call_args_list]
        assert (
            portrait["images"][0]["name"] == "pose.png"
            and photo["images"][0]["name"] == "face.png"
        )
        assert portrait["workflow"]["79"] == photo["workflow"]["79"]
        assert "Green" in photo["workflow"]["79"]["inputs"]["eyes_color"]
        assert photo["workflow"]["79"]["inputs"]["nationality_1"] == "Italian"
        assert photo["workflow"]["81"]["inputs"]["dresses"] == "Midi dress"
        assert "Japanese garden" in photo["workflow"]["80"]["inputs"]["preset_location"]
        assert "Мира" not in str(photo)
        page.locator("dialog .primary").click()
        assert page.locator("select[name=dresses]").input_value() == "Midi dress"
        assert page.get_by_label("Приватный снимок").is_checked()
        browser.close()
        print(
            "Vue → FastAPI → simulated portrait → reload → reference → private image → variation OK"
        )
