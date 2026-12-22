"""Google Cloud Storage for the films' outputs (docs/STORAGE.md): a small JSON-API client. Standard library only.

Credentials
    No key file anywhere, and no long-lived secret is ever stored. Five ways in:
      - CINEMA_GCS_AUTH=codex-oidc: use the Google Cloud identity attached to the private edit environment.
        gcloud handles federation and renewal. No service account signing privilege is needed for editing.
      - CINEMA_GCS_TOKEN: a short-lived access token to send as it is (the one scripts/setup_storage.sh prints);
      - nothing at all: in a Claude Code cloud session the owner enters that token in the session's secure form, and
        the session's network proxy adds it to every request to storage.googleapis.com. This code never sees it
        (a request that comes back 401 is tried once more with a placeholder header for the proxy to replace);
      - the studio site's Vercel function (docs/SITE.md): it proves who it is with the OIDC token Vercel hands each
        request (x-vercel-oidc-token), Google's token exchange (STS) turns that into a federated token, and IAM
        Credentials into a one-hour token for the storage service account (Workload Identity Federation, set up by
        scripts/setup_site.sh). As zwangab91/storyvid's site does;
      - the Cloud Run job that runs the site's asks (docs/CLOUD_RUN.md; CLOUD_RUN_JOB or K_SERVICE is set there): the
        metadata server hands out tokens for the service account the job runs as (MetadataToken), and links are
        signed as that account.
Links
    The site shows media through V4 signed links, signed by the service account with its own Google-held key
    (IAM Credentials signBlob; no key file). The signing time is rounded down to a 6-hour step, so a reload gets the
    same link (the browser's cache works) and every link handed out stays valid for at least 6 more hours.
Writes
    The store's service account can add files but not delete or overwrite them (except under renders/), so every
    write here is create-only (ifGenerationMatch=0) unless it is a render. A create that finds the name taken raises
    PreconditionFailed; callers that name files by content treat that as "already saved".
Large files
    A film's master is hundreds of megabytes, so anything over SMALL goes up as a resumable upload in pieces of CHUNK:
    a dropped connection costs one piece, not the file. Every upload carries the file's MD5, which Cloud Storage
    checks against the bytes it received before it creates the object. Downloads come down in pieces the same way.
"""
from __future__ import annotations

import base64
import hashlib
import http.client
import json
import os
import random
import re
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

STORAGE = "https://storage.googleapis.com"
STS = "https://sts.googleapis.com/v1/token"
IAM_CREDENTIALS = "https://iamcredentials.googleapis.com/v1"
METADATA = "http://metadata.google.internal/computeMetadata/v1"  # only reachable inside Google Cloud (Cloud Run)
SCOPE = "https://www.googleapis.com/auth/cloud-platform"  # storage, and signBlob as itself
LINK_STEP = 6 * 3600      # signed links are made again every 6 hours ...
LINK_EXPIRES = 12 * 3600  # ... and each lives 12 hours, so any link handed out works for at least 6 more hours
HERE = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(HERE, "store.json")
PLACEHOLDER = "added-by-the-session-proxy"  # never a real token: see "Credentials" above
SMALL = 4 << 20   # up to this size a file goes up in one request
CHUNK = 16 << 20  # larger ones in pieces of this size (Cloud Storage wants a multiple of 256 KiB)
STEP = 256 << 10  # that multiple; a piece is never smaller

TYPES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp",
         ".wav": "audio/wav", ".mp3": "audio/mpeg", ".m4a": "audio/mp4", ".mp4": "video/mp4", ".webm": "video/webm",
         ".json": "application/json", ".txt": "text/plain; charset=utf-8", ".srt": "text/plain; charset=utf-8",
         ".md": "text/markdown; charset=utf-8", ".py": "text/x-python; charset=utf-8"}


def content_type(name: str) -> str:
    return TYPES.get(os.path.splitext(name)[1].lower(), "application/octet-stream")


class StoreError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


class NotFound(StoreError):
    def __init__(self, message: str = "not found"):
        super().__init__(404, message)


class PreconditionFailed(StoreError):
    """A create-only write found the name taken (or a generation did not match)."""

    def __init__(self, message: str = "the object already exists"):
        super().__init__(412, message)


class Denied(StoreError):
    """No access (401: no token, or one that has expired; 403: the token's account may not do this)."""


class _Transient(Exception):
    pass


class _OffsetUnknown(StoreError):
    """An upload may have committed, but the session stopped answering status queries."""


class _SessionLost(Exception):
    pass


