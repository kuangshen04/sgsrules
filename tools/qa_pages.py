"""Per-page coverage check: for each md file, per source page, how much of that page's
OCR n-grams appear in the md. Flags pages that look under-covered (possible omissions).
"""
import json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TXT = os.path.join(ROOT, "_work", "txt")
N = 4
NOISE = re.compile(r"^(.{0,3})$|^(官方规则集|三国杀官方规则集)$")


def norm(s):
    s = re.sub(r"<!--.*?-->", "", s, flags=re.S)
    s = re.sub(r"^---.*?^---", "", s, flags=re.S | re.M)
    s = re.sub(r"[#>*`|\-\[\]()\\]", "", s)
    s = re.sub(r"\s+", "", s)
    return s


def grams(s, n=N):
    return {s[i : i + n] for i in range(len(s) - n + 1)}


def page_text(p):
    path = os.path.join(TXT, f"p{p:04d}.txt")
    if not os.path.exists(path):
        return ""
    out = []
    for line in open(path, encoding="utf-8"):
        parts = line.split("|", 1)
        if len(parts) == 2:
            t = parts[1].strip()
            if NOISE.match(t):
                continue
            out.append(t)
    return "".join(out)


def main():
    mp = json.load(open(os.path.join(ROOT, "_work", "map.json"), encoding="utf-8"))
    only = sys.argv[1] if len(sys.argv) > 1 else None
    for rel, (a, b) in mp.items():
        if only and only not in rel:
            continue
        path = os.path.join(ROOT, rel)
        if not os.path.exists(path):
            continue
        md = norm(open(path, encoding="utf-8").read())
        gm = grams(md)
        details = []
        for p in range(a, b + 1):
            src = norm(page_text(p))
            gs = grams(src)
            if not gs:
                continue
            cov = len(gs & gm) / len(gs)
            details.append((p, cov, len(gs)))
        if not details:
            continue
        bad = [d for d in details if d[1] < 0.55]
        avg = sum(d[1] for d in details) / len(details)
        flag = "!!" if bad else "ok"
        print(f"{flag} {rel}  pages {a}-{b}  avg={avg:.0%}  low:" + ",".join(f"p{p}:{c:.0%}" for p, c, n in bad))


if __name__ == "__main__":
    main()
