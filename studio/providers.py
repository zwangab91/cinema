"""Requests to Gemini and fal, and what comes back (docs/MODELS.md).

The request shapes are those of zwangab91/cinema-astra (commit bb2b78f), which took them from zwangab91/storyvid:
Gemini pictures and voices through generateContent, Lyria clips as a stream, Omni video through the Interactions
API; fal through its queue. Lyria's full-length models are asked for the way Google's guide shows it (Interactions).
They were compared with Google's guides and fal's published endpoint descriptions on 2026-12-13 (docs/MODELS.md,
"Status", lists the two places where Google's examples are written differently), and are exercised here against
recorded answers only (tests/test_models.py): no request has been sent to a live account from this repository.

Runway has no adapter: its routes are made by a connected tool from an exported request (studio.produce run).

Rules kept throughout: a request that makes something is sent once and never again by itself; a key goes only to
its own provider's host, in a header, and no redirect is followed with it; a provider is never swapped for another.
Keys are read from the environment (GEMINI_API_KEY, FAL_KEY) and are never written anywhere.
"""
from __future__ import annotations

import base64
import hashlib
import io
import json
import os
import re
import subprocess
import time
import urllib.error
import urllib.request
import wave
from pathlib import Path
from urllib.parse import urlparse

from .journal import EXTENSIONS, FOLDER, atomic_json, file_hash, inside
from .routes import FilmError

GEMINI = "https://generativelanguage.googleapis.com"
FAL_QUEUE = "queue.fal.run"
API_REVISION = "2026-05-20"   # the Interactions API revision Google's guides send
# Answers that say the request itself was refused: nothing was started and nothing is owed.
REFUSALS = {400, 401, 403, 404, 405, 413, 415, 422, 429}
PENDING = ("in_progress", "pending", "queued")   # an interaction that is still being made
ENDED = ("completed", "failed", "cancelled", "incomplete")    # ... and one that is over


class Rejected(FilmError):
    """The provider refused the request outright. It can be put right and sent again."""


class Unreachable(FilmError):
    """No answer at all: whether the request arrived is not known."""


class Failed(FilmError):
    """The provider says the job itself failed."""


# ------------------------------------------------------------------------------------------------ http
class Response:
    def __init__(self, status_code: int, headers: dict, content: bytes):
        self.status_code, self.headers, self.content = status_code, headers, content

    def json(self):
        return json.loads(self.content.decode("utf-8"))

    def lines(self):
        return self.content.decode("utf-8", "replace").splitlines()


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **kw):
        return None


class Http:
    """A few lines of urllib. A request that carries a key never follows a redirect."""

    def __init__(self):
        self._strict = urllib.request.build_opener(_NoRedirect())
        self._loose = urllib.request.build_opener()

    def request(self, method, url, *, headers=None, payload=None, timeout=120, follow=False) -> Response:
        if urlparse(url).scheme != "https":
            raise FilmError("only HTTPS addresses are asked")
        body = None if payload is None else json.dumps(payload).encode()
        req = urllib.request.Request(url, data=body, method=method, headers=dict(headers or {}))
        try:
            with (self._loose if follow else self._strict).open(req, timeout=timeout) as r:
                return Response(r.status, dict(r.headers), r.read())
        except urllib.error.HTTPError as e:
            return Response(e.code, dict(e.headers or {}), e.read())
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
            raise Unreachable(f"no answer from {urlparse(url).hostname}: {type(e).__name__}") from None

    def post(self, url, payload, *, headers=None, timeout=120) -> Response:
        return self.request("POST", url, headers=headers, payload=payload, timeout=timeout)

    def get(self, url, *, headers=None, timeout=120, follow=False) -> Response:
        return self.request("GET", url, headers=headers, timeout=timeout, follow=follow)


def _reason(response: Response) -> str:
    """The provider's own words for a refusal, shortened."""
    try:
        body = response.json()
    except ValueError:
        return ""
    error = body.get("error") if isinstance(body, dict) else None
    text = error.get("message") if isinstance(error, dict) else error or (body.get("detail") if isinstance(body, dict) else None)
    return f": {str(text)[:300]}" if text else ""