def load_config(path: str | None = None, env=None) -> dict | None:
    """The bucket's settings: CINEMA_STORE (the JSON that scripts/setup_storage.sh prints) or studio/store.json."""
    env = os.environ if env is None else env
    text = env.get("CINEMA_STORE")
    try:
        if text:
            cfg = json.loads(text)
        else:
            with open(path or CONFIG_PATH, encoding="utf-8") as f:
                cfg = json.load(f)
    except (OSError, ValueError):
        return None
    return cfg if isinstance(cfg, dict) and cfg.get("bucket") else None


def _message(status: int, body: bytes) -> str:
    try:
        b = json.loads(body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return f"HTTP {status}"
    err = b.get("error") if isinstance(b, dict) else None
    if isinstance(err, dict):
        return f"HTTP {status}: {err.get('message') or err}"
    return f"HTTP {status}: {err or b}"


def _q(name: str) -> str:
    return urllib.parse.quote(name, safe="")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **kw):  # 308 is Cloud Storage's "resume incomplete", not somewhere to go
        return None


def _opener(base: str):
    handlers: list = [_NoRedirect()]
    if (urllib.parse.urlsplit(base).hostname or "") in ("127.0.0.1", "localhost", "::1"):
        handlers.append(urllib.request.ProxyHandler({}))  # the tests' stand-in server is reached directly
    return urllib.request.build_opener(*handlers)


class CodexToken:
    """Use the cloud environment's gcloud credential chain. Cache briefly across concurrent transfers."""

    def __init__(self, project: str, clock=time.monotonic):
        self.project = project
        self.clock = clock
        self._lock = threading.Lock()
        self._token = None
        self._until = 0.0

    def invalidate(self, rejected: str):
        with self._lock:
            if self._token == rejected:
                self._token = None

    def __call__(self) -> str:
        with self._lock:
            if self._token and self.clock() < self._until:
                return self._token
            child = {k: v for k, v in os.environ.items() if k not in
                     ("GEMINI_API_KEY", "FAL_KEY", "CINEMA_GCS_TOKEN")}
            child.update(CLOUDSDK_CORE_DISABLE_PROMPTS="1", CLOUDSDK_CORE_LOG_HTTP="false",
                         CLOUDSDK_CORE_DISABLE_FILE_LOGGING="true", CLOUDSDK_COMPONENT_MANAGER_DISABLE_UPDATE_CHECK="1")
            try:
                result = subprocess.run(
                    ["gcloud", "--quiet", "--project=" + self.project, "auth", "print-access-token"],
                    stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                    env=child, timeout=45, check=True)
                value = result.stdout.decode("ascii").strip()
            except FileNotFoundError:
                raise Denied(401, "gcloud is missing. Activate the prepared cloud edit environment.") from None
            except (OSError, subprocess.SubprocessError, UnicodeError):
                raise Denied(401, "Check the attached Google Cloud identity, network and trust policy.") from None
            if not value or any(not 33 <= ord(c) <= 126 for c in value):
                raise Denied(401, "Unexpected credential response from gcloud.")
            # The CLI can return a cached token with less than an hour left. A 401 forces one fresh lookup.
            self._token, self._until = value, self.clock() + 240
            return value


