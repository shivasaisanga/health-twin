"""
photo.py
---------
Safe handling of patient photos (webcam capture or file upload).

Anything that comes from the browser is re-encoded with Pillow, so only a
real image can ever be stored (a renamed .exe or HTML file is rejected), EXIF
rotation is applied, and the size is capped to keep the database small.
"""

import base64
import io
from PIL import Image, ImageOps, ImageDraw, UnidentifiedImageError

MAX_SIDE = 640          # longest side kept in the database
JPEG_QUALITY = 86
MAX_UPLOAD_BYTES = 6 * 1024 * 1024


class PhotoError(ValueError):
    pass


def _decode_data_url(data_url):
    if not data_url or "," not in data_url:
        raise PhotoError("The captured photo was empty. Please capture again.")
    header, b64 = data_url.split(",", 1)
    if not header.startswith("data:image/"):
        raise PhotoError("That doesn't look like an image.")
    try:
        return base64.b64decode(b64, validate=False)
    except Exception:
        raise PhotoError("The captured photo could not be read. Please capture again.")


def normalise_photo(raw_bytes=None, data_url=None):
    """Returns (jpeg_bytes, 'image/jpeg'). Raises PhotoError on bad input."""
    if raw_bytes is None:
        raw_bytes = _decode_data_url(data_url)
    if len(raw_bytes) > MAX_UPLOAD_BYTES:
        raise PhotoError("Image is too large (max 6 MB).")
    try:
        img = Image.open(io.BytesIO(raw_bytes))
        img.load()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise PhotoError("That file isn't a valid image (use JPG, PNG or WebP).")

    img = ImageOps.exif_transpose(img)
    if img.mode in ("RGBA", "LA", "P"):
        img = img.convert("RGBA")
        bg = Image.new("RGB", img.size, (255, 255, 255))
        bg.paste(img, mask=img.split()[-1])
        img = bg
    else:
        img = img.convert("RGB")

    img.thumbnail((MAX_SIDE, MAX_SIDE))
    out = io.BytesIO()
    img.save(out, format="JPEG", quality=JPEG_QUALITY, optimize=True)
    return out.getvalue(), "image/jpeg"


def circular_png(jpeg_bytes, size=420, ring=10, ring_color=(20, 184, 166)):
    """Centre-crop to a square, mask to a circle and add a coloured ring (for the PDF)."""
    img = Image.open(io.BytesIO(jpeg_bytes)).convert("RGB")
    img = ImageOps.fit(img, (size, size), method=Image.LANCZOS, centering=(0.5, 0.4))

    canvas = Image.new("RGBA", (size + ring * 2, size + ring * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(canvas)
    d.ellipse((0, 0, canvas.width - 1, canvas.height - 1), fill=ring_color + (255,))

    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, size - 1, size - 1), fill=255)
    canvas.paste(img, (ring, ring), mask)

    out = io.BytesIO()
    canvas.save(out, format="PNG")
    return out.getvalue()
