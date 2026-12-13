"""A stand-in for Cloud Storage's JSON API, for the store's tests: an HTTP server on 127.0.0.1 that keeps objects in
memory and behaves like the real bucket wherever the store depends on it:

  - a bearer token is required (401 without it, or with another);
  - ifGenerationMatch preconditions (412), and a generation that changes on every write;
  - the store's service account: it reads and adds anywhere, replaces only under renders/ (403 elsewhere), and never
    deletes (403); it may read the bucket's own settings;
  - multipart and resumable uploads (308 with a Range header, pieces kept in multiples of 256 KiB, status queries,
    sessions that can be lost), and md5Hash checked against the bytes received (400);
  - listing with prefix, delimiter and pages; ranged downloads; reads pinned to a generation.

Faults test what the client does when a request dies. fake.fault(kind, match) queues one for the first request
`match(method, path, params)` accepts:
    "503"         answer 503, do nothing
    "drop"        close the connection, do nothing
    "half"        (a piece of a resumable upload) keep its first half, then close the connection
    "lose-reply"  do the request, then close the connection without answering
    "forget"      (a piece of a resumable upload) answer 404 and forget the session
    a function    call it first (to change the bucket under the request), then carry on as usual
"""
from __future__ import annotations

import base64
import hashlib
import json
import socket
import threading
import urllib.parse
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

STEP = 256 * 1024


class Fake:
    def __init__(self, bucket: str = "test-bucket", token: str = "test-token", page: int = 1000):
        self.bucket, self.token, self.page = bucket, token, page
        self.objects: dict[str, dict] = {}
        self.replaced: list[dict] = []  # generations that a later write replaced (only ever under renders/)
        self.sessions: dict[str, dict] = {}
        self.requests: list[tuple[str, str, dict]] = []
        self.auth: list[list] = []  # each request's headers, as (name, value) pairs
        self.faults: list[tuple[object, object]] = []
        self.generation = 1700000000000000
        self.lock = threading.RLock()
        self.server = None

    # ---- life
    def start(self) -> "Fake":
        fake = self

        class Handler(_Handler):
            pass

        Handler.fake = fake
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        return self

    def stop(self):
        if self.server:
            self.server.shutdown()
            self.server.server_close()

    @property
    def base(self) -> str:
        return f"http://127.0.0.1:{self.server.server_address[1]}"

    def fault(self, kind, match=lambda method, path, params: True):
        self.faults.append((kind, match))

    def take_fault(self, method: str, path: str, params: dict):
        with self.lock:
            for i, (kind, match) in enumerate(self.faults):
                if match(method, path, params):
                    del self.faults[i]
                    return kind
        return None

    # ---- the bucket
    def put(self, name: str, data: bytes, res: dict | None = None, params: dict | None = None) -> tuple[int, dict]:
        res, params = res or {}, params or {}
        with self.lock:
            old = self.objects.get(name)
            want = params.get("ifGenerationMatch")
            if want is not None and str(old["generation"] if old else 0) != str(want):
                return 412, _error(412, "At least one of the pre-conditions you specified did not hold.")
            if old is not None and not name.startswith("renders/"):
                return 403, _error(403, "the account does not have storage.objects.delete access to the object")
            md5 = base64.b64encode(hashlib.md5(data).digest()).decode("ascii")
            if res.get("md5Hash") and res["md5Hash"] != md5:
                return 400, _error(400, "Provided MD5 hash did not match the computed MD5 hash of the data.")
            self.generation += 1
            if old is not None:
                self.replaced.append(old)
            self.objects[name] = {"name": name, "data": bytes(data), "generation": self.generation, "md5Hash": md5,
                                  "contentType": res.get("contentType") or "application/octet-stream",
                                  "metadata": dict(res.get("metadata") or {}),
                                  "cacheControl": res.get("cacheControl")}
            return 200, self.meta(self.objects[name])

    def meta(self, o: dict) -> dict:
        m = {"kind": "storage#object", "name": o["name"], "bucket": self.bucket, "size": str(len(o["data"])),
             "generation": str(o["generation"]), "md5Hash": o["md5Hash"], "contentType": o["contentType"],
             "updated": "2026-12-13T00:00:00.000Z"}
        if o["metadata"]:
            m["metadata"] = o["metadata"]
        if o["cacheControl"]:
            m["cacheControl"] = o["cacheControl"]
        return m


