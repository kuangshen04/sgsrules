"""Detect table grid lines on a page and dump cell text using OCR boxes.

usage: python tools/grid.py <page> [x0,y0,x1,y1]
"""
import json, os, sys
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGES = os.path.join(ROOT, "_work", "pages")
OCR = os.path.join(ROOT, "_work", "ocr")


def load_gray(page):
    im = Image.open(os.path.join(PAGES, f"p{page:04d}.jpg")).convert("L")
    return np.asarray(im, dtype=np.uint8)


def find_lines(a, axis, thresh=165, frac=0.5, region=None):
    """Return positions (in original coords) of long dark runs along `axis`."""
    sub = a
    if region:
        x0, y0, x1, y1 = region
        sub = a[y0:y1, x0:x1]
    dark = sub < thresh
    if axis == "v":  # vertical lines -> column sums
        counts = dark.sum(axis=0)
        span = dark.shape[0]
    else:
        counts = dark.sum(axis=1)
        span = dark.shape[1]
    peaks = np.where(counts > span * frac)[0]
    # group consecutive
    groups = []
    for p in peaks:
        if groups and p - groups[-1][-1] <= 2:
            groups[-1].append(p)
        else:
            groups.append([p])
    pos = [int(np.mean(g)) for g in groups]
    if region:
        off = region[0] if axis == "v" else region[1]
        pos = [p + off for p in pos]
    return pos


def boxes(page):
    with open(os.path.join(OCR, f"p{page:04d}.json"), encoding="utf-8") as f:
        res = json.load(f)
    out = []
    for d in res.get("data") or []:
        xs = [p[0] for p in d["box"]]
        ys = [p[1] for p in d["box"]]
        # OCR coords are 2x the image coords (SCALE=2)
        out.append((min(xs) / 2, min(ys) / 2, max(xs) / 2, max(ys) / 2, d["text"], d.get("score", 0)))
    return out


def main():
    page = int(sys.argv[1])
    region = None
    if len(sys.argv) > 2:
        region = [int(v) for v in sys.argv[2].split(",")]
    a = load_gray(page)
    vs = find_lines(a, "v", region=region)
    hs = find_lines(a, "h", region=region)
    print("vertical x:", vs)
    print("horizontal y:", hs)
    bs = boxes(page)
    print(f"ocr boxes: {len(bs)}")
    for b in bs[:8]:
        print("  ", [round(v, 1) for v in b[:4]], b[4])


if __name__ == "__main__":
    main()