def _answer(response: Response, who: str, *, sent: bool):
    """The JSON of a 2xx answer (fal answers 202 while a job waits). A refusal of something just sent is Rejected;
    anything else is not a clear answer."""
    if sent and response.status_code in REFUSALS:
        raise Rejected(f"{who} refused the request (HTTP {response.status_code}){_reason(response)}")
    if not 200 <= response.status_code < 300:
        raise FilmError(f"{who} answered HTTP {response.status_code}; nothing is sent again by itself" if sent else
                        f"{who} answered HTTP {response.status_code} when asked after the job; ask again later (resume)")
    try:
        return response.json()
    except ValueError:
        raise FilmError(f"{who} answered with something that is not JSON") from None


class Gemini:
    def __init__(self, key=None, http=None):
        self.key = key if key is not None else os.environ.get("GEMINI_API_KEY", "")
        self.http = http or Http()

    def headers(self, **extra) -> dict:
        if not self.key:
            raise FilmError("GEMINI_API_KEY is not set")
        return {"x-goog-api-key": self.key, "Content-Type": "application/json", **extra}

    def post(self, path, body, *, timeout=600, **extra) -> Response:
        response = self.http.post(GEMINI + path, body, headers=self.headers(**extra), timeout=timeout)
        if response.status_code in REFUSALS:
            raise Rejected(f"Gemini refused the request (HTTP {response.status_code}){_reason(response)}")
        if response.status_code != 200:
            raise FilmError(f"Gemini answered HTTP {response.status_code}{_reason(response)}; nothing is sent again by itself")
        return response

    def interaction(self, ticket_id: str) -> dict:
        if not re.fullmatch(r"[A-Za-z0-9_-]+", ticket_id or ""):
            raise FilmError("not a Gemini interaction id")
        response = self.http.get(f"{GEMINI}/v1beta/interactions/{ticket_id}", headers=self.headers(), timeout=120)
        return _answer(response, "Gemini", sent=False)

    def fetch(self, uri: str) -> bytes:
        parsed = urlparse(uri)
        if parsed.scheme != "https" or not parsed.hostname:
            raise FilmError("the generated file has no HTTPS address")
        # The key goes to Gemini's own host only; a signed storage address carries its own pass.
        own = parsed.hostname == urlparse(GEMINI).hostname
        response = self.http.get(uri, headers=self.headers() if own else {}, timeout=300, follow=not own)
        if response.status_code != 200:
            raise FilmError("the generated file could not be fetched; resume the job, nothing is sent again")
        return response.content


