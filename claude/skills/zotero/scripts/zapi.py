"""Minimal Zotero web API helper (stdlib only). Key from env ZOTERO_API_KEY; see ../SKILL.md."""
import hashlib, json, os, time, urllib.parse, urllib.request

USER = "17403428"
BASE = f"https://api.zotero.org/users/{USER}"
KEY = os.environ["ZOTERO_API_KEY"]


def req(method, path, body=None, headers=None, raw=False):
    url = path if path.startswith("http") else BASE + path
    h = {"Zotero-API-Key": KEY, "Zotero-API-Version": "3"}
    h.update(headers or {})
    data = None
    if body is not None:
        if isinstance(body, (bytes, bytearray)):
            data = body
        elif isinstance(body, str):
            data = body.encode()
        else:
            data = json.dumps(body).encode()
            h.setdefault("Content-Type", "application/json")
    r = urllib.request.Request(url, data=data, method=method, headers=h)
    for attempt in range(4):
        try:
            with urllib.request.urlopen(r, timeout=120) as resp:
                out = resp.read()
                return (resp.status, dict(resp.headers), out) if raw else (json.loads(out) if out else None)
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and attempt < 3:
                time.sleep(int(e.headers.get("Retry-After", 5)))
                continue
            raise RuntimeError(f"{method} {url} -> {e.code} {e.read()[:300]!r}")
        except (urllib.error.URLError, OSError, TimeoutError):
            if attempt < 3:
                time.sleep(5 * (attempt + 1))
                continue
            raise


def all_items(top=True):
    out, start = [], 0
    while True:
        batch = req("GET", f"/items{'/top' if top else ''}?format=json&limit=100&start={start}")
        out += batch
        if len(batch) < 100:
            return out
        start += 100


def children(key):
    return req("GET", f"/items/{key}/children?format=json&limit=100")


def get(key):
    return req("GET", f"/items/{key}?format=json")


def patch(key, version, fields):
    return req("PATCH", f"/items/{key}", fields, {"If-Unmodified-Since-Version": str(version)})


def put(data):
    return req("PUT", f"/items/{data['key']}", data, {"If-Unmodified-Since-Version": str(data["version"])})


def create(items):
    r = req("POST", "/items", items)
    if r.get("failed"):
        raise RuntimeError(f"create failed: {r['failed']}")
    return [r["successful"][str(i)]["key"] for i in range(len(items))]


def trash(key):
    it = get(key)
    patch(key, it["version"], {"deleted": 1})


def link_attachment(parent, url, title):
    return create([{"itemType": "attachment", "parentItem": parent, "linkMode": "linked_url",
                    "title": title, "url": url, "contentType": "", "charset": "", "tags": [], "relations": {}}])[0]


def upload_file(parent, path, title, content_type="application/pdf", url=""):
    """Create an imported attachment under parent and upload the file bytes."""
    fn = os.path.basename(path)
    blob = open(path, "rb").read()
    md5 = hashlib.md5(blob).hexdigest()
    key = create([{"itemType": "attachment", "parentItem": parent,
                   "linkMode": "imported_url" if url else "imported_file",
                   "title": title, "url": url, "contentType": content_type, "charset": "",
                   "filename": fn, "tags": [], "relations": {}}])[0]
    mtime = int(os.path.getmtime(path) * 1000)
    try:
        auth = req("POST", f"/items/{key}/file",
               urllib.parse.urlencode({"md5": md5, "filename": fn, "filesize": len(blob), "mtime": mtime}),
               {"Content-Type": "application/x-www-form-urlencoded", "If-None-Match": "*"})
    except RuntimeError as e:
        trash(key)  # don't leave an empty attachment behind
        if "exceed quota" in str(e):
            raise QuotaFull(str(e))
        raise
    if auth.get("exists"):
        return key
    body = auth["prefix"].encode("latin-1") + blob + auth["suffix"].encode("latin-1")
    up = urllib.request.Request(auth["url"], data=body, method="POST", headers={"Content-Type": auth["contentType"]})
    with urllib.request.urlopen(up, timeout=300) as resp:
        assert resp.status in (200, 201), resp.status
    req("POST", f"/items/{key}/file", urllib.parse.urlencode({"upload": auth["uploadKey"]}),
        {"Content-Type": "application/x-www-form-urlencoded", "If-None-Match": "*"}, raw=True)
    return key


class QuotaFull(RuntimeError):
    pass


def link_file(parent, path, title):
    """Attach a local file by path (no upload; opens on this Mac only, does not sync)."""
    return create([{"itemType": "attachment", "parentItem": parent, "linkMode": "linked_file",
                    "title": title, "path": os.path.abspath(path), "contentType": "application/pdf",
                    "charset": "", "tags": [], "relations": {}}])[0]
