"""Prepare a bill photo: upright, cropped to the printed area, sensible size."""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageOps

MAX_SIDE = 2000


class BadImage(ValueError):
    pass


def load_image(source) -> Image.Image:
    try:
        im = Image.open(source)
        im.load()
    except Exception as e:
        name = Path(source).name if isinstance(source, (str, Path)) else "this file"
        raise BadImage(f"Could not read {name} as an image.") from e
    return ImageOps.exif_transpose(im).convert("RGB")


def crop_black_bars(im: Image.Image, dark: int = 24) -> Image.Image:
    """Scanners and rotation tools pad pages with solid black. Trim it from each side."""
    grey = im.convert("L")
    across = list(grey.resize((grey.width, 1), Image.BOX).tobytes())
    down = list(grey.resize((1, grey.height), Image.BOX).tobytes())

    def ends(line):
        keep = [i for i, v in enumerate(line) if v >= dark]
        return (keep[0], keep[-1] + 1) if keep else (0, len(line))
    (x0, x1), (y0, y1) = ends(across), ends(down)
    return im.crop((x0, y0, x1, y1))


def crop_blank_margins(im: Image.Image, pad: int = 12) -> Image.Image:
    """Cut away empty paper. A row or column counts as printed only with several dark pixels, so specks are ignored."""
    small = im.convert("L")
    scale = max(1, max(small.size) // 1000)
    small = small.resize((max(1, small.width // scale), max(1, small.height // scale)), Image.BOX)
    ink = small.point(lambda v: 1 if v < 170 else 0)
    w, h = ink.size
    px = ink.tobytes()
    rows = [y for y in range(h) if sum(px[y * w:(y + 1) * w]) >= 4]
    cols = [x for x in range(w) if sum(px[x::w]) >= 4]
    if not rows or not cols:
        return im
    box = (max(0, cols[0] * scale - pad), max(0, rows[0] * scale - pad),
           min(im.width, (cols[-1] + 1) * scale + pad), min(im.height, (rows[-1] + 1) * scale + pad))
    return im.crop(box)


def prepare(source) -> Image.Image:
    im = crop_blank_margins(crop_black_bars(load_image(source)))
    im.thumbnail((MAX_SIDE, MAX_SIDE), Image.LANCZOS)
    return im
