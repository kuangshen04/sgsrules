"""QA: check each markdown file's coverage of its OCR source pages.

usage: python tools/qa.py            # uses _work/map.json  { "md/rel/path.md": [start,end], ... }
"""
import json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TXT = os.path.join(ROOT, "_work", "txt")
N = 4  # n-gram size


def norm(s):
    s = re.sub(r"<!--.*?-->", "", s, flags=re.S)
    s = re.sub(r"^---.*?^---", "", s, flags=re.S | re.M)
    s = re.sub(r"[#>*`|\-\[\]()]", "", s)
    s = re.sub(r"\s+", "", s)
    return s


def grams(s, n=N):
    return {s[i : i + n] for i in range(len(s) - n + 1)}


def ocr_text(pages):
    buf = []
    for p in range(pages[0], pages[1] + 1):
        path = os.path.join(TXT, f"p{p:04d}.txt")
        if not os.path.exists(path):
            continue
        with open(path, encoding="utf-8") as f:
            for line in f:
                parts = line.split("|", 1)
                if len(parts) == 2:
                    buf.append(parts[1].strip())
    return "".join(buf)


def main():
    mp = json.load(open(os.path.join(ROOT, "_work", "map.json"), encoding="utf-8"))
    rows = []
    for rel, pages in mp.items():
        md_path = os.path.join(ROOT, rel)
        if not os.path.exists(md_path):
            rows.append((rel, pages, -1, 0, 0))
            continue
        md = norm(open(md_path, encoding="utf-8").read())
        src = norm(ocr_text(pages))
        gs, gm = grams(src), grams(md)
        hit = len(gs & gm)
        cov = hit / len(gs) if gs else 0
        extra = len(gm - gs)
        rows.append((rel, pages, cov, len(gs), extra))
    rows.sort(key=lambda r: r[2])
    for rel, pages, cov, nsrc, extra in rows:
        mark = "OK " if cov >= 0.88 else "LOW"
        print(f"{mark} p{pages[0]:>3}-{pages[1]:<3} cov={cov:5.1%} src4g={nsrc:5d} md_only={extra:5d}  {rel}")


if __name__ == "__main__":
    main()
