"""Find quarter turns from printed shapes without an OCR engine or learned weights."""

from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

SIDE = 12
ANGLES = (0, 90, 180, -90)


def _boxes(mask):
    """Merge touching runs of dark pixels. Skip pictures and very busy backgrounds."""
    edges = np.flatnonzero(np.diff(np.pad(mask, ((0, 0), (1, 1))), axis=1))
    if edges.size > 250000:
        return []
    width = mask.shape[1] + 1
    boxes = []
    prev = []
    current = []
    last = -2
    for start, end in edges.reshape(-1, 2).tolist():
        y, x = divmod(start, width)
        right = end % width
        if last != y:
            prev = current if last == y - 1 else []
            current = []
            pos = 0
            last = y
        while pos < len(prev) and prev[pos][1] < x:
            pos += 1
        j = pos
        box = None
        while j < len(prev) and prev[j][0] <= right:
            neighbor = prev[j][2]
            while neighbor[4] is not None:
                neighbor = neighbor[4]
            if box is None:
                box = neighbor
            elif box is not neighbor:
                neighbor[4] = box
                box[0] = min(box[0], neighbor[0])
                box[1] = min(box[1], neighbor[1])
                box[2] = max(box[2], neighbor[2])
            j += 1
        if box is None:
            box = [x, y, right, y + 1, None]
            boxes.append(box)
        else:
            box[0] = min(x, box[0])
            box[2] = max(right, box[2])
            box[3] = y + 1
        current.append((x, right, box))
    return [
        (x, y, r, b)
        for x, y, r, b, parent in boxes
        if parent is None
        and 4 <= r - x <= 54
        and 4 <= b - y <= 54
        and max(r - x, b - y) >= 7
        and 0.26 < (r - x) / (b - y) < 3.85
    ]


def _unit(patches):
    a = np.asarray(patches, dtype=np.float32).reshape(-1, SIDE * SIDE)
    a = a - a.mean(axis=1, keepdims=True)
    return a / np.maximum(np.linalg.norm(a, axis=1, keepdims=True), 1e-6)


@lru_cache(maxsize=1)
def _shapes():
    font = ImageFont.load_default(size=28)
    tiles = []
    aspects = []
    for ch in "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz":
        im = Image.new("L", (54, 54))
        ImageDraw.Draw(im).text((6, 4), ch, font=font, fill=255)
        im = im.crop(im.getbbox())
        tiles.append(np.asarray(im.resize((SIDE, SIDE))))
        aspects.append(im.width / im.height)
    return _unit(tiles), np.log(np.array(aspects, dtype=np.float32))


def scores(image):
    small = image.convert("L")
    small.thumbnail((1408, 1408))
    a = np.asarray(small, dtype=np.int16)
    mask = a + 19 < np.asarray(small.filter(ImageFilter.BoxBlur(5)))
    boxes = _boxes(mask)
    if len(boxes) < 36:
        return len(boxes), np.zeros(4)
    if len(boxes) > 800:
        boxes = [boxes[i] for i in np.linspace(0, len(boxes) - 1, 800, dtype=int)]
    boxes = np.asarray(boxes)
    x, y, r, b = boxes.T
    samples = (np.arange(SIDE) + 0.5) / SIDE
    xs = x[:, None] + ((r - x)[:, None] * samples).astype(int)
    ys = y[:, None] + ((b - y)[:, None] * samples).astype(int)
    patches = mask[ys[:, :, None], xs[:, None, :]]
    glyphs, ratios = _shapes()
    ratio = np.log((r - x) / (b - y)).astype(np.float32)
    votes = []
    for i in range(4):
        matches = _unit(np.rot90(patches, i, axes=(1, 2))) @ glyphs.T
        best = (matches - 0.22 * np.abs(ratio[:, None] - ratios)).max(axis=1)
        votes.append(np.maximum(best - 0.4, 0).mean())
        ratio = -ratio
    return len(boxes), np.array(votes)


def rotation(image) -> int | None:
    """Counterclockwise degrees, or None when the evidence is insufficient."""
    _, votes = scores(image)
    first, second = np.argsort(-votes)[:2]
    if votes[first] < 0.02 or votes[first] - votes[second] < max(0.005, 0.08 * votes[first]):
        return None
    return ANGLES[first]
