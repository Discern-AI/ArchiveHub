"""A copy of a picture to send elsewhere: big enough to look right, small enough for the
site's limit, and with no camera or location data. The original isn't touched."""

from __future__ import annotations

import io

from archive.models import FileAsset

from .net import ShareError


def share_copy(f: FileAsset, max_bytes: int = 950_000, side: int = 2000) -> tuple[bytes, int, int]:
    from PIL import Image, ImageOps

    Image.MAX_IMAGE_PIXELS = 120_000_000
    try:
        with f.original.open("rb") as fh:
            data = fh.read()
        with Image.open(io.BytesIO(data)) as img:
            rgb = ImageOps.exif_transpose(img).convert("RGB")
    except (OSError, ValueError) as e:
        raise ShareError(f"Couldn't prepare the picture “{f.name}”.", 422) from e
    while True:
        copy = rgb.copy()
        copy.thumbnail((side, side))
        for quality in (85, 75, 65):
            out = io.BytesIO()
            copy.save(out, "JPEG", quality=quality, optimize=True)  # saved without EXIF
            if out.tell() <= max_bytes:
                return out.getvalue(), copy.width, copy.height
        if side <= 400:
            raise ShareError(f"The picture “{f.name}” is too big to send.", 422)
        side = int(side * 0.75)
