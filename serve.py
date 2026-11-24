#!/usr/bin/env python3
"""Local server for the hardware inventory.

Run:   python3 serve.py            (then open http://localhost:8765)
       python3 serve.py --port 9000

It serves the web page in app/, the images in images/, and a small JSON API that
reads and writes inventory.json. Only listens on this computer (127.0.0.1).
No packages needed beyond Python 3; Pillow (PIL) is used for resizing uploads
if it is installed.

API
  GET    /api/inventory                      whole inventory.json
  POST   /api/items                          create item (JSON body; id assigned from category)
  PUT    /api/items/<id>                     update item fields (JSON body, partial ok)
  DELETE /api/items/<id>                     delete item (its images move to images/deleted/)
  POST   /api/items/<id>/photos              add photo {"data": "<data: URL>"}
  DELETE /api/items/<id>/photos/<index>      remove photo (file moves to images/deleted/)
"""
import argparse
import base64
import io
import json
import mimetypes
import os
import re
import shutil
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "inventory.json"
IMAGES = ROOT / "images"
DELETED = IMAGES / "deleted"
UPLOADS = ROOT / "HardwarePics" / "uploads"
STATIC_DIRS = {"app": ROOT / "app", "images": IMAGES, "HardwarePics": ROOT / "HardwarePics"}
LOCK = threading.Lock()
MAX_BODY = 30 * 1024 * 1024
EDITABLE = {"name", "category", "quantity", "location", "part_number", "summary", "description",
            "specs", "tags", "confidence", "review", "order", "notes"}

try:
    from PIL import Image
except ImportError:  # uploads are then stored without resizing
    Image = None


def load():
    with open(DATA, encoding="utf-8") as f:
        return json.load(f)


def save(data):
    tmp = DATA.with_suffix(".json.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")
    os.replace(tmp, DATA)


def find(data, item_id):
    for i, it in enumerate(data["items"]):
        if it["id"] == item_id:
            return i, it
    return None, None


def next_id(data, category):
    prefix = next((c["prefix"] for c in data["categories"] if c["name"] == category), "MISC")
    nums = [int(m.group(1)) for it in data["items"]
            if (m := re.fullmatch(re.escape(prefix) + r"-(\d+)", it["id"]))]
    return f"{prefix}-{max(nums, default=0) + 1:03d}"


def clean(fields):
    out = {k: v for k, v in fields.items() if k in EDITABLE}
    if "quantity" in out:
        try:
            out["quantity"] = max(0, int(out["quantity"]))
        except (TypeError, ValueError):
            raise ValueError("quantity must be a whole number")
    if "specs" in out and not isinstance(out["specs"], dict):
        raise ValueError("specs must be an object")
    if "tags" in out and not isinstance(out["tags"], list):
        raise ValueError("tags must be a list")
    for k in ("name", "category"):
        if k in out and not str(out[k]).strip():
            raise ValueError(f"{k} cannot be empty")
    return out


def retire(rel_path):
    """Move an image into images/deleted/ instead of destroying it."""
    p = (ROOT / rel_path).resolve()
    if p.is_file() and IMAGES in p.parents and DELETED not in p.parents:
        DELETED.mkdir(parents=True, exist_ok=True)
        shutil.move(str(p), DELETED / f"{int(time.time())}-{p.name}")


def store_photo(item_id, data_url, existing):
    m = re.match(r"data:image/[\w.+-]+;base64,(.*)", data_url or "", re.S)
    if not m:
        raise ValueError("photo must be an image data: URL")
    raw = base64.b64decode(m.group(1))
    n = 1
    while (IMAGES / f"{item_id}-{n}.jpg").exists() or f"images/{item_id}-{n}.jpg" in existing:
        n += 1
    out = IMAGES / f"{item_id}-{n}.jpg"
    IMAGES.mkdir(exist_ok=True)
    UPLOADS.mkdir(parents=True, exist_ok=True)
    src = UPLOADS / f"{item_id}-{int(time.time())}.jpg"
    if Image:
        im = Image.open(io.BytesIO(raw))
        try:
            from PIL import ImageOps
            im = ImageOps.exif_transpose(im)  # browser uploads: trust EXIF
        except Exception:
            pass
        im = im.convert("RGB")
        im.save(src, "JPEG", quality=92)
        im.thumbnail((900, 900))
        im.save(out, "JPEG", quality=85, optimize=True)
    else:
        src.write_bytes(raw)
        out.write_bytes(raw)
    return {"file": f"images/{out.name}", "source": str(src.relative_to(ROOT))}


