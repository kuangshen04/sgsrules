"""Crop a region of a page image and upscale it, for manual reading of tables/small text.

usage: python tools/crop.py <page> <x0,y0,x1,y1> [scale] [outname]
coordinates are in original 848x1200 image space.
"""
import os, sys
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGES = os.path.join(ROOT, "_work", "pages")
OUT = os.path.join(ROOT, "_work", "crops")
os.makedirs(OUT, exist_ok=True)

page = int(sys.argv[1])
x0, y0, x1, y1 = [int(v) for v in sys.argv[2].split(",")]
scale = float(sys.argv[3]) if len(sys.argv) > 3 else 2.0
name = sys.argv[4] if len(sys.argv) > 4 else f"p{page:04d}_{x0}_{y0}_{x1}_{y1}"

im = Image.open(os.path.join(PAGES, f"p{page:04d}.jpg")).convert("RGB")
crop = im.crop((x0, y0, x1, y1))
crop = crop.resize((int(crop.width * scale), int(crop.height * scale)), Image.LANCZOS)
dst = os.path.join(OUT, f"{name}.png")
crop.save(dst)
print(dst, crop.size)