class Fal:
    def __init__(self, key=None, http=None):
        self.key = key if key is not None else os.environ.get("FAL_KEY", "")
        self.http = http or Http()

    def headers(self) -> dict:
        if not self.key:
            raise FilmError("FAL_KEY is not set")
        return {"Authorization": f"Key {self.key}", "Accept": "application/json", "Content-Type": "application/json"}

    def upload(self, raw: bytes, mime: str) -> str:
        # fal's inputs take data URIs, so no storage service of fal's is involved
        return f"data:{mime};base64,{base64.b64encode(raw).decode()}"

    @staticmethod
    def check(ticket: dict):
        for key in ("status_url", "response_url"):
            parsed = urlparse(ticket.get(key) or "")
            if parsed.scheme != "https" or parsed.hostname != FAL_QUEUE:
                raise FilmError("fal's job addresses must be on its own HTTPS queue host")

    def submit(self, endpoint: str, args: dict) -> Response:
        """Put a request in fal's queue. A refusal or a non-answer raises; the answer itself is read by ``ticket``."""
        response = self.http.post(f"https://{FAL_QUEUE}/{endpoint}", args, headers=self.headers(), timeout=120)
        if response.status_code in REFUSALS:
            raise Rejected(f"fal refused the request (HTTP {response.status_code}){_reason(response)}")
        if not 200 <= response.status_code < 300:
            raise FilmError(f"fal answered HTTP {response.status_code}; nothing is sent again by itself")
        return response

    def ticket(self, response: Response) -> dict:
        """The job fal's answer to a submission names."""
        ticket = _answer(response, "fal", sent=True)
        if not isinstance(ticket, dict) or not ticket.get("request_id"):
            raise FilmError("fal took the request but gave no job id")
        self.check(ticket)
        return ticket

    def wait(self, ticket: dict):
        """The job's result if it is done, None while it is queued or running."""
        self.check(ticket)
        status = _answer(self.http.get(ticket["status_url"], headers=self.headers(), timeout=60), "fal", sent=False)
        state = status.get("status") if isinstance(status, dict) else None
        if state in ("IN_QUEUE", "IN_PROGRESS"):
            return None
        if state is not None and status.get("error"):
            raise Failed(f"fal's job did not complete: {str(status['error'])[:200]}")
        if state != "COMPLETED":    # a word the studio does not know is not taken for a failure
            raise FilmError(f"fal calls the job {str(state)[:40]!r}, which the studio cannot read; look at fal's own "
                            "record of it, then resume or reconcile. Nothing is sent again")
        response = self.http.get(ticket["response_url"], headers=self.headers(), timeout=120)
        if response.status_code in (400, 422):      # done, and what it came to is an error: the request was at fault
            raise Failed(f"fal's job ended in an error (HTTP {response.status_code}){_reason(response)}")
        return _answer(response, "fal", sent=False)

    def download(self, url: str):
        if urlparse(url).scheme != "https":
            raise FilmError("a result is fetched over HTTPS only")
        response = self.http.get(url, timeout=300, follow=True)     # no key: the address is its own pass
        if response.status_code != 200:
            raise FilmError("the result could not be fetched; resume the job, nothing is sent again")
        kind = {k.lower(): v for k, v in response.headers.items()}.get("content-type", "")
        return response.content, kind.split(";")[0].strip().lower()


# ------------------------------------------------------------------------------------------------ answers
def inline_parts(response: dict) -> list:
    """The generated media in an answer. What a model marks as its own thinking is not a result: a picture model
    may send sketches it made on the way, and Google's guide reads past every part with "thought" set."""
    return [p.get("inlineData") or p.get("inline_data") for c in response.get("candidates") or []
            for p in (c.get("content") or {}).get("parts") or []
            if not p.get("thought") and (p.get("inlineData") or p.get("inline_data"))]


def _why(chunks: list) -> str:
    """Gemini's own reason for returning nothing, where it gave one."""
    for chunk in chunks:
        if not isinstance(chunk, dict):
            continue
        blocked = (chunk.get("promptFeedback") or {}).get("blockReason")
        finish = [c.get("finishReason") for c in chunk.get("candidates") or [] if c.get("finishReason") not in (None, "STOP")]
        if blocked or finish:
            return f" ({blocked or finish[0]})"
    return ""


def _why_not(answer: dict) -> str:
    """An interaction's own word on why it has no result, where it gives one."""
    error = answer.get("error")
    text = error.get("message") if isinstance(error, dict) else error
    return f" ({str(text)[:200]})" if text else ""


def output_media(value, kind: str):
    """The first block of generated video or audio in an Interactions answer, wherever it sits."""
    if isinstance(value, dict):
        if value.get("type") == "user_input":      # what was sent, not what was made
            return None
        for key in (f"output_{kind}", f"output{kind.capitalize()}"):
            if isinstance(value.get(key), dict):
                return value[key]
        if value.get("type") == kind and (value.get("data") or value.get("uri")):
            return value
        value = list(value.values())
    if isinstance(value, list):
        for child in value:
            found = output_media(child, kind)
            if found:
                return found
    return None