def _error(code: int, message: str) -> dict:
    return {"error": {"code": code, "message": message, "errors": [{"message": message}]}}


class _Handler(BaseHTTPRequestHandler):
    fake: Fake
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    # ---- plumbing
    def _send(self, status: int, body: dict | bytes = b"", headers: dict | None = None,
              ctype: str = "application/json; charset=UTF-8"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def _drop(self):
        self.close_connection = True
        try:
            self.connection.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass

    def _handle(self, method: str):
        fake = self.fake
        url = urllib.parse.urlsplit(self.path)
        params = dict(urllib.parse.parse_qsl(url.query, keep_blank_values=True))
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        with fake.lock:
            fake.requests.append((method, url.path, params))
            fake.auth.append(list(self.headers.items()))
        if self.headers.get("Authorization") != f"Bearer {fake.token}":
            return self._send(401, _error(401, "Anonymous caller does not have access, or the token has expired."))
        kind = fake.take_fault(method, url.path, params)
        if callable(kind):
            kind()
            kind = None
        if kind == "503":
            return self._send(503, _error(503, "Service Unavailable"))
        if kind == "drop":
            return self._drop()
        answer = self._route(method, url.path, params, body, kind)
        if answer is None or kind == "lose-reply":
            return self._drop()
        self._send(*answer)

    def do_GET(self):
        self._handle("GET")

    def do_POST(self):
        self._handle("POST")

    def do_PUT(self):
        self._handle("PUT")

    def do_DELETE(self):
        self._handle("DELETE")

    # ---- the API
    def _route(self, method: str, path: str, params: dict, body: bytes, kind):
        fake = self.fake
        b = urllib.parse.quote(fake.bucket, safe="")
        if method == "DELETE":
            return 403, _error(403, "the account does not have storage.objects.delete access")
        if path == f"/storage/v1/b/{b}" and method == "GET":
            return 200, {"name": fake.bucket, "location": "US-EAST1", "locationType": "region",
                         "storageClass": "STANDARD", "autoclass": {"enabled": True, "terminalStorageClass": "ARCHIVE"},
                         "softDeletePolicy": {"retentionDurationSeconds": "2592000"},
                         "iamConfiguration": {"uniformBucketLevelAccess": {"enabled": True},
                                              "publicAccessPrevention": "enforced"}}
        if path == f"/storage/v1/b/{b}/o" and method == "GET":
            return self._list(params)
        if path.startswith(f"/storage/v1/b/{b}/o/") and method == "GET":
            return self._get(urllib.parse.unquote(path[len(f"/storage/v1/b/{b}/o/"):]), params)
        if path == f"/upload/storage/v1/b/{b}/o" and method == "POST":
            return self._upload(params, body)
        if path == f"/upload/storage/v1/b/{b}/o" and method == "PUT" and params.get("upload_id"):
            return self._piece(params, body, kind)
        return 404, _error(404, f"no such endpoint: {method} {path}")

    def _list(self, params: dict):
        fake = self.fake
        prefix, delim = params.get("prefix", ""), params.get("delimiter")
        with fake.lock:
            names = sorted(n for n in fake.objects if n.startswith(prefix))
            rows = []  # (sort key, kind, value): objects and common prefixes share the pages, as in the real API
            seen = set()
            for n in names:
                rest = n[len(prefix):]
                if delim and delim in rest:
                    p = prefix + rest.split(delim, 1)[0] + delim
                    if p not in seen:
                        seen.add(p)
                        rows.append((p, "prefix", p))
                else:
                    rows.append((n, "item", fake.meta(fake.objects[n])))
        rows.sort(key=lambda r: r[0])
        token = params.get("pageToken")
        if token:
            rows = [r for r in rows if r[0] > token]
        size = min(int(params.get("maxResults") or 1000), fake.page)
        page, more = rows[:size], rows[size:]
        out: dict = {"kind": "storage#objects"}
        items = [v for _, k, v in page if k == "item"]
        prefixes = [v for _, k, v in page if k == "prefix"]
        if items:
            out["items"] = items
        if prefixes:
            out["prefixes"] = prefixes
        if more:
            out["nextPageToken"] = page[-1][0]
        return 200, out

    def _get(self, name: str, params: dict):
        fake = self.fake
        with fake.lock:
            o = fake.objects.get(name)
            if o is None or (params.get("generation") and str(o["generation"]) != params["generation"]):
                return 404, _error(404, f"No such object: {fake.bucket}/{name}")
            if params.get("alt") != "media":
                return 200, fake.meta(o)
            data = o["data"]
        rng = self.headers.get("Range")
        if rng:
            a, _, z = rng.split("=", 1)[1].partition("-")
            a, z = int(a), min(int(z), len(data) - 1)
            return 206, data[a:z + 1], {"Content-Range": f"bytes {a}-{z}/{len(data)}"}, o["contentType"]
        return 200, data, {}, o["contentType"]

    def _upload(self, params: dict, body: bytes):
        fake = self.fake
        kind = params.get("uploadType")
        if kind == "media":
            return fake.put(params["name"], body, {"contentType": self.headers.get("Content-Type")}, params)
        if kind == "multipart":
            boundary = self.headers["Content-Type"].split("boundary=", 1)[1].encode()
            parts = body.split(b"--" + boundary)
            head = parts[1].split(b"\r\n\r\n", 1)[1].rsplit(b"\r\n", 1)[0]
            data = parts[2].split(b"\r\n\r\n", 1)[1].rsplit(b"\r\n", 1)[0]
            res = json.loads(head.decode("utf-8"))
            return fake.put(params.get("name") or res["name"], data, res, params)
        if kind == "resumable":
            res = json.loads(body.decode("utf-8")) if body else {}
            sid = uuid.uuid4().hex
            with fake.lock:
                fake.sessions[sid] = {"name": params.get("name") or res["name"], "res": res, "params": dict(params),
                                      "data": bytearray(), "done": None,
                                      "size": int(self.headers.get("X-Upload-Content-Length") or -1)}
            b = urllib.parse.quote(fake.bucket, safe="")
            return 200, b"", {"Location": f"{fake.base}/upload/storage/v1/b/{b}/o?uploadType=resumable"
                                          f"&upload_id={sid}"}
        return 400, _error(400, f"unknown uploadType {kind!r}")

    def _piece(self, params: dict, body: bytes, kind):
        fake = self.fake
        with fake.lock:
            s = fake.sessions.get(params["upload_id"])
            if s is None or kind == "forget":
                fake.sessions.pop(params["upload_id"], None)
                return 404, _error(404, "the upload session was not found")
            if s["done"] is not None:
                return s["done"]
            rng = self.headers.get("Content-Range") or ""
            span, _, total = rng.replace("bytes ", "", 1).partition("/")

            def incomplete():
                held = len(s["data"])
                return 308, b"", ({"Range": f"bytes=0-{held - 1}"} if held else {})

            if span == "*":
                return incomplete()
            a, z = (int(x) for x in span.split("-"))
            if a != len(s["data"]) or z - a + 1 != len(body):
                return incomplete()  # not where the session is: the client asks and sends from there
            last = total != "*" and z + 1 == int(total)
            if kind == "half":
                s["data"] += body[:len(body) // 2 // STEP * STEP]
                return None
            if not last:
                if len(body) % STEP:
                    return 400, _error(400, "a piece that is not the last must be a multiple of 256 KiB")
                s["data"] += body
                return incomplete()
            s["data"] += body
            s["done"] = fake.put(s["name"], bytes(s["data"]), s["res"],
                                 {k: v for k, v in s["params"].items() if k == "ifGenerationMatch"})
            s["data"] = bytearray()  # the object holds the bytes now
            return s["done"]
