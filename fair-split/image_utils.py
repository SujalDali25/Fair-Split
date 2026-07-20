import base64
import io
from PIL import Image

def resize_base64_image(base64_string: str, max_width: int = 800) -> str:
    """
    Decodes a base64 encoded image, resizes it maintaining aspect ratio if width > max_width,
    re-encodes to JPEG base64 string, and returns it.
    """
    # Remove data URI header if present
    if "," in base64_string:
        base64_string = base64_string.split(",", 1)[1]

    image_bytes = base64.b64decode(base64_string)
    image = Image.open(io.BytesIO(image_bytes))

    # Convert RGBA / P mode images to RGB for JPEG conversion
    if image.mode in ("RGBA", "P"):
        image = image.convert("RGB")

    width, height = image.size
    if width > max_width:
        new_height = int(height * (max_width / width))
        image = image.resize((max_width, new_height), Image.Resampling.LANCZOS)

    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=85)
    resized_bytes = buffer.getvalue()

    return base64.b64encode(resized_bytes).decode("utf-8")