class Handler(BaseHTTPRequestHandler):
    server_version = "InventoryServer/1"

    def log_message(self, fmt, *args):
        if not self.path.startswith(("/images/", "/app/")):
            super().log_message(fmt, *args)

    # ---------- helpers
    def send_json(self, obj, status=200):
        body = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def error(self, status, msg):
        self.send_json({"error": msg}, status)

    def body(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n > MAX_BODY:
            raise ValueError("request too large")
        return json.loads(self.rfile.read(n) or b"{}")

    def same_origin(self):
        # Block other websites from writing to the inventory through your browser.
        origin = self.headers.get("Origin")
        return origin is None or urlparse(origin).hostname in ("localhost", "127.0.0.1")

    def route(self):
        return [unquote(p) for p in urlparse(self.path).path.strip("/").split("/") if p]

    # ---------- GET
    def do_GET(self):
        parts = self.route()
        if not parts:
            return self.static(ROOT / "app" / "index.html")
        if parts == ["api", "inventory"]:
            with LOCK:
                return self.send_json(load())
        if parts[0] in STATIC_DIRS and len(parts) > 1:
            base = STATIC_DIRS[parts[0]].resolve()
            p = base.joinpath(*parts[1:]).resolve()
            if base in p.parents and p.is_file():
                return self.static(p)
        self.error(404, "not found")

    def static(self, p):
        data = p.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", mimetypes.guess_type(p.name)[0] or "application/octet-stream")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(data)

    # ---------- writes
    def write(self, method):
        if not self.same_origin():
            return self.error(403, "cross-origin request refused")
        parts = self.route()
        if parts[:2] != ["api", "items"]:
            return self.error(404, "not found")
        try:
            payload = self.body() if method in ("POST", "PUT") else {}
            with LOCK:
                data = load()
                result, status = self.apply(method, parts[2:], payload, data)
                if status < 400:
                    save(data)
            self.send_json(result, status)
        except ValueError as e:
            self.error(400, str(e))
        except Exception as e:  # keep the server alive, report the problem
            self.error(500, f"{type(e).__name__}: {e}")

    def apply(self, method, rest, payload, data):
        if method == "POST" and not rest:
            fields = clean(payload)
            if not fields.get("name") or not fields.get("category"):
                raise ValueError("name and category are required")
            item = {"id": next_id(data, fields["category"]), "name": "", "category": "", "quantity": 1,
                    "location": "", "part_number": "", "summary": "", "description": "", "specs": {},
                    "tags": [], "photos": [], "confidence": "high", "review": "", "order": None, "notes": ""}
            item.update(fields)
            data["items"].append(item)
            return item, 201
        if not rest:
            return {"error": "item id missing"}, 400
        idx, item = find(data, rest[0])
        if item is None:
            return {"error": f"no item {rest[0]}"}, 404
        if len(rest) == 1:
            if method == "PUT":
                fields = clean(payload)
                if "category" in fields and fields["category"] not in {c["name"] for c in data["categories"]}:
                    raise ValueError("unknown category")
                item.update(fields)
                return item, 200
            if method == "DELETE":
                for ph in item.get("photos", []):
                    retire(ph["file"])
                del data["items"][idx]
                return {"deleted": item["id"]}, 200
        if len(rest) >= 2 and rest[1] == "photos":
            if method == "POST" and len(rest) == 2:
                ph = store_photo(item["id"], payload.get("data"), {p["file"] for p in item["photos"]})
                item["photos"].append(ph)
                return item, 201
            if method == "DELETE" and len(rest) == 3:
                try:
                    ph = item["photos"].pop(int(rest[2]))
                except (ValueError, IndexError):
                    return {"error": "no such photo"}, 404
                retire(ph["file"])
                return item, 200
        return {"error": "unsupported"}, 405

    def do_POST(self):
        self.write("POST")

    def do_PUT(self):
        self.write("PUT")

    def do_DELETE(self):
        self.write("DELETE")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)
    port = ap.parse_args().port
    print(f"Hardware inventory running at http://localhost:{port}  (Ctrl+C to stop)")
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
