"""Sanity report: for each md, compare its text length with the OCR length of its pages.
ratio << 1 suggests dropped content; ratio >> 1 suggests invented content.
Also counts unresolved TODO markers and FIGURE placeholders.
"""
import json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TXT = os.path.join(ROOT, "_work", "txt")
NOISE = re.compile(r"^(.{0,3})$|^(官方规则集|三国杀官方规则集)$")


def norm(s):
    s = re.sub(r"<!--.*?-->", "", s, flags=re.S)
    s = re.sub(r"^---.*?^---", "", s, flags=re.S | re.M)
    s = re.sub(r"[#>*`|\-\[\]()\\]", "", s)
    return re.sub(r"\s+", "", s)


def page_text(p):
    path = os.path.join(TXT, f"p{p:04d}.txt")
    if not os.path.exists(path):
        return ""
    out = []
    for line in open(path, encoding="utf-8"):
        parts = line.split("|", 1)
        if len(parts) == 2:
            t = parts[1].strip()
            if not NOISE.match(t):
                out.append(t)
    return "".join(out)


def main():
    mp = json.load(open(os.path.join(ROOT, "_work", "map.json"), encoding="utf-8"))
    rows = []
    for rel, (a, b) in mp.items():
        path = os.path.join(ROOT, rel)
        if not os.path.exists(path):
            rows.append((rel, a, b, None, -1, -1, "MISSING"))
            continue
        raw = open(path, encoding="utf-8").read()
        md = norm(raw)
        src = norm("".join(page_text(p) for p in range(a, b + 1)))
        ratio = len(md) / len(src) if src else 0
        todo = raw.count("TODO")
        figs = raw.count("FIGURE")
        flag = ""
        if not src:
            flag = "noocr"
        elif ratio < 0.75:
            flag = "SHORT"
        elif ratio > 1.6:
            flag = "LONG"
        rows.append((rel, a, b, ratio, len(md), len(src), flag))
        print(f"{flag:7s} ratio={ratio:4.2f} md={len(md):6d} src={len(src):6d} todo={todo:2d} fig={figs:2d}  {rel}")
    print()
    for r in rows:
        if r[6] in ("MISSING", "SHORT", "LONG"):
            print("CHECK:", r[0], r[6], f"ratio={r[3]}")


if __name__ == "__main__":
    main()
