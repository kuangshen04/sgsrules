"""Build markdown tables from grid-detected pages + OCR boxes.

usage: python tools/grid_table.py <page> [region] [--raw]
"""
import bisect, json, os, sys
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGES = os.path.join(ROOT, "_work", "pages")
OCR = os.path.join(ROOT, "_work", "ocr")


def load_gray(page):
    return np.asarray(Image.open(os.path.join(PAGES, f"p{page:04d}.jpg")).convert("L"), dtype=np.uint8)


def find_lines(a, axis, region, thresh=165, frac=0.55):
    x0, y0, x1, y1 = region
    sub = a[y0:y1, x0:x1]
    dark = sub < thresh
    counts = dark.sum(axis=0) if axis == "v" else dark.sum(axis=1)
    span = dark.shape[0] if axis == "v" else dark.shape[1]
    peaks = np.where(counts > span * frac)[0]
    groups = []
    for p in peaks:
        if groups and p - groups[-1][-1] <= 3:
            groups[-1].append(p)
        else:
            groups.append([p])
    off = x0 if axis == "v" else y0
    return [int(np.mean(g)) + off for g in groups]


def boxes(page):
    with open(os.path.join(OCR, f"p{page:04d}.json"), encoding="utf-8") as f:
        res = json.load(f)
    out = []
    for d in res.get("data") or []:
        xs = [p[0] / 2 for p in d["box"]]
        ys = [p[1] / 2 for p in d["box"]]
        out.append((min(xs), min(ys), max(xs), max(ys), d["text"]))
    return out


def build(page, region, frac=0.55, thresh=165):
    a = load_gray(page)
    vs = find_lines(a, "v", region, thresh, frac)
    hs = find_lines(a, "h", region, thresh, frac)
    if len(vs) < 2 or len(hs) < 2:
        return None, vs, hs
    rows = [[[] for _ in range(len(vs) - 1)] for _ in range(len(hs) - 1)]
    for (x0, y0, x1, y1, text) in boxes(page):
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        ci = bisect.bisect_right(vs, cx) - 1
        ri = bisect.bisect_right(hs, cy) - 1
        if 0 <= ri < len(rows) and 0 <= ci < len(rows[0]):
            rows[ri][ci].append((x0, text))
    table = []
    for row in rows:
        cells = []
        for cell in row:
            cells.append("".join(t for _, t in sorted(cell)))
        table.append(cells)
    return table, vs, hs


def md(table):
    if not table:
        return "| (none) |"
    out = []
    ncol = max(len(r) for r in table)
    for i, row in enumerate(table):
        row = row + [""] * (ncol - len(row))
        out.append("| " + " | ".join(c.strip() for c in row) + " |")
        if i == 0:
            out.append("|" + " --- |" * ncol)
    return "\n".join(out)


if __name__ == "__main__":
    page = int(sys.argv[1])
    region = [int(v) for v in sys.argv[2].split(",")] if len(sys.argv) > 2 else None
    if region is None:
        region = [70, 200, 790, 1120]
    table, vs, hs = build(page, region)
    print(f"# p{page} vs={len(vs)-1} cols hs={len(hs)-1} rows")
    print(md(table))
