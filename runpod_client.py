"""Server-side adapter. Accept only reviewed preset data from the application."""
import json
import os
import re
from pathlib import Path
from urllib.request import Request, urlopen

def build(character, scene, shot, seed):
    if type(seed) is not int or not 0 <= seed < 2**53:
        raise ValueError("Invalid seed")
    if any(not isinstance(x, str) or not x.strip() for x in (character, scene, shot)):
        raise ValueError("Empty preset")
    graph = json.loads(Path(__file__).with_name("workflow.json").read_text())
    graph["2"]["inputs"]["text"] = ", ".join(
        ["editorial illustration", "adult woman age 30", character, scene, shot])
    graph["5"]["inputs"]["seed"] = seed
    return {"input": {"workflow": graph}}

def request(path, payload=None):
    endpoint = os.environ["RUNPOD_IMAGE_ENDPOINT_ID"]
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", endpoint):
        raise ValueError("Invalid endpoint ID")
    req = Request(f"https://api.runpod.ai/v2/{endpoint}/{path}",
                  data=json.dumps(payload).encode() if payload is not None else None,
                  headers={"Authorization": "Bearer " + os.environ["RUNPOD_API_KEY"],
                           "Content-Type": "application/json"})
    with urlopen(req, timeout=30) as response:
        return json.load(response)

def submit(character, scene, shot, seed):
    return request("run", build(character, scene, shot, seed))["id"]

def status(job_id):
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", job_id):
        raise ValueError("Invalid job ID")
    return request("status/" + job_id)

if __name__ == "__main__":
    print(json.dumps(build("copper bob, green eyes, navy coat", "rainy Paris street, evening",
                           "warm window light, medium shot", 42), indent=2))
