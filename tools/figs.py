"""Save a crop of a page as a figure asset for the docs.

usage: python tools/figs.py <page> <x0,y0,x1,y1> <slug> [scale]
writes docs/public/figs/pXXXX_slug.png and prints the markdown snippet.
"""
import os, sys
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGES = os.path.join(ROOT, "_work", "pages")
OUT = os.path.join(ROOT, "docs", "public", "figs")
os.makedirs(OUT, exist_ok=True)

page = int(sys.argv[1])
x0, y0, x1, y1 = [int(v) for v in sys.argv[2].split(",")]
slug = sys.argv[3]
scale = float(sys.argv[4]) if len(sys.argv) > 4 else 2.0

im = Image.open(os.path.join(PAGES, f"p{page:04d}.jpg")).convert("RGB")
crop = im.crop((x0, y0, x1, y1))
if scale != 1:
    crop = crop.resize((int(crop.width * scale), int(crop.height * scale)), Image.LANCZOS)
name = f"p{page:04d}_{slug}.png"
crop.save(os.path.join(OUT, name))
print(f"saved {name} {crop.size}")
print(f"![图](/figs/{name})")
