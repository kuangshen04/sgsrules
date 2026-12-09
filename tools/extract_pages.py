"""Extract each PDF page's embedded JPEG into work/pages/pXXXX.jpg (raw stream, lossless)."""
import os, sys
from pypdf import PdfReader

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PDF = os.path.join(ROOT, "三国杀官方规则集V2.2.pdf")
OUT = os.path.join(ROOT, "_work", "pages")
os.makedirs(OUT, exist_ok=True)

r = PdfReader(PDF)
n = len(r.pages)
start = int(sys.argv[1]) if len(sys.argv) > 1 else 1
end = int(sys.argv[2]) if len(sys.argv) > 2 else n
for i in range(start - 1, min(end, n)):
    path = os.path.join(OUT, f"p{i+1:04d}.jpg")
    if os.path.exists(path):
        continue
    page = r.pages[i]
    xo = page["/Resources"]["/XObject"]
    obj = xo["/Im0"].get_object()
    data = obj._data
    with open(path, "wb") as f:
        f.write(data)
print(f"extracted pages {start}-{end} into {OUT}")
