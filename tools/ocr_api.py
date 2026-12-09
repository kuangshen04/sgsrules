"""OCR one page via Umi-OCR local HTTP API; save raw box data + ordered text."""
import base64, io, json, os, sys, time, urllib.request
from PIL import Image

API = "http://127.0.0.1:1546/api/ocr"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGES = os.path.join(ROOT, "_work", "pages")
OUTJSON = os.path.join(ROOT, "_work", "ocr")
os.makedirs(OUTJSON, exist_ok=True)

OPTS = {
    "ocr.language": "models/config_chinese.txt",
    "ocr.cls": False,
    "ocr.limit_side_len": 999999,
    "tbpu.parser": "none",
    "tbpu.ignoreArea": [],
    "data.format": "dict",
}

SCALE = 2


def encode(path):
    im = Image.open(path).convert("RGB")
    if SCALE != 1:
        im = im.resize((im.width * SCALE, im.height * SCALE), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("ascii")


def ocr_page(page):
    src = os.path.join(PAGES, f"p{page:04d}.jpg")
    b64 = encode(src)
    body = json.dumps({"base64": b64, "options": OPTS}).encode("utf-8")
    req = urllib.request.Request(API, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as r:
        res = json.loads(r.read().decode("utf-8"))
    return res


def main():
    args = sys.argv[1:]
    if args and args[0] == "one":
        page = int(args[1])
        res = ocr_page(page)
        print(json.dumps(res, ensure_ascii=False, indent=1)[:4000])
        return
    a, b = int(args[0]), int(args[1])
    for page in range(a, b + 1):
        dst = os.path.join(OUTJSON, f"p{page:04d}.json")
        if os.path.exists(dst):
            continue
        t0 = time.time()
        try:
            res = ocr_page(page)
        except Exception as e:
            print(f"p{page:04d} ERROR {e}", flush=True)
            continue
        res["_page"] = page
        with open(dst, "w", encoding="utf-8") as f:
            json.dump(res, f, ensure_ascii=False)
        print(f"p{page:04d} code={res.get('code')} n={len(res.get('data') or [])} {time.time()-t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