def price_of(route, usage) -> float | None:
    """Dollars worked out from the tokens a provider reports. An estimate: never a statement of what was billed."""
    p = route.transport.get("prices")
    if not p or not isinstance(usage, dict):
        return None
    if "total_input_tokens" in usage:
        special = sum(x.get("tokens", 0) for x in usage.get("output_tokens_by_modality", []) if x.get("modality") == "video")
        tin = usage.get("total_input_tokens", 0)
        tout = usage.get("total_output_tokens", 0) - special + usage.get("total_thought_tokens", 0)
        special_price = p.get("video_output", 0)
    else:
        special = sum(x.get("tokenCount", 0) for x in usage.get("candidatesTokensDetails", []) or [] if x.get("modality") == "IMAGE")
        tin = usage.get("promptTokenCount", 0)
        tout = usage.get("candidatesTokenCount", 0) - special + usage.get("thoughtsTokenCount", 0)
        special_price = p.get("image_output", 0)
    return round((tin * p["input"] + max(0, tout) * p["output"] + special * special_price) / 1e6, 8)


def wav_of(raw: bytes, mime: str):
    """Raw 16-bit PCM as Gemini's voices return it, given a WAV header."""
    rate = re.search(r"rate=(\d+)", mime)
    if not rate or len(raw) % 2:
        raise FilmError("the voice came as raw PCM without a sample rate, or cut short")
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(int(rate.group(1)))
        wav.writeframes(raw)
    return buf.getvalue(), "audio/wav"


# ------------------------------------------------------------------------------------------------ voice guide, fal video
def timed_speech(work: Path, request, job) -> dict | None:
    """The selected recording laid at its place in the clip, as one MP3 the clip's own length.

    Only a guide for the video model: silence before and after the line, the line cut where the clip ends, never
    sped up. The film's mix uses the recordings themselves."""
    events = request.settings.get("speech", [])
    if not events:
        return None
    seconds = request.ask["seconds"]
    folder = work / FOLDER / "conditioning"
    target, manifest = folder / f"{job['id']}.mp3", folder / f"{job['id']}.json"
    sources = {}
    for event in events:
        asset = job["inputs"][f"part:{event['id']}"]
        if file_hash(inside(work, asset["path"])) != asset["sha256"]:
            raise FilmError(f"{request.id}: the selected recording of {event['id']} changed after the request was prepared")
        sources[f"part:{event['id']}"] = asset["sha256"]
    recipe = {"sources": sources, "events": events, "seconds": seconds, "format": "mp3-48k-mono-24k-v1"}
    if manifest.exists():
        saved = json.loads(manifest.read_text())
        if saved.get("recipe") != recipe or not target.exists() or file_hash(target) != saved.get("sha256"):
            raise FilmError(f"{request.id}: the saved voice guide is not the one this request was prepared with")
        return saved
    folder.mkdir(parents=True, exist_ok=True)
    command, filters = ["ffmpeg", "-v", "error", "-y"], []
    for i, event in enumerate(events):
        command += ["-i", str(inside(work, job["inputs"][f"part:{event['id']}"]["path"]))]
        offset = event["offset"]
        filters.append(f"[{i}:a]aresample=24000,aformat=channel_layouts=mono,"
                       f"atrim=start={max(0, -offset):g},asetpts=PTS-STARTPTS,"
                       f"adelay={max(0, offset) * 1000:g}:all=1,apad,atrim=duration={seconds:g}[a{i}]")
    labels = "".join(f"[a{i}]" for i in range(len(events)))
    filters.append(f"{labels}amix=inputs={len(events)}:normalize=0[out]")
    temporary = folder / f".{job['id']}.tmp.mp3"
    command += ["-filter_complex", ";".join(filters), "-map", "[out]", "-t", f"{seconds:g}",
                "-c:a", "libmp3lame", "-b:a", "48k", "-ar", "24000", "-ac", "1", str(temporary)]
    try:
        subprocess.run(command, capture_output=True, check=True, timeout=120)
        temporary.replace(target)
    except (subprocess.SubprocessError, OSError) as e:
        raise FilmError(f"{request.id}: the voice guide could not be made ({type(e).__name__})") from None
    finally:
        if temporary.exists():
            temporary.unlink()
    saved = {"path": target.relative_to(work).as_posix(), "mime_type": "audio/mpeg", "sha256": file_hash(target),
             "recipe": recipe}
    atomic_json(manifest, saved)
    return saved


def _files(job, keys) -> list:
    return [{"path": job["inputs"][k]["path"], "sha256": job["inputs"][k]["sha256"],
             "mime_type": job["inputs"][k]["media"]["mime_type"]} for k in keys]


