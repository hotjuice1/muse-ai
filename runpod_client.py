"""One POST per explicit submission. No redirects, retries or format fallback."""

import base64
import json
import os
import re
from pathlib import Path
from urllib.request import HTTPRedirectHandler, Request, build_opener

from presets import Settings

ENDPOINT = "iuxs4jl8r4sma3"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def build(settings, seed):
    graph = settings.graph(seed)
    data = {"workflow": graph}
    if settings.portrait:
        image = Path(__file__).with_name("pose.png").read_bytes()
        name = "pose.png"
    elif settings.reference is not None:
        from reference import face_png

        image = face_png(settings.reference, settings.scene["camera_shot"])
        name = "face.png"
    else:
        return {"input": data}
    data["images"] = [{"name": name, "image": base64.b64encode(image).decode("ascii")}]
    return {"input": data}


def request(path, payload=None):
    endpoint = os.getenv("RUNPOD_IMAGE_ENDPOINT_ID", ENDPOINT)
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", endpoint):
        raise ValueError("Invalid endpoint ID")
    req = Request(
        f"https://api.runpod.ai/v2/{endpoint}/{path}",
        data=json.dumps(payload).encode() if payload is not None else None,
        headers={
            "Authorization": "Bearer " + os.environ["RUNPOD_API_KEY"].strip(),
            "Content-Type": "application/json",
        },
    )
    with build_opener(NoRedirect()).open(
        req, timeout=120 if payload else 30
    ) as response:
        return json.load(response)


def submit(payload):
    return request("runsync", payload)


def status(job_id):
    if not isinstance(job_id, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,160}", job_id):
        raise ValueError("Invalid job ID")
    return request("status/" + job_id)


if __name__ == "__main__":
    settings = Settings.character(
        {
            "hair_color": "Auburn",
            "eyes_color": "Natural Green (muted or mixed with hazel/gold)",
        }
    )
    print(json.dumps(build(settings, 42), indent=2))
