"""Decode one image without following untrusted URLs or keeping metadata."""

import base64
import io

from PIL import Image


def decode(output):
    item = output
    if isinstance(item, dict):
        item = next(
            (
                item[k]
                for k in (
                    "images",
                    "image",
                    "image_base64",
                    "base64",
                    "message",
                    "data",
                )
                if k in item
            ),
            None,
        )
    if isinstance(item, list) and item:
        item = item[0]
    if isinstance(item, dict):
        item = item.get("data") or item.get("base64")
    if not isinstance(item, str) or len(item) > 32 * 1024 * 1024:
        raise ValueError("Missing image")
    if item.startswith("data:image/"):
        item = item.partition(",")[2]
    raw = base64.b64decode(item, validate=True)
    with Image.open(io.BytesIO(raw), formats=("PNG", "JPEG", "WEBP")) as im:
        if max(im.size) > 4096:
            raise ValueError("Image too large")
        out = io.BytesIO()
        im.convert("RGB").save(out, "JPEG", quality=95)
        return out.getvalue()