def prepare_image(request, route, job) -> dict:
    """fal's picture request: its endpoint, its arguments, and which local files go where."""
    spec = route.transport
    args = {"prompt": request.prompt, **spec["args"]}
    if request.settings.get("aspect_ratio") == "1:1":      # the character portrait
        if "aspect_ratio" in args:
            args["aspect_ratio"] = "1:1"
        if "image_size" in args:
            args["image_size"] = {"width": 1024, "height": 1024}
    pictures = [k for k in request.references if k.startswith("image:")]
    return {"endpoint_id": spec["edit"] if pictures else spec["t2i"], "input": args,
            "media_inputs": {"image_urls": _files(job, pictures)} if pictures else {}}


def prepare_video(work: Path, request, route, job) -> dict:
    """fal's video request, the same whether the studio sends it or a connected tool does."""
    spec = route.transport
    pictures = [k for k in request.references if k.startswith("image:")]
    spoken = [k for k in request.references if k.startswith("part:")]
    mode = request.settings["image_mode"]
    if not pictures or (mode == "start_frame" and len(pictures) != 1) or (mode == "first_last" and len(pictures) != 2):
        raise FilmError(f"{request.id}: the pictures do not match what {route.name} takes")
    if spoken and mode != "reference":
        raise FilmError(f"{request.id}: {route.name} takes no voice recording")
    if request.settings["resolution"] != spec["args"]["resolution"]:
        raise FilmError(f"{request.id}: the request's resolution is not the route's")
    params = {"prompt": request.prompt, "duration": str(int(request.ask["seconds"])), **spec["args"]}
    if mode == "reference":
        bindings = {spec["frame"]: _files(job, pictures)}
        params["aspect_ratio"] = request.settings["aspect_ratio"]
        params["prompt"] = ("Use @Image1 as the scene, character and composition reference. "
                            "Additional images, if supplied, are identity references.\n" + request.prompt)
        guide = timed_speech(work, request, job)
        params["generate_audio"] = bool(guide)
        if guide:
            bindings["audio_urls"] = [guide]
            params["prompt"] += ("\n@Audio1 is the complete timed Mandarin performance guide, including silence. "
                                 "Synchronize the visible speaker's mouth to its words and timing. Preserve the "
                                 "voice and pauses; do not translate or invent dialogue. During the guide's "
                                 "silence, keep the mouth at rest. No music, narration or additional speakers.")
    else:
        bindings = {spec["frame"]: _files(job, pictures[:1])}
        if mode == "first_last":
            bindings[spec["end_frame"]] = _files(job, pictures[1:])
    return {"endpoint_id": spec["endpoint"], "input": params, "media_inputs": bindings}


def bind(prepared: dict, urls: dict) -> dict:
    """The arguments as sent: every local file replaced by the address it was given."""
    if set(urls) != set(prepared["media_inputs"]):
        raise FilmError("the files given addresses are not the files the request names")
    result = dict(prepared["input"])
    for name, files in prepared["media_inputs"].items():
        values = urls[name]
        if len(values) != len(files) or not all(isinstance(v, str) and v for v in values):
            raise FilmError("a file of the request has no address")
        result[name] = values if name.endswith("_urls") else values[0]
    return result