class Bucket:
    """One bucket through the JSON API. token: an access token to send, or a function returning one (Federated);
    None sends none (see the module notes). signer: the service account's signature of bytes, for signed links
    (Federated.sign, or signer_for a static token); service_account: whose key that is."""

    LIST_FIELDS = "items(name,size,generation,updated,contentType,metadata,md5Hash),prefixes,nextPageToken"

    def __init__(self, name: str, token=None, base: str = STORAGE, timeout: float = 120.0,
                 retries: int = 6, chunk: int = CHUNK, small: int = SMALL, backoff: float = 1.5,
                 signer=None, service_account: str | None = None, download_chunk: int | None = None):
        self.name = name
        self.token = token
        self.signer = signer
        self.service_account = service_account
        self._links: dict = {}
        self._links_lock = threading.Lock()
        self.base = base.rstrip("/")
        self.timeout = timeout
        self.retries = retries
        self.chunk = chunk
        if download_chunk is not None and download_chunk <= 0:
            raise ValueError("download_chunk must be positive")
        self.download_chunk = download_chunk
        self.small = small
        self.backoff = backoff
        self._open = _opener(self.base)
        self._placeholder_tried = False

    # ---- requests
    def _sleep(self, attempt: int):
        if self.backoff:
            time.sleep(min(30.0, self.backoff * 2 ** attempt) * (0.5 + random.random() / 2))

    def _once(self, method: str, url: str, headers: dict | None = None, data: bytes | None = None,
              timeout: float | None = None):
        """One request, as it went: (status, headers, body). Raises _Transient if no answer came."""
        if isinstance(self.token, CodexToken):
            # This covers resumable session URLs as well as normal object operations.
            dest = urllib.parse.urlsplit(url)
            if dest.scheme != "https" or dest.netloc not in ("storage.googleapis.com", "storage.googleapis.com:443"):
                raise Denied(403, "Refused to send cloud credentials outside Google Cloud Storage.")
        token = self.token() if callable(self.token) else self.token
        result = self._request(method, url, headers, data, timeout, token)
        if result[0] == 401 and isinstance(self.token, CodexToken):
            self.token.invalidate(token)
            result = self._request(method, url, headers, data, timeout, self.token())
        return result

    def _request(self, method, url, headers, data, timeout, token):
        h = dict(headers or {})
        if token:
            h["Authorization"] = f"Bearer {token}"
        req = urllib.request.Request(url, data=data, method=method, headers=h)
        try:
            with self._open.open(req, timeout=timeout or self.timeout) as r:
                return r.status, r.headers, r.read()
        except urllib.error.HTTPError as e:
            try:
                body = e.read()
            except (OSError, http.client.HTTPException):
                body = b""
            return e.code, e.headers, body
        except (urllib.error.URLError, OSError, http.client.HTTPException) as e:
            raise _Transient(f"could not reach Google Cloud Storage: {e}") from None

    def _fail(self, status: int, body: bytes):
        """Raise what a final (not retried) answer means."""
        if status == 404:
            raise NotFound(f"gs://{self.name}: not found")
        if status == 412:
            raise PreconditionFailed()
        if status in (401, 403) and isinstance(self.token, CodexToken):
            raise Denied(status, "Cloud storage refused access. Check the OIDC attachment and bucket conditions.")
        if status == 401:
            raise Denied(401, "Google Cloud Storage refused the request: no access token reached it, or it has expired "
                              "(they last an hour, or up to 12 with HOURS=12). Run scripts/setup_storage.sh in "
                              f"Cloud Shell for a new one ({_message(status, body)})")
        if status == 403:
            raise Denied(403, f"Google Cloud Storage: the token's account may not do this ({_message(status, body)})")
        raise StoreError(status if status == 400 else 502, f"Google Cloud Storage: {_message(status, body)}")

    def _call(self, method: str, url: str, *, params: dict | None = None, headers: dict | None = None,
              data: bytes | None = None, ok=(200,), timeout: float | None = None):
        """A request with retries for transient failures (these are storage calls, never paid ones). A retried write
        whose first try landed answers 412: content-named writers check the size, version writers a save id."""
        if params:
            url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
        last = None
        for attempt in range(self.retries):
            try:
                status, h, body = self._once(method, url, headers, data, timeout)
            except _Transient as e:
                last = StoreError(502, str(e))
                self._sleep(attempt)
                continue
            if status in ok:
                return status, h, body
            if status in (408, 429) or status >= 500:
                last = StoreError(502, f"Google Cloud Storage: {_message(status, body)}")
                self._sleep(attempt)
                continue
            if status == 401 and self.token is None and not self._placeholder_tried:
                self._placeholder_tried = True
                self.token = PLACEHOLDER
                continue
            self._fail(status, body)
        raise last or StoreError(502, "Google Cloud Storage did not answer")

    def _o(self, name: str) -> str:
        return f"{self.base}/storage/v1/b/{_q(self.name)}/o/{_q(name)}"

    # ---- reads
    def settings(self) -> dict:
        """The bucket's own settings (where it is, who may read it, Autoclass, soft delete), to check them."""
        fields = "name,location,locationType,storageClass,autoclass,softDeletePolicy,iamConfiguration,lifecycle"
        return json.loads(self._call("GET", f"{self.base}/storage/v1/b/{_q(self.name)}", params={"fields": fields})[2])

    def meta(self, name: str) -> dict | None:
        try:
            return json.loads(self._call("GET", self._o(name))[2])
        except NotFound:
            return None

    def read(self, name: str, generation: str | int | None = None) -> bytes:
        params = {"alt": "media"}
        if generation not in (None, ""):
            params["generation"] = str(generation)
        return self._call("GET", self._o(name), params=params)[2]

    def read_json(self, name: str, generation=None):
        return json.loads(self.read(name, generation).decode("utf-8"))

    def read_range(self, name: str, start: int, end: int) -> tuple[int, int, bytes, str]:
        """Bytes start..end (inclusive) of an object, as the local studio site hands media to a browser.
        -> (status 200 or 206, the object's size, the bytes, its content type)."""
        status, h, body = self._call("GET", self._o(name), params={"alt": "media"}, ok=(200, 206, 416),
                                     headers={"Range": f"bytes={start}-{end}"})
        if status == 416:  # the range starts past the end: the browser gets the same answer
            raise StoreError(416, "requested range not satisfiable")
        total = len(body)
        rng = h.get("Content-Range") or ""
        if "/" in rng and rng.rsplit("/", 1)[1].isdigit():
            total = int(rng.rsplit("/", 1)[1])
        return status, total, body, (h.get("Content-Type") or content_type(name))

    # ---- links
    def signed_url(self, name: str, now: float | None = None) -> str:
        """A V4 signed GET link for `name` (see "Links" in the module notes)."""
        if not (self.signer and self.service_account):
            raise StoreError(500, "no signer for media links: the site needs the service account's credentials")
        t = int((now if now is not None else time.time()) // LINK_STEP * LINK_STEP)
        with self._links_lock:
            got = self._links.get((name, t))
        if got:
            return got
        url = sign_url(self.name, name, self.service_account, self.signer, t, LINK_EXPIRES,
                       host=urllib.parse.urlsplit(self.base).netloc or "storage.googleapis.com",
                       scheme=urllib.parse.urlsplit(self.base).scheme or "https")
        with self._links_lock:
            if len(self._links) > 20000:
                self._links.clear()
            self._links[(name, t)] = url
        return url

    def download(self, name: str, path: str | None = None, generation=None, size: int | None = None, sink=None) -> int:
        """Bring an object down in pieces: into a file (written whole, then moved into place), or piece by piece to
        `sink` (a function taking bytes). -> bytes."""
        if size is None:
            m = self.meta(name)
            if m is None:
                raise NotFound(f"gs://{self.name}/{name}: not found")
            size = int(m.get("size") or 0)
            generation = generation if generation not in (None, "") else m.get("generation")
        params = {"alt": "media"}
        if generation not in (None, ""):
            params["generation"] = str(generation)
        tmp, f = None, None
        if sink is None:
            os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
            tmp = f"{path}.part-{uuid.uuid4().hex[:8]}"
            f = open(tmp, "wb")
            sink = f.write
        try:
            got = 0
            while got < size:
                end = min(size, got + (self.download_chunk or self.chunk)) - 1
                _, _, body = self._call("GET", self._o(name), params=params, ok=(200, 206),
                                        headers={"Range": f"bytes={got}-{end}"})
                if not body:
                    raise StoreError(502, f"gs://{self.name}/{name}: the download stopped at byte {got} of {size}")
                sink(body)
                got += len(body)
            if got != size:
                raise StoreError(502, f"gs://{self.name}/{name}: got {got} bytes, expected {size}")
        except BaseException:
            if f is not None:
                f.close()
                os.remove(tmp)
            raise
        if f is not None:
            f.close()
            os.replace(tmp, path)
        return size

    def list(self, prefix: str = "", delimiter: str | None = None, page: int = 1000) -> tuple[list, list]:
        """-> (objects, prefixes) under `prefix`, every page."""
        items, prefixes, token = [], [], None
        while True:
            params = {"prefix": prefix, "maxResults": str(page), "fields": self.LIST_FIELDS}
            if delimiter:
                params["delimiter"] = delimiter
            if token:
                params["pageToken"] = token
            b = json.loads(self._call("GET", f"{self.base}/storage/v1/b/{_q(self.name)}/o", params=params)[2])
            items += b.get("items") or []
            prefixes += b.get("prefixes") or []
            token = b.get("nextPageToken")
            if not token:
                return items, prefixes

    # ---- writes
    def upload(self, name: str, data: bytes | None = None, path: str | None = None, *, create_only: bool = True,
               metadata: dict | None = None, ctype: str | None = None, if_generation: str | None = None,
               cache_control: str | None = None, md5: str | None = None, progress=None) -> dict:
        """Save bytes (or a file) as `name`. create_only (the default): fail with PreconditionFailed if it exists.
        if_generation (with create_only=False): replace only that generation of it. md5: the content's MD5 in base64;
        Cloud Storage then refuses bytes that do not match it. progress(n): called as n more bytes are stored."""
        ctype = ctype or content_type(name)
        size = len(data) if data is not None else os.path.getsize(path)
        params = {"name": name}
        if create_only:
            params["ifGenerationMatch"] = "0"
        elif if_generation is not None:
            params["ifGenerationMatch"] = str(if_generation)
        res: dict = {"name": name, "contentType": ctype}
        if metadata:
            res["metadata"] = {k: str(v) for k, v in metadata.items()}
        if cache_control:
            res["cacheControl"] = cache_control
        if md5:
            res["md5Hash"] = md5
        url = f"{self.base}/upload/storage/v1/b/{_q(self.name)}/o"
        progress = progress or (lambda n: None)
        if size <= self.small:
            if data is None:
                with open(path, "rb") as f:
                    data = f.read()
            boundary = "cinema-" + uuid.uuid4().hex
            payload = (f"--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n").encode() + \
                json.dumps(res).encode("utf-8") + (f"\r\n--{boundary}\r\nContent-Type: {ctype}\r\n\r\n").encode() + \
                data + f"\r\n--{boundary}--\r\n".encode()
            _, _, body = self._call("POST", url, params={**params, "uploadType": "multipart"}, data=payload,
                                    headers={"Content-Type": f"multipart/related; boundary={boundary}"})
            progress(size)
            return json.loads(body)
        if data is not None:
            def read(offset: int, n: int) -> bytes:
                return data[offset:offset + n]
            return self._resumable(url, params, res, ctype, size, read, progress)
        with open(path, "rb") as f:
            def read(offset: int, n: int) -> bytes:
                f.seek(offset)
                return f.read(n)
            return self._resumable(url, params, res, ctype, size, read, progress)

    def _resumable(self, url: str, params: dict, res: dict, ctype: str, size: int, read, progress) -> dict:
        done = 0  # bytes reported to `progress` so far (a session that starts again does not count them twice)

        def stored(total: int):
            nonlocal done
            if total > done:
                progress(total - done)
                done = total

        for _ in range(3):  # a session that Cloud Storage has dropped starts again from nothing
            _, h, _ = self._call("POST", url, params={**params, "uploadType": "resumable"},
                                 data=json.dumps(res).encode("utf-8"),
                                 headers={"Content-Type": "application/json; charset=UTF-8",
                                          "X-Upload-Content-Type": ctype, "X-Upload-Content-Length": str(size)})
            session = h.get("Location")
            if not session:
                raise StoreError(502, "Google Cloud Storage opened no upload session")
            try:
                return self._send(session, size, read, stored)
            except _SessionLost:
                continue
            except _OffsetUnknown:
                # A second session must never overwrite a possible first commit.
                # Reuse the same generation precondition and report progress once.
                if "ifGenerationMatch" not in params:
                    raise
                continue
        raise StoreError(502, f"the upload of {res['name']} kept losing its session")

    def _send(self, session: str, size: int, read, stored) -> dict:
        sent, stalls, chunk = 0, 0, self.chunk
        while True:
            piece = read(sent, chunk)
            if not piece:
                raise StoreError(500, f"the file ended at byte {sent}, before its {size} bytes (did it change?)")
            end = sent + len(piece) - 1
            try:
                status, h, body = self._once("PUT", session, {"Content-Type": "application/octet-stream",
                                                              "Content-Range": f"bytes {sent}-{end}/{size}"},
                                             piece, max(self.timeout, 300.0))
            except _Transient:
                status, h, body = None, {}, b""
            if status in (200, 201):
                stored(size)
                return json.loads(body)
            if status == 308:
                got = self._persisted(h)
                if got <= sent:
                    stalls += 1
                    if stalls > self.retries:
                        raise _OffsetUnknown(502, "Google Cloud Storage stopped acknowledging new bytes")
                    self._sleep(stalls - 1)
            elif status in (404, 410):
                raise _SessionLost()
            elif status is None or status in (408, 429) or status >= 500 or (status == 413 and len(piece) > STEP):
                # A request-size limit is also recoverable while this piece can shrink.
                # Query the committed range before resuming, just as on a timeout.
                stalls += 1
                if stalls > self.retries:
                    raise StoreError(502, "Google Cloud Storage: the upload kept failing"
                                     + ("" if status is None else f" ({_message(status, body)})"))
                self._sleep(stalls - 1)
                chunk = max(STEP, chunk // 2 // STEP * STEP)  # a connection that is cut mid-piece: send less at a time
                got = self._offset(session, size)  # what it holds now; the next piece starts there
                if isinstance(got, dict):
                    stored(size)
                    return got
            else:
                self._fail(status, body)
            if got > sent:
                stalls = 0
            stored(got)
            sent = got

    @staticmethod
    def _persisted(h) -> int:
        rng = h.get("Range") if h else None  # "bytes=0-N": it holds N + 1 bytes; no header: none yet
        try:
            return int(rng.rsplit("-", 1)[1]) + 1 if rng else 0
        except (ValueError, IndexError):
            return 0

    def _offset(self, session: str, size: int):
        """Ask an upload session how far it got -> the bytes it holds, or the finished object."""
        for attempt in range(self.retries):
            try:
                status, h, body = self._once("PUT", session, {"Content-Range": f"bytes */{size}"}, b"")
            except _Transient:
                self._sleep(attempt)
                continue
            if status == 308:
                return self._persisted(h)
            if status in (200, 201):
                return json.loads(body)
            if status in (404, 410):
                raise _SessionLost()
            if status in (408, 429) or status >= 500:
                self._sleep(attempt)
                continue
            self._fail(status, body)
        raise _OffsetUnknown(502, "Google Cloud Storage did not say how far the upload got")


def sign_url(bucket: str, name: str, service_account: str, signer, t: int, expires: int,
             host: str = "storage.googleapis.com", scheme: str = "https") -> str:
    """Google's V4 signing for a GET with only the host header signed (UNSIGNED-PAYLOAD)."""
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime(t))
    scope = f"{stamp[:8]}/auto/storage/goog4_request"
    path = f"/{bucket}/" + urllib.parse.quote(name, safe="/~")
    query = {"X-Goog-Algorithm": "GOOG4-RSA-SHA256", "X-Goog-Credential": f"{service_account}/{scope}",
             "X-Goog-Date": stamp, "X-Goog-Expires": str(expires), "X-Goog-SignedHeaders": "host"}
    canonical_query = "&".join(f"{urllib.parse.quote(k, safe='-_.~')}={urllib.parse.quote(v, safe='-_.~')}"
                               for k, v in sorted(query.items()))
    canonical = "\n".join(["GET", path, canonical_query, f"host:{host}\n", "host", "UNSIGNED-PAYLOAD"])
    to_sign = "\n".join(["GOOG4-RSA-SHA256", stamp, scope, hashlib.sha256(canonical.encode()).hexdigest()])
    signature = signer(to_sign.encode("utf-8")).hex()
    return f"{scheme}://{host}{path}?{canonical_query}&X-Goog-Signature={signature}"


# ---------------------------------------------------------------------------------------------- keyless sign-in
def _post(url: str, *, form: dict | None = None, body: dict | None = None, token: str | None = None,
          timeout: float = 20.0) -> tuple[int, bytes]:
    if form is not None:
        data, ctype = urllib.parse.urlencode(form).encode(), "application/x-www-form-urlencoded"
    else:
        data, ctype = json.dumps(body or {}).encode(), "application/json"
    h = {"Content-Type": ctype}
    if token:
        h["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, data=data, method="POST", headers=h)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read() or b""
    except (urllib.error.URLError, OSError, http.client.HTTPException) as e:
        raise StoreError(502, f"could not reach Google: {e}") from None


def sign_blob(service_account: str, token: str, data: bytes) -> bytes:
    """The service account's RSA-SHA256 signature of `data`, made by Google with its own key (signBlob). `token` must
    belong to an account allowed to sign as it: the account itself (scripts/setup_site.sh lets it), or its owner."""
    status, body = _post(f"{IAM_CREDENTIALS}/projects/-/serviceAccounts/{service_account}:signBlob",
                         body={"payload": base64.b64encode(data).decode("ascii")}, token=token)
    if status != 200:
        raise StoreError(403, f"could not sign a media link as {service_account}: {_message(status, body)}")
    return base64.b64decode(json.loads(body)["signedBlob"])


class VercelToken:
    """The Vercel function's OIDC token. Vercel hands one to each request as the x-vercel-oidc-token header (it lives
    for hours); the site's handler offers every one it sees, and the newest is used."""

    def __init__(self):
        self._token: str | None = None
        self._lock = threading.Lock()

    def offer(self, token: str | None):
        if token:
            with self._lock:
                self._token = token

    def __call__(self) -> str:
        with self._lock:
            token = self._token
        token = token or os.environ.get("VERCEL_OIDC_TOKEN")
        if not token:
            raise Denied(401, "no Vercel OIDC token yet (it comes with each request to the production deployment)")
        return token


VERCEL_TOKEN = VercelToken()


class Federated:
    """One-hour tokens for the storage service account, from an OIDC token (Workload Identity Federation). Called,
    it returns a current access token (Bucket accepts it as `token`); sign() signs as the account."""

    def __init__(self, cfg: dict, subject_token, provider: str | None = None):
        for k in ("projectNumber", "pool", "serviceAccount"):
            if not cfg.get(k):
                raise StoreError(500, f"studio/store.json has no {k!r}: run scripts/setup_site.sh and commit its "
                                      "settings line (docs/SITE.md)")
        self.cfg = cfg
        self.service_account = cfg["serviceAccount"]
        self.subject_token = subject_token
        self.provider = provider or cfg.get("vercelProvider") or "vercel"
        self._token: tuple[str, float] | None = None
        self._lock = threading.Lock()

    def audience(self) -> str:
        return (f"//iam.googleapis.com/projects/{self.cfg['projectNumber']}/locations/global/workloadIdentityPools/"
                f"{self.cfg['pool']}/providers/{self.provider}")

    def __call__(self) -> str:
        with self._lock:
            if self._token and self._token[1] - time.time() > 300:
                return self._token[0]
            status, body = _post(STS, form={
                "grant_type": "urn:ietf:params:oauth:grant-type:token-exchange", "audience": self.audience(),
                "scope": SCOPE, "requested_token_type": "urn:ietf:params:oauth:token-type:access_token",
                "subject_token_type": "urn:ietf:params:oauth:token-type:jwt", "subject_token": self.subject_token()})
            if status != 200:
                raise Denied(401, f"Google's token exchange refused this identity: {_message(status, body)}")
            fed = json.loads(body)["access_token"]
            status, body = _post(f"{IAM_CREDENTIALS}/projects/-/serviceAccounts/{self.service_account}"
                                 ":generateAccessToken", body={"scope": [SCOPE], "lifetime": "3600s"}, token=fed)
            if status != 200:
                raise Denied(403, f"could not act as {self.service_account}: {_message(status, body)}")
            self._token = (json.loads(body)["accessToken"], time.time() + 3300)
            return self._token[0]

    def sign(self, data: bytes) -> bytes:
        return sign_blob(self.service_account, self(), data)


def on_cloud_run(env=None) -> bool:
    """Whether this runs on Cloud Run: a job's task (CLOUD_RUN_JOB) or a service (K_SERVICE); both set by Cloud Run."""
    env = os.environ if env is None else env
    return bool(env.get("CLOUD_RUN_JOB") or env.get("K_SERVICE"))


def _metadata_get(url: str, timeout: float = 5.0) -> tuple[int, bytes]:
    """One GET to the metadata server, straight (never through a proxy), with the header it insists on."""
    req = urllib.request.Request(url, method="GET", headers={"Metadata-Flavor": "Google"})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())
    try:
        with opener.open(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read() or b""
    except (urllib.error.URLError, OSError, http.client.HTTPException) as e:
        raise StoreError(502, f"could not reach the metadata server (is this Cloud Run?): {e}") from None


class MetadataToken:
    """Access tokens for the service account this Cloud Run job (or service) runs as, from the metadata server; each
    is kept until five minutes before it expires. Called, it returns a current token (Bucket accepts it as `token`);
    email() is the account; sign() signs as it (IAM Credentials signBlob: the account needs
    roles/iam.serviceAccountTokenCreator on itself, which scripts/setup_cloud_run.sh gives it). get(url) -> (status,
    bytes) stands in for the network in tests."""

    def __init__(self, get=None, base: str = METADATA, clock=time.time):
        self._get = get or _metadata_get
        self.base = base.rstrip("/")
        self.clock = clock
        self._token: tuple[str, float] | None = None
        self._email: str | None = None
        self._lock = threading.Lock()

    def _read(self, path: str) -> bytes:
        status, body = self._get(f"{self.base}/{path}")
        if status != 200:
            raise Denied(401, f"the metadata server gave no {path.rsplit('/', 1)[-1]} ({_message(status, body)}): "
                              "does the Cloud Run job run as a service account? (scripts/setup_cloud_run.sh)")
        return body

    def __call__(self) -> str:
        with self._lock:
            if self._token and self._token[1] - self.clock() > 300:
                return self._token[0]
            body = self._read("instance/service-accounts/default/token")
            try:
                b = json.loads(body.decode("utf-8"))
                token, life = b["access_token"], int(b.get("expires_in") or 0)
            except (ValueError, KeyError, TypeError, UnicodeDecodeError):
                raise StoreError(502, "the metadata server's token answer was not understood") from None
            if not isinstance(token, str) or not token:
                raise StoreError(502, "the metadata server gave an empty token")
            self._token = (token, self.clock() + life)
            return token

    def email(self) -> str:
        with self._lock:
            if self._email is None:
                email = self._read("instance/service-accounts/default/email").decode("utf-8", "replace").strip()
                if "@" not in email:
                    raise StoreError(502, f"the metadata server named no service account ({email[:80]!r})")
                self._email = email
            return self._email

    def sign(self, data: bytes) -> bytes:
        return sign_blob(self.email(), self(), data)


FAKE_ENV = "CINEMA_GCS_FAKE"
FAKE_BUCKET, FAKE_TOKEN = "test-bucket", "test-token"   # tests/gcs_fake.py's own bucket name and token


def fake_bucket(base: str, **kw) -> Bucket:
    """The stand-in bucket of tests/gcs_fake.py at `base`, to rehearse a save, verify or pull with no real bucket
    (python tests/gcs_fake_serve.py prints the line to set). Its own name and token: nothing of the real bucket's
    settings or credentials is read or sent. Only a server on this machine is accepted: http://127.0.0.1:<port>,
    http://localhost:<port> or http://[::1]:<port>."""
    u = urllib.parse.urlsplit(base.strip())
    try:
        port = u.port
    except ValueError:
        port = None
    if u.scheme != "http" or u.hostname not in ("127.0.0.1", "localhost", "::1") or not port \
            or u.path not in ("", "/") or u.query or u.username or u.password:
        raise StoreError(500, f"{FAKE_ENV} must be the stand-in bucket on this machine, http://127.0.0.1:<port> "
                              f"(python tests/gcs_fake_serve.py prints it); got {base!r}")
    return Bucket(FAKE_BUCKET, token=FAKE_TOKEN, base=base.strip(), **kw)


def open_bucket(cfg: dict | None = None, env=None, vercel: bool | None = None, cloud_run: bool | None = None,
                metadata: MetadataToken | None = None, **kw) -> Bucket:
    """Explicit Codex OIDC mode, or CINEMA_GCS_TOKEN if set; the Vercel function's keyless sign-in
    there; the service account of the Cloud Run job on Cloud Run (metadata: its token source, for tests); else no
    token (a Claude Code session's proxy adds it). With CINEMA_GCS_FAKE set, none of these: the stand-in bucket of
    tests/gcs_fake.py at that address (fake_bucket), for a rehearsal."""
    env = os.environ if env is None else env
    auth = (env.get("CINEMA_GCS_AUTH") or "").strip()
    if auth and auth != "codex-oidc":
        raise StoreError(400, "Unknown CINEMA_GCS_AUTH mode.")
    if auth and (env.get(FAKE_ENV) or env.get("CINEMA_GCS_TOKEN") or env.get("CINEMA_STORE")):
        raise StoreError(400, "Codex OIDC requires the repository store and no static token or fake bucket.")
    if (env.get(FAKE_ENV) or "").strip():
        return fake_bucket(env[FAKE_ENV], **kw)
    cfg = cfg or load_config(env=env)
    if not cfg:
        raise StoreError(500, "studio/store.json is missing (and CINEMA_STORE is not set): the owner runs "
                              "scripts/setup_storage.sh once in Cloud Shell, and its settings line is committed")
    if auth:
        if not cfg.get("project") or kw.get("base", STORAGE) != STORAGE:
            raise StoreError(400, "Codex OIDC requires the storage project and standard HTTPS endpoint.")
        attempts = (env.get("CINEMA_GCS_ATTEMPTS") or "").strip()
        if attempts and "retries" not in kw:
            if not re.fullmatch(r"[1-9][0-9]?", attempts) or int(attempts) > 60:
                raise StoreError(400, "CINEMA_GCS_ATTEMPTS needs an integer from 1 to 60.")
            kw["retries"] = int(attempts)
        # The edit gateway accepts larger responses than request bodies. Keep
        # verification reads large and start resumable writes at one GCS step.
        kw.setdefault("download_chunk", kw.get("chunk", 4 << 20))
        kw.setdefault("small", STEP)
        kw.setdefault("chunk", STEP)
        return Bucket(cfg["bucket"], token=CodexToken(cfg["project"]), **kw)
    sa = cfg.get("serviceAccount")
    token = (env.get("CINEMA_GCS_TOKEN") or "").strip() or None
    if token:
        return Bucket(cfg["bucket"], token=token, service_account=sa,
                      signer=(lambda data: sign_blob(sa, token, data)) if sa else None, **kw)
    if vercel or (vercel is None and env.get("VERCEL")):
        fed = Federated(cfg, VERCEL_TOKEN)
        kw.setdefault("timeout", 15.0)  # the function has 60 s in all: one stalled call cannot use them up
        kw.setdefault("retries", 2)
        return Bucket(cfg["bucket"], token=fed, signer=fed.sign, service_account=fed.service_account, **kw)
    if cloud_run or (cloud_run is None and on_cloud_run(env)):
        md = metadata or MetadataToken()
        try:
            account = md.email()  # links are signed as the job's own account, not the site's
        except StoreError:
            account = None        # storage still works with the token; only links would be refused
        return Bucket(cfg["bucket"], token=md, signer=md.sign if account else None, service_account=account, **kw)
    return Bucket(cfg["bucket"], token=None, service_account=sa, **kw)


__all__ = [
    "VERCEL_TOKEN",
    "Bucket",
    "CodexToken",
    "Denied",
    "Federated",
    "MetadataToken",
    "NotFound",
    "PreconditionFailed",
    "StoreError",
    "content_type",
    "fake_bucket",
    "load_config",
    "on_cloud_run",
    "open_bucket",
    "sign_blob",
    "sign_url",
]
