"""Convert per-page OCR JSON into ordered plain text (reading order) for review."""
import json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OCR = os.path.join(ROOT, "_work", "ocr")
TXT = os.path.join(ROOT, "_work", "txt")
os.makedirs(TXT, exist_ok=True)


def box_geom(box):
    xs = [p[0] for p in box]
    ys = [p[1] for p in box]
    return min(xs), min(ys), max(xs), max(ys)


def ordered_items(data):
    items = []
    for d in data:
        x0, y0, x1, y1 = box_geom(d["box"])
        items.append((y0, y1, x0, x1, d["text"], d.get("score", 0)))
    # sort by top, then left; tolerate slight baseline jitter via clustering
    items.sort(key=lambda t: (t[0], t[2]))
    lines = []
    cur = None
    for it in items:
        y0, y1, x0, x1, text, score = it
        cy = (y0 + y1) / 2
        h = y1 - y0
        if cur is not None and abs(cy - cur["cy"]) <= max(6, h * 0.5):
            cur["items"].append(it)
            cur["cy"] = sum((a[0] + a[1]) / 2 for a in cur["items"]) / len(cur["items"])
        else:
            cur = {"cy": cy, "items": [it]}
            lines.append(cur)
    out = []
    for ln in lines:
        parts = sorted(ln["items"], key=lambda t: t[2])
        out.append((parts[0][0], " ".join(p[4] for p in parts), min(p[5] for p in parts)))
    return out


def render(page):
    path = os.path.join(OCR, f"p{page:04d}.json")
    with open(path, encoding="utf-8") as f:
        res = json.load(f)
    if res.get("code") != 100 or not res.get("data"):
        return f"[NO TEXT] code={res.get('code')} {res.get('data')}"
    lines = ordered_items(res["data"])
    buf = []
    for top, text, score in lines:
        buf.append(f"{int(top):5d} | {text}")
    return "\n".join(buf)


if __name__ == "__main__":
    if sys.argv[1] == "one":
        print(render(int(sys.argv[2])))
    else:
        a, b = int(sys.argv[1]), int(sys.argv[2])
        for p in range(a, b + 1):
            txt = render(p)
            with open(os.path.join(TXT, f"p{p:04d}.txt"), "w", encoding="utf-8") as f:
                f.write(txt)
            print(f"p{p:04d} ok {len(txt)}")
