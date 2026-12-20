"""Build the masked latent reference and finish the face at the same coordinates."""

import io

from PIL import Image, ImageDraw, ImageFilter

# Face width and vertical centre in the 512 × 720 output frame.
LAYOUT = {
    "close-up": (265, 286),
    "medium close up": (181, 205),
    "medium": (124, 155),
    "full": (68, 95),
}
SIZE = (512, 720)


def layout(portrait, shot):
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
    x, y, w, h = map(int, faces[0])
    width, cy = LAYOUT[shot]
    scale = width / w
    # Reflect at the original image boundary, avoiding black borders on tight crops.
    matrix = np.float32(
        [[scale, 0, 256 - scale * (x + w / 2)], [0, scale, cy - scale * (y + h / 2)]]
    )
    pixels = cv2.warpAffine(
        np.asarray(rgb),
        matrix,
        SIZE,
        flags=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_REFLECT,
    )
    return Image.fromarray(pixels), width, cy


def ellipse(width, cy, dx, dy, blur):
    mask = Image.new("L", SIZE)
    x, y = width * dx, width * dy
    ImageDraw.Draw(mask).ellipse((256 - x, cy - y, 256 + x, cy + y), fill=255)
    return mask.filter(ImageFilter.GaussianBlur(max(2, width * blur)))


def face_png(portrait, shot):
    source, width, cy = layout(portrait, shot)
    # Straight alpha: ComfyUI encodes RGB independently from its inverse-alpha mask.
    # Retain natural pixels beyond the protected area by at least two latent cells.
    alpha = ellipse(width, cy, 0.365, 0.43, 0.028)
    outer = ellipse(width, cy, 0.67, 0.73, 0.04)
    result = Image.composite(source, Image.new("RGB", SIZE, (127, 127, 127)), outer)
    result.putalpha(alpha)
    buf = io.BytesIO()
    result.save(buf, "PNG")
    return buf.getvalue()


def finish_face(portrait, shot, generated):
    """Blend back the protected area after VAE decoding and FaceDetailer."""
    source, width, cy = layout(portrait, shot)
    with Image.open(io.BytesIO(generated)) as im:
        if im.size != SIZE:
            raise ValueError("Unexpected output dimensions")
        mask = ellipse(width, cy - 3, 0.55, 0.65, 0.05)
        out = Image.composite(source, im.convert("RGB"), mask)
        buf = io.BytesIO()
        out.save(buf, "JPEG", quality=95)
        return buf.getvalue()
