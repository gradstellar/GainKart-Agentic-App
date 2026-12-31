"""Shrink a phone screenshot and cut a long scrolling one into tiles, so the model can read small prices."""
from __future__ import annotations

import io

from PIL import Image, ImageOps


def to_tiles(raw: bytes, max_width: int = 1200, tile_height: int = 2400, overlap: int = 150,
             quality: int = 85) -> list[bytes]:
    img = ImageOps.exif_transpose(Image.open(io.BytesIO(raw))).convert("RGB")
    if img.width > max_width:
        img = img.resize((max_width, round(img.height * max_width / img.width)), Image.LANCZOS)
    tiles, top = [], 0
    while True:
        bottom = min(img.height, top + tile_height)
        buf = io.BytesIO()
        img.crop((0, top, img.width, bottom)).save(buf, "JPEG", quality=quality)
        tiles.append(buf.getvalue())
        if bottom >= img.height:
            return tiles
        top = bottom - overlap
