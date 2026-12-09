"""List candidate chapter/section headings across pages with a looser filter."""
import json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OCR = os.path.join(ROOT, "_work", "ocr")

PAT = re.compile(r"^(\d+(\.\d+)*\s*[.、]?\s*[\u4e00-\u9fff]|第[一二三四五六七八九十]+章|本章提要|专题|代序|前言|后记|本书图例|附录)")


def main():
    a, b = int(sys.argv[1]), int(sys.argv[2])
    for p in range(a, b + 1):
        path = os.path.join(OCR, f"p{p:04d}.json")
        if not os.path.exists(path):
            continue
        res = json.load(open(path, encoding="utf-8"))
        hits = []
        for d in res.get("data") or []:
            ys = [q[1] for q in d["box"]]
            xs = [q[0] for q in d["box"]]
            h = (max(ys) - min(ys)) / 2
            y = min(ys) / 2
            t = d["text"].strip()
            if y > 260 or len(t) > 26:
                continue
            if PAT.match(t) and h >= 15:
                hits.append((round(y), round(h), t))
        if hits:
            hits.sort()
            print(f"p{p:04d} " + " || ".join(f"{t} [y{y} h{h}]" for y, h, t in hits))


if __name__ == "__main__":
    main()
