"""Validate and encode a generated portrait for ComfyUI's face-swap input."""

import io

from PIL import Image


def portrait_png(portrait):
    import cv2
    import numpy as np

    with Image.open(io.BytesIO(portrait)) as im:
        rgb = im.convert("RGB")
    gray = cv2.equalizeHist(np.asarray(rgb.convert("L")))
    model = cv2.CascadeClassifier(
        cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
    )
    faces = model.detectMultiScale(gray, 1.08, 5, minSize=(80, 80))
    if len(faces) != 1:
        raise ValueError(
            "Для референса нужно одно лицо анфас. Отключите референс или выберите другой портрет."
        )
    buf = io.BytesIO()
    rgb.save(buf, "PNG")
    return buf.getvalue()
