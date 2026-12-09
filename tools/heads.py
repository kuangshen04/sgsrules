"""Detect chapter/section headings from OCR box geometry (tall, short text blocks)."""
import json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OCR = os.path.join(ROOT, "_work", "ocr")

HEAD = re.compile(r"^(第[一二三四五六七八九十]+章|\d+\s*[.、]\s*\S|本章提要|代序|前言|后记|本书图例)")


def page_heads(page):
    path = os.path.join(OCR, f"p{page:04d}.json")
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        res = json.load(f)
    out = []
    for d in res.get("data") or []:
        box = d["box"]
        ys = [p[1] for p in box]
        xs = [p[0] for p in box]
        h = max(ys) - min(ys)
        text = d["text"].strip()
        if h >= 46 and len(text) <= 24:
            out.append((int(min(ys)), int(min(xs)), int(h), text))
    out.sort()
    return out


def main():
    a, b = int(sys.argv[1]), int(sys.argv[2])
    for p in range(a, b + 1):
        heads = page_heads(p)
        if heads:
            flag = "H" if any(HEAD.match(h[3]) for h in heads) else " "
            print(f"p{p:04d} {flag} " + " | ".join(f"[{h}] {t}" for y, x, h, t in heads))


if __name__ == "__main__":
    main()