# ------------------------------------------------------------------------------------------------ adapters
class Adapters:
    """submit: send a request once, and return its saved result or the provider's job. collect: ask after a job."""

    def __init__(self, work: Path, *, gemini=None, fal=None):
        self.work = Path(work)
        self.gemini = gemini or Gemini()
        self.fal = fal or Fal()

    def check_access(self, route):
        if route.execution != "api":
            return
        if route.provider == "gemini" and not self.gemini.key:
            raise FilmError(f"{route.name} needs GEMINI_API_KEY in the environment")
        if route.provider == "fal" and not self.fal.key:
            raise FilmError(f"{route.name} needs FAL_KEY in the environment")
        if route.provider not in ("gemini", "fal"):
            raise FilmError(f"{route.name} has no direct transport; it is made from an exported request (run --handoff)")

    def references(self, job) -> list:
        """(id, bytes, mime type) of what the request is made from, each checked against the hash it was planned with."""
        out = []
        for key in job["request"]["references"]:
            asset = job["inputs"][key]
            path = inside(self.work, asset["path"])
            if file_hash(path) != asset["sha256"]:
                raise FilmError(f"{key} changed after the request was prepared")
            out.append((key, path.read_bytes(), asset["media"]["mime_type"]))
        return out

    def prepare(self, request, route, job) -> dict | None:
        """The provider's own request for a connected tool to send, where the route has one."""
        if route.provider != "fal":
            return None
        return prepare_video(self.work, request, route, job) if request.capability == "video" else \
            prepare_image(request, route, job)

    def save_output(self, request, job, raw: bytes, mime: str, *, usage=None, reported_model=None, amount=None,
                    confirmed=False, source_job_id=None) -> dict:
        mime = (mime or "").split(";")[0].strip().lower()
        ext = EXTENSIONS.get(mime)
        if not ext or not raw:
            raise FilmError(f"{request.id}: the provider returned nothing usable ({mime or 'no type'})")
        sha = hashlib.sha256(raw).hexdigest()
        target = self.work / FOLDER / "media" / f"{request.id.replace(':', '-')}.{sha[:16]}{ext}"
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            tmp = target.with_name(f".{target.name}.tmp")
            tmp.write_bytes(raw)
            tmp.replace(target)
        receipt = {"path": target.relative_to(self.work).as_posix(), "sha256": sha, "amount": amount,
                   "confirmed": confirmed, "reported_model": reported_model, "source_job_id": source_job_id,
                   "usage": usage, "fingerprint": job["id"], "saved_at": time.time()}
        atomic_json(self.work / FOLDER / "receipts" / f"{job['id']}.json", receipt)
        return receipt

    # ---- sending
    @staticmethod
    def shape(request, route) -> tuple:
        """(provider, the kind of answer the request gets, whether that answer comes as a stream)."""
        if route.provider == "fal":
            return "fal", "job", False
        if request.capability == "video":
            return "gemini", "video", False
        if request.capability == "music" and route.transport.get("surface") == "interactions":
            return "gemini", "song", False
        return "gemini", "content", request.capability == "music"

    def build(self, request, route, job) -> dict:
        """The request as it will be sent. Everything that can fail on this machine fails here, before anything is sent."""
        self.check_access(route)
        if route.provider == "fal":
            if request.capability not in ("image", "video"):
                raise FilmError(f"{route.name}: fal is wired for pictures and clips")
            prepared = self.prepare(request, route, job)
            urls = {}
            for name, files in prepared["media_inputs"].items():
                urls[name] = []
                for f in files:
                    raw = inside(self.work, f["path"]).read_bytes()
                    if hashlib.sha256(raw).hexdigest() != f["sha256"]:
                        raise FilmError(f"{f['path']} changed after the request was prepared")
                    urls[name].append(self.fal.upload(raw, f["mime_type"]))
            self.fal.headers()
            return {"provider": "fal", "endpoint": prepared["endpoint_id"], "body": bind(prepared, urls)}
        self.gemini.headers()
        kind, streaming = self.shape(request, route)[1:]
        if kind == "video":
            if any(key.startswith("part:") for key in request.references):
                raise FilmError(f"{request.id}: {route.name} takes no voice recording")
            inputs = [{"type": "image", "mime_type": mime, "data": base64.b64encode(raw).decode()}
                      for key, raw, mime in self.references(job) if key.startswith("image:")]
            inputs.append({"type": "text", "text": request.prompt})
            body = {"model": route.native_model, "input": inputs, "background": False, "store": True, "stream": False,
                    "response_format": {"type": "video", "aspect_ratio": request.settings["aspect_ratio"],
                                        "duration": f"{request.ask['seconds']:g}s",
                                        "resolution": request.settings["resolution"]}}
            return {"provider": "gemini", "path": "/v1beta/interactions", "body": body, "timeout": 900}
        if kind == "song":
            return {"provider": "gemini", "path": "/v1beta/interactions",
                    "body": {"model": route.native_model, "input": request.prompt},
                    "headers": {"Api-Revision": API_REVISION}, "timeout": 900}
        parts = []
        if request.capability == "image":
            for i, (key, raw, mime) in enumerate(self.references(job), 1):
                parts += [{"text": f"Reference image {i} ({key.split(':', 1)[1]}):"},
                          {"inlineData": {"mimeType": mime, "data": base64.b64encode(raw).decode()}}]
            parts.append({"text": request.prompt})
            config = {"responseModalities": ["TEXT", "IMAGE"],
                      "imageConfig": {"aspectRatio": request.settings.get("aspect_ratio", "16:9"), "imageSize": "1K"}}
        elif request.capability == "speech":
            parts.append({"text": request.prompt, "speechMetadata": {"style": request.settings["delivery"]}})
            config = {"responseModalities": ["AUDIO"], "speechConfig": {"voiceConfig": {
                "prebuiltVoiceConfig": {"voiceName": request.settings["voice"]}}}}
        elif request.capability == "music":
            parts.append({"text": request.prompt})
            config = None
        else:
            raise FilmError(f"{route.name}: no Gemini request for {request.capability}")
        body = {"contents": [{"role": "user", "parts": parts}]}
        if config is not None:
            body["generationConfig"] = config
        method = "streamGenerateContent?alt=sse" if streaming else "generateContent"
        return {"provider": "gemini", "path": f"/v1beta/models/{route.native_model}:{method}", "body": body, "timeout": 600}

    def send(self, request, route, job, built: dict) -> dict:
        """Send a built request, once, and read the answer: {"ticket": the provider's job} or {"receipt": its saved
        result}. An answer that arrives and cannot be read is kept as it came."""
        if built["provider"] == "fal":
            response = self.fal.submit(built["endpoint"], built["body"])
        else:
            response = self.gemini.post(built["path"], built["body"], timeout=built["timeout"], **built.get("headers", {}))
        try:
            return self.read(request, route, job, response)
        except Exception as e:
            # It answered, it may have charged, and this answer comes only once. So it is kept, to be read again
            # (resume) or to have what is usable in it taken by hand (import). Nothing is sent a second time.
            why = str(e) if isinstance(e, FilmError) else f"the answer could not be read ({type(e).__name__}: {e})"
            raise FilmError(f"{why[:300]}{self.keep(request, route, job, response)}") from None

    def read(self, request, route, job, response: Response) -> dict:
        """What a provider's answer to a request comes to. Also reads an answer kept from an earlier run."""
        provider, kind, streaming = self.shape(request, route)
        if provider == "fal":
            ticket = self.fal.ticket(response)
            return {"ticket": {"provider": "fal", "id": ticket["request_id"], **ticket}}
        if kind == "content":
            return {"receipt": self._content_output(request, route, job, response, streaming)}
        try:
            answer = response.json()
        except ValueError:
            raise FilmError("Gemini answered with something that is not JSON") from None
        ident = answer.get("id") if isinstance(answer, dict) else None
        block = output_media(answer, "video" if kind == "video" else "audio")
        if block:       # made while the request waited: the result is in the answer itself
            try:
                return {"receipt": self._interaction_output(request, route, job, answer, block)}
            except Exception:
                if not ident:
                    raise       # with a job on record, the result is asked after there instead
        if ident:               # not there yet, or over without a result: asked after like any job
            return {"ticket": {"provider": "gemini", "id": ident}}
        raise FilmError("Gemini's answer held no result and no job to ask after")

    def answer_file(self, request, route, job) -> Path:
        """Where an answer the studio could not read is kept."""
        return self.work / FOLDER / "answers" / f"{job['id']}.{'sse' if self.shape(request, route)[2] else 'json'}"

    def keep(self, request, route, job, response: Response) -> str:
        target = self.answer_file(request, route, job)
        try:
            if not target.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                tmp = target.with_name(f".{target.name}.tmp")
                tmp.write_bytes(response.content)
                tmp.replace(target)
        except OSError:
            return ""           # why it could not be read is the error to report
        return f"; the answer is kept as {target.relative_to(self.work).as_posix()}"

    def _content_output(self, request, route, job, response: Response, streaming: bool) -> dict:
        try:
            if streaming:
                chunks = [json.loads(line[5:].strip()) for line in response.lines()
                          if line.startswith("data:") and line[5:].strip() not in ("", "[DONE]")]
            else:
                chunks = [response.json()]
        except ValueError:
            raise FilmError("Gemini answered with something that is not JSON") from None
        media = [part for chunk in chunks for part in inline_parts(chunk)]
        if not media:
            raise FilmError(f"Gemini's answer held no generated media{_why(chunks)}")
        if not streaming and len(media) != 1:
            raise FilmError("Gemini returned several results where one was asked for; none is chosen for you")
        mime = media[0].get("mimeType") or media[0].get("mime_type") or ""
        if any((p.get("mimeType") or p.get("mime_type") or mime) != mime for p in media):
            raise FilmError("the stream changed its media type half way")
        try:
            raw = b"".join(base64.b64decode(p["data"], validate=True) for p in media)
        except (KeyError, ValueError):
            raise FilmError("Gemini's media could not be decoded") from None
        if request.capability == "speech" and not raw.startswith(b"RIFF") and re.search(r"l16|pcm", mime, re.I):
            raw, mime = wav_of(raw, mime)
        usage = next((x["usageMetadata"] for x in reversed(chunks) if x.get("usageMetadata")), None)
        reported = next((x["modelVersion"] for x in chunks if x.get("modelVersion")), None)
        return self.save_output(request, job, raw, mime, usage=usage, reported_model=reported,
                                amount=price_of(route, usage), confirmed=False)

    def _interaction_output(self, request, route, job, answer: dict, block: dict) -> dict:
        mime = block.get("mime_type") or block.get("mimeType") or ("video/mp4" if request.capability == "video" else "audio/mpeg")
        try:
            raw = base64.b64decode(block["data"], validate=True) if block.get("data") else self.gemini.fetch(block.get("uri", ""))
        except ValueError:
            raise FilmError("Gemini's media could not be decoded") from None
        usage = answer.get("usage")
        return self.save_output(request, job, raw, mime, usage=usage, amount=price_of(route, usage),
                                reported_model=answer.get("model"), source_job_id=answer.get("id"), confirmed=False)

    # ---- asking after a job
    def collect(self, request, route, job) -> dict | None:
        """The saved result of a job that is done; None while it is still being made."""
        ticket = job["ticket"]
        if ticket.get("provider") == "fal":
            result = self.fal.wait(ticket)
            if result is None:
                return None
            if request.capability == "image":
                images = result.get("images") or []
                if len(images) != 1:
                    raise FilmError("fal returned several pictures where one was asked for; none is chosen for you")
                url = images[0].get("url")
            else:
                url = (result.get("video") or {}).get("url")
            if not url or urlparse(url).scheme != "https":
                raise FilmError("fal's result has no HTTPS address")
            raw, mime = self.fal.download(url)
            pictures = sum(k.startswith("image:") for k in request.references)
            return self.save_output(request, job, raw, mime or ("image/png" if request.capability == "image" else "video/mp4"),
                                    amount=route.estimate(request.ask.get("seconds", 0), pictures), confirmed=False,
                                    source_job_id=ticket["id"])
        if ticket.get("provider") != "gemini":
            raise FilmError("this job belongs to a provider the studio does not ask directly")
        answer = self.gemini.interaction(ticket["id"])
        block = output_media(answer, "video" if request.capability == "video" else "audio")
        if not block:
            status = answer.get("status") if isinstance(answer, dict) else None
            if status in PENDING:
                return None
            if status in ENDED:
                raise Failed(f"Gemini's job ended without a result: {status}{_why_not(answer)}")
            raise FilmError(f"Gemini calls the job {str(status)[:40]!r}, which the studio cannot read; look at Google's "
                            "own record of it, then resume or reconcile. Nothing is sent again")
        return self._interaction_output(request, route, job, answer, block)
