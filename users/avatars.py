from io import BytesIO
from uuid import uuid4

from django.conf import settings
from django.core.files.base import ContentFile
from PIL import Image, ImageDraw, ImageFont

from common.constants import (
    AVATAR_COLORS,
    AVATAR_FONT_PATH,
    AVATAR_FORMAT,
    AVATAR_IMAGE_MODE,
    AVATAR_PADDING_RATIO,
    AVATAR_SIZE,
    AVATAR_TEXT_COLOR,
)


def avatar_path(instance, filename):
    extension = filename.rsplit(".", 1)[-1].lower()
    return f"avatars/{uuid4().hex}.{extension}"


def initial_avatar(name, size=None):
    size = AVATAR_SIZE if size is None else size
    if not isinstance(size, int) or size < 1:
        raise ValueError("Размер аватара должен быть положительным целым.")
    initial = name.strip()[0].upper() if name.strip() else "?"
    background = AVATAR_COLORS[ord(initial[0]) % len(AVATAR_COLORS)]
    image = Image.new(AVATAR_IMAGE_MODE, (size, size), background)
    draw = ImageDraw.Draw(image)
    font_path = settings.BASE_DIR / AVATAR_FONT_PATH
    font = ImageFont.truetype(str(font_path), size)
    left, top, right, bottom = draw.textbbox((0, 0), initial, font=font)
    available = max(1, int(size * (1 - 2 * AVATAR_PADDING_RATIO)))
    font_size = max(
        1, int(size * available / max(right - left, bottom - top, 1))
    )
    while True:
        font = font.font_variant(size=font_size)
        left, top, right, bottom = draw.textbbox((0, 0), initial, font=font)
        width, height = right - left, bottom - top
        if max(width, height) <= available or font_size == 1:
            break
        font_size -= 1
    position = ((size - width) // 2 - left, (size - height) // 2 - top)
    draw.text(position, initial, fill=AVATAR_TEXT_COLOR, font=font)
    stream = BytesIO()
    image.save(stream, format=AVATAR_FORMAT)
    return ContentFile(stream.getvalue(), name="initial.png")
