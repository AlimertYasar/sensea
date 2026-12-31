"""Opening pictures. A file of a few hundred KB can hold a picture that takes a gigabyte once it is opened, and the server has
512 MB in total, so the size is read from the file's header first. Open every picture that came from outside with `load`."""

from __future__ import annotations

import io

from PIL import Image

MAX_PIXELS = 6_000_000  # the app sends at most 1024 px on a side; what the image models draw is under 4 million


class TooBig(ValueError):
    pass


def load(data: bytes, formats: tuple[str, ...] = ("JPEG", "PNG", "WEBP")) -> Image.Image:
    """The picture, not decoded yet (Pillow does that at the first use)."""
    im = Image.open(io.BytesIO(data), formats=formats)
    if im.width * im.height > MAX_PIXELS:
        raise TooBig(f"{im.width}x{im.height}")
    return im
