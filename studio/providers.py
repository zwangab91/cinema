"""Requests to Gemini and fal, and what comes back (docs/MODELS.md).

The request shapes are those of zwangab91/cinema-astra (commit bb2b78f), which took them from zwangab91/storyvid:
Gemini pictures and voices through generateContent, Lyria clips as a stream, Omni video through the Interactions
API; fal through its queue. Lyria's full-length models are asked for the way Google's guide shows it (Interactions).
They were compared with Google's guides and fal's published endpoint descriptions on 2026-12-13 (docs/MODELS.md,
"Status", lists the two places where Google's examples are written differently), and are exercised here against
recorded answers (tests/test_models.py). They have also gone to live accounts since 13 December 2026: on 16 December
the whole Tianmu film was made again through them, 443 requests (docs/MODELS.md, "Status", "Live").

Runway has no adapter: its routes are made by a connected tool from an exported request (studio.produce run).

Rules kept throughout: a request that makes something is sent once and never again by itself; a key goes only to
its own provider's host, in a header, and no redirect is followed with it; a provider is never swapped for another.
Keys are read from the environment (GEMINI_API_KEY, FAL_KEY) and are never written anywhere: a key that could not
be sent is refused without being quoted, and every message that is printed or kept has the keys taken out of it
(``scrub``). What a provider calls a file is only a hint: a result is known by its own first bytes (``sniff``) and
is measured before it is accepted (journal.probe).
"""
from __future__ import annotations

import base64
import hashlib
import http.client
import io
import json
import math
import os
import re
import subprocess
import time
import urllib.error
import urllib.request
import wave
from pathlib import Path
from urllib.parse import urlparse

from .journal import EXTENSIONS, FOLDER, atomic_bytes, atomic_json, file_hash, inside
from .plan import prompt_as_sent
from .routes import FilmError, digest

GEMINI = "https://generativelanguage.googleapis.com"
FAL_QUEUE = "queue.fal.run"
API_REVISION = "2026-05-20"   # the Interactions API revision Google's guides send
# Answers that say the request itself was refused: nothing was started and nothing is owed.
REFUSALS = {400, 401, 403, 404, 405, 413, 415, 422, 429}
PENDING = ("in_progress", "pending", "queued")   # an interaction that is still being made
ENDED = ("completed", "failed", "cancelled", "incomplete")    # ... and one that is over
INTERACTION_ID = re.compile(r"[A-Za-z0-9_-]+")
KEY_SHAPE = re.compile(r"[\x21-\x7e]+")          # what a key is made of: visible ASCII, no blanks
SENDABLE = re.compile(r"[\x20-\x7e]*")           # what a header may hold
REDIRECTS = (301, 302, 303, 307, 308)


class Rejected(FilmError):
    """The provider refused the request outright. It can be put right and sent again."""


class NotSent(Rejected):
    """Stopped on this machine before anything was sent."""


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


class _HttpsOnly(urllib.request.HTTPRedirectHandler):
    """A result may be served from another address than the one given, but never over plain HTTP."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urlparse(newurl).scheme != "https":
            return None
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class Http:
    """A few lines of urllib. A request that carries a key never follows a redirect."""

    def __init__(self):
        self._strict = urllib.request.build_opener(_NoRedirect())
        self._loose = urllib.request.build_opener(_HttpsOnly())

    def request(self, method, url, *, headers=None, payload=None, timeout=120, follow=False) -> Response:
        host = urlparse(url).hostname
        if urlparse(url).scheme != "https" or not host:
            raise FilmError("only HTTPS addresses are asked")
        headers = dict(headers or {})
        if not all(isinstance(v, str) and SENDABLE.fullmatch(f"{k}{v}") for k, v in headers.items()):
            # http.client would refuse it as well, and quote the value in doing so: said here without it
            raise NotSent(f"a header of the request to {host} holds something that cannot be sent; nothing was sent")
        body = None if payload is None else json.dumps(payload).encode()
        req = urllib.request.Request(url, data=body, method=method, headers=headers)
        try:
            with (self._loose if follow else self._strict).open(req, timeout=timeout) as r:
                return Response(r.status, dict(r.headers), r.read())
        except urllib.error.HTTPError as e:
            try:
                content = e.read()
            except (OSError, http.client.HTTPException):
                content = b""
            return Response(e.code, dict(e.headers or {}), content)
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError, http.client.HTTPException) as e:
            # also an answer that broke off half way (IncompleteRead): what did arrive is not taken for the whole
            raise Unreachable(f"no answer from {host}: {type(e).__name__}") from None
        except ValueError as e:
            # urllib's own words are not repeated: they can quote an address or a header
            raise Unreachable(f"the request to {host} did not go through ({type(e).__name__})") from None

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


def read_key(value, variable: str) -> str:
    """A key as it was given or as the environment holds it, without the blanks or line end it came with."""
    return (value if value is not None else os.environ.get(variable, "")).strip()


def usable_key(key: str, variable: str) -> str:
    """Refuse a key that cannot be sent - by the variable's name, never by what it holds."""
    if not key:
        raise FilmError(f"{variable} is not set")
    if not KEY_SHAPE.fullmatch(key):
        raise FilmError(f"{variable} holds something no key has in it (a blank, a line end, a letter outside "
                        "ASCII); set it again. Nothing was sent")
    return key


LEAST = 8     # this many characters of a key in a row are taken out; anything shorter is found in ordinary words


def _runs(data, piece) -> list:
    """Where ``data`` repeats LEAST or more characters of ``piece`` in a row, as [start, end) pairs."""
    spans = []
    for i in range(len(piece) - LEAST + 1):
        window = piece[i:i + LEAST]
        at = data.find(window)
        while at != -1:
            start, k = at, i
            while start > 0 and k > 0 and data[start - 1] == piece[k - 1]:
                start, k = start - 1, k - 1
            end, k = at + LEAST, i + LEAST
            while end < len(data) and k < len(piece) and data[end] == piece[k]:
                end, k = end + 1, k + 1
            spans.append((start, end))
            at = data.find(window, at + 1)
    return spans


def _taken_out(data, keys, mark):
    """``data`` (text or bytes) without the keys: whole, and wherever LEAST or more of their characters stand in
    a row - a provider that quotes a key back may cut it short, or mask its middle."""
    spans = []
    for key in (*keys, os.environ.get("GEMINI_API_KEY", ""), os.environ.get("FAL_KEY", "")):
        # in the runs a message may quote it in when something in it had to be escaped
        for piece in set(re.split(r"[^\x21-\x7e]+", (key or "").strip())):
            if len(piece) >= LEAST:
                spans += _runs(data, piece.encode() if isinstance(data, bytes) else piece)
    if not spans:
        return data
    out, last = [], 0
    for start, end in sorted(spans):
        if start > last:
            out += [data[last:start], mark]
        elif not out:
            out.append(mark)
        last = max(last, end)
    out.append(data[last:])
    return mark[:0].join(out)


MARK = "[key]"      # what stands where a key was taken out


def scrub(text: str, *keys: str) -> str:
    """A message without the keys in it, whoever wrote it: messages are printed, and kept in the journal."""
    return _taken_out(text, keys, MARK)


def scrub_bytes(raw: bytes, *keys: str) -> bytes:
    """An answer without the keys in it, before it is kept: what is kept is saved with the film."""
    return _taken_out(raw, keys, MARK.encode())


class Gemini:
    def __init__(self, key=None, http=None):
        self.key = read_key(key, "GEMINI_API_KEY")
        self.http = http or Http()

    def headers(self, **extra) -> dict:
        return {"x-goog-api-key": usable_key(self.key, "GEMINI_API_KEY"), "Content-Type": "application/json", **extra}

    def post(self, path, body, *, timeout=600, **extra) -> Response:
        response = self.http.post(GEMINI + path, body, headers=self.headers(**extra), timeout=timeout)
        if response.status_code in REFUSALS:
            raise Rejected(f"Gemini refused the request (HTTP {response.status_code}){_reason(response)}")
        if response.status_code != 200:
            raise FilmError(f"Gemini answered HTTP {response.status_code}{_reason(response)}; nothing is sent again by itself")
        return response

    def interaction(self, ticket_id: str) -> dict:
        if not isinstance(ticket_id, str) or not INTERACTION_ID.fullmatch(ticket_id):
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
        if own and response.status_code in REDIRECTS:
            # Sent on to where the file is kept. The key is not taken along: that address is asked once, without it.
            onward = urlparse({k.lower(): v for k, v in response.headers.items()}.get("location", ""))
            if onward.scheme == "https" and onward.hostname and onward.hostname != parsed.hostname:
                response = self.http.get(onward.geturl(), headers={}, timeout=300, follow=True)
        if response.status_code != 200:
            raise FilmError("the generated file could not be fetched; resume the job, nothing is sent again")
        return response.content


class Fal:
    def __init__(self, key=None, http=None):
        self.key = read_key(key, "FAL_KEY")
        self.http = http or Http()

    def headers(self) -> dict:
        return {"Authorization": f"Key {usable_key(self.key, 'FAL_KEY')}", "Accept": "application/json",
                "Content-Type": "application/json"}

    def upload(self, raw: bytes, mime: str) -> str:
        # fal's inputs take data URIs, so no storage service of fal's is involved
        return f"data:{mime};base64,{base64.b64encode(raw).decode()}"

    @staticmethod
    def check(ticket: dict):
        for key in ("status_url", "response_url"):
            address = ticket.get(key) if isinstance(ticket, dict) else None
            parsed = urlparse(address if isinstance(address, str) else "")
            try:
                elsewhere = parsed.port not in (None, 443) or parsed.username is not None or parsed.password is not None
            except ValueError:
                elsewhere = True
            if parsed.scheme != "https" or parsed.hostname != FAL_QUEUE or elsewhere:
                # the key is sent there: to the queue itself, not to whatever else answers on that host or beside it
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
        if not isinstance(ticket, dict) or not isinstance(ticket.get("request_id"), str) or not ticket["request_id"]:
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
        if response.status_code in (400, 422) and _reason(response):
            # done, and what it came to is an error fal puts into words: the request was at fault. Without those
            # words it is only an answer the studio cannot read, and the job stays open to be asked after again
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
def _list(value) -> list:
    return value if isinstance(value, list) else []


def _table(value) -> dict:
    return value if isinstance(value, dict) else {}


def _text(value) -> str | None:
    return value if isinstance(value, str) and value else None


def inline_parts(response) -> list:
    """The generated media in an answer. What a model marks as its own thinking is not a result: a picture model
    may send sketches it made on the way, and Google's guide reads past every part with "thought" set."""
    if not isinstance(response, dict):
        raise FilmError("Gemini's answer is not the JSON object its guide describes")
    found = []
    for candidate in _list(response.get("candidates")):
        for part in _list(_table(_table(candidate).get("content")).get("parts")):
            if not isinstance(part, dict) or part.get("thought"):
                continue
            blob = part.get("inlineData") or part.get("inline_data")
            if isinstance(blob, dict):
                found.append(blob)
    return found


def _why(chunks: list) -> str:
    """Gemini's own reason for returning nothing, where it gave one."""
    for chunk in chunks:
        if not isinstance(chunk, dict):
            continue
        blocked = _table(chunk.get("promptFeedback")).get("blockReason")
        finish = [c.get("finishReason") for c in _list(chunk.get("candidates"))
                  if isinstance(c, dict) and c.get("finishReason") not in (None, "STOP")]
        if blocked or finish:
            return f" ({str(blocked or finish[0])[:60]})"
    return ""


def _why_not(answer) -> str:
    """An interaction's own word on why it has no result, where it gives one."""
    error = _table(answer).get("error")
    text = error.get("message") if isinstance(error, dict) else error
    return f" ({str(text)[:200]})" if text else ""


def sniff(raw: bytes, capability: str) -> str | None:
    """What a file is by its own first bytes, among the kinds the studio takes."""
    head = raw[:16]
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if head.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if head[:4] == b"RIFF" and head[8:12] in (b"WEBP", b"WAVE"):
        return "image/webp" if head[8:12] == b"WEBP" else "audio/wav"
    if head[4:8] == b"ftyp" and capability == "video":
        return "video/quicktime" if head[8:12] == b"qt  " else "video/mp4"
    if head.startswith(b"\x1a\x45\xdf\xa3") and capability == "video":
        return "video/webm"
    if head.startswith(b"fLaC"):
        return "audio/flac"
    if head.startswith(b"OggS"):
        return "audio/ogg"
    if head.startswith(b"ID3") or (len(head) > 1 and head[0] == 0xFF and head[1] & 0xE0 == 0xE0):
        return "audio/mpeg"
    return None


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


def _count(value) -> int | None:
    """A token count as a provider reports it: a whole number, not negative. Anything else is no count."""
    return value if type(value) is int and value >= 0 else None


def price_of(route, usage) -> float | None:
    """Dollars worked out from the tokens a provider reports: an estimate, never a statement of what was billed.

    None unless the report says everything the price is made of - what went in, what came out and, for a picture
    or a clip, how much of that was the picture or the clip. A report that leaves the output out is not a report
    that nothing was made: then what was set aside for the request stands."""
    prices = route.token_prices
    if not prices or not isinstance(usage, dict):
        return None
    if "total_input_tokens" in usage or "total_output_tokens" in usage:     # the Interactions API
        names = ("total_input_tokens", "total_output_tokens", "total_thought_tokens", "output_tokens_by_modality", "tokens")
        special = "video"
    else:                                                                   # generateContent
        names = ("promptTokenCount", "candidatesTokenCount", "thoughtsTokenCount", "candidatesTokensDetails", "tokenCount")
        special = "image"
    put_in, out, thought = (_count(usage.get(name)) for name in names[:3])
    if usage.get(names[2]) is None:
        thought = 0
    if put_in is None or not out or thought is None:
        return None
    media = 0
    if f"{special}_output" in prices:
        counts = [_count(x.get(names[4])) for x in _list(usage.get(names[3]))
                  if isinstance(x, dict) and str(x.get("modality")).lower() == special]
        if not counts or None in counts or not 0 < sum(counts) <= out:
            return None
        media = sum(counts)
    dollars = (put_in * prices["input"] + (out - media + thought) * prices["output"]
               + media * prices.get(f"{special}_output", 0)) / 1e6
    return round(dollars, 8) if math.isfinite(dollars) and dollars >= 0 else None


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
    sources = {}
    for event in events:
        asset = job["inputs"][f"part:{event['id']}"]
        if file_hash(inside(work, asset["path"])) != asset["sha256"]:
            raise FilmError(f"{request.id}: the selected recording of {event['id']} changed after the request was prepared")
        sources[f"part:{event['id']}"] = asset["sha256"]
    recipe = {"sources": sources, "events": events, "seconds": seconds, "format": "mp3-48k-mono-24k-v1"}
    # Named for what it is made of: a shot that was retimed since gets a guide of its own, and the earlier one stays.
    name = f"{job['id']}.{digest(recipe)[:12]}"
    target, manifest = folder / f"{name}.mp3", folder / f"{name}.json"
    if manifest.exists():
        try:
            saved = json.loads(manifest.read_text())
        except ValueError:
            saved = None
        if isinstance(saved, dict) and saved.get("recipe") == recipe and target.is_file() \
                and file_hash(target) == saved.get("sha256"):
            return saved
        # a guide that is not what its own record says is made again: it is worked out from the recordings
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
    temporary = folder / f".{name}.tmp.mp3"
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

    def clean(self, text) -> str:
        """A message fit to be printed or kept: no key in it, whoever wrote it."""
        return scrub(str(text), self.gemini.key, self.fal.key)

    def cleaned(self, value):
        """What a provider reports about a result, fit to be kept: the same, without a key in any of its words."""
        if isinstance(value, str):
            return self.clean(value)
        if isinstance(value, list):
            return [self.cleaned(v) for v in value]
        if isinstance(value, dict):
            return {self.clean(k): self.cleaned(v) for k, v in value.items()}
        return value

    def check_access(self, route):
        if route.execution != "api":
            return
        client, variable = {"gemini": (self.gemini, "GEMINI_API_KEY"), "fal": (self.fal, "FAL_KEY")}.get(
            route.provider, (None, None))
        if client is None:
            raise FilmError(f"{route.name} has no direct transport; it is made from an exported request (run --handoff)")
        if not client.key:
            raise FilmError(f"{route.name} needs {variable} in the environment")
        usable_key(client.key, variable)
        if route.provider == "fal":
            # A job is put on record by its addresses, and nothing that holds a key is put on record (named). A
            # key - or what stands in for one where a proxy adds the real key - that shares a run of characters
            # with fal's own addresses would make every job unrecordable, and that is better found out before a
            # request is sent than after.
            own = " ".join(f"https://{FAL_QUEUE}/{route.transport[k]}/requests/status"
                           for k in ("endpoint", "edit", "t2i") if isinstance(route.transport.get(k), str))
            if self.clean(own) != own:
                raise FilmError(f"GEMINI_API_KEY or FAL_KEY holds {LEAST} characters in a row that fal's own addresses "
                                "hold as well, so the studio could not tell a job's address from the key: set it to "
                                "something else. Nothing was sent")

    def named(self, ticket: dict) -> dict:
        """A provider's job, fit to be put on record. Its id and its addresses are written to the journal as they
        are - they are what the job is asked after by - so none of them may hold a key, or a piece of one."""
        # ... nor the mark a key was taken out for, in an answer that was kept and is read again: that is no
        # longer what the provider called the job
        if any(self.clean(value) != value or MARK in value for value in ticket.values()):
            raise FilmError("what names the provider's job holds an API key, or a piece of one, and no key is put on "
                            "record: the job is not written down. Look at the provider's own record of it, then "
                            "reconcile. Nothing is sent again")
        return ticket

    def check_ticket(self, request, route, ticket) -> dict:
        """A provider's job as its own record names it (reconcile --ticket), in the form the studio asks after."""
        if not isinstance(ticket, dict) or ticket.get("provider") != route.provider:
            raise FilmError("the ticket is for another provider than the request's route")
        provider, kind, _ = self.shape(request, route)
        if provider == "fal":
            ident = ticket.get("id") or ticket.get("request_id")
            if not isinstance(ident, str) or not INTERACTION_ID.fullmatch(ident):
                raise FilmError("fal's job is named by its request id, as text")
            self.fal.check(ticket)
            return self.named({"provider": "fal", "id": ident, "request_id": ident, "status_url": ticket["status_url"],
                               "response_url": ticket["response_url"]})
        if route.provider != "gemini" or kind == "content":
            raise FilmError(f"{route.name} answers in the request itself: there is no job to ask after. Take its "
                            "result by hand (import) or settle the attempt as failed (reconcile --failed)")
        if not isinstance(ticket.get("id"), str) or not INTERACTION_ID.fullmatch(ticket["id"]):
            raise FilmError("a Gemini job is named by its interaction id, as text")
        return self.named({"provider": "gemini", "id": ticket["id"]})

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

    def save_output(self, request, job, raw: bytes, mime, *, hint=None, usage=None, reported_model=None,
                    amount=None, confirmed=False, source_job_id=None) -> dict:
        """Keep a provider's file as it came, then write down what it is the answer to.

        The type it was sent as names the file where the studio knows it; a provider that calls its result plain
        bytes is not left with a result that cannot be saved: then the result's own word for itself (hint) and
        last the file's first bytes say what it is. What it measurably is, is found when it is taken in."""
        said = [str(x or "").split(";")[0].strip().lower() for x in (mime, hint)]
        kind = next((x for x in (*said, sniff(raw, request.capability)) if x in EXTENSIONS), None) if raw else None
        if not kind:
            raise FilmError(f"{request.id}: the provider returned nothing usable ({said[0] or 'no type'})")
        sha = hashlib.sha256(raw).hexdigest()
        target = self.work / FOLDER / "media" / f"{request.id.replace(':', '-')}.{sha[:16]}{EXTENSIONS[kind]}"
        if not target.is_file() or file_hash(target) != sha:
            atomic_bytes(target, raw)       # whole and on the disk before the receipt that names it
        receipt = {"path": target.relative_to(self.work).as_posix(), "sha256": sha, "amount": amount,
                   "confirmed": confirmed, "reported_model": self.cleaned(_text(reported_model)),
                   "source_job_id": self.cleaned(_text(source_job_id)),
                   "usage": self.cleaned(usage) if isinstance(usage, dict) else None,
                   "fingerprint": job["id"], "saved_at": time.time()}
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
                    "body": {"model": route.native_model, "input": prompt_as_sent(request, route)},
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
            parts.append({"text": prompt_as_sent(request, route)})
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
        except OSError:
            # The disk is the trouble, not the answer: it is kept if that still can be done, and the error stands,
            # so that the command stops here instead of sending requests whose answers it cannot keep.
            self.keep(request, route, job, response)
            raise
        except Exception as e:
            # It answered, it may have charged, and this answer comes only once. So it is kept, to be read again
            # (resume) or to have what is usable in it taken by hand (import). Nothing is sent a second time.
            why = str(e) if isinstance(e, FilmError) else f"the answer could not be read ({type(e).__name__}: {e})"
            raise FilmError(f"{self.clean(why)[:300]}{self.keep(request, route, job, response)}") from None

    def read(self, request, route, job, response: Response) -> dict:
        """What a provider's answer to a request comes to. Also reads an answer kept from an earlier run."""
        provider, kind, streaming = self.shape(request, route)
        if provider == "fal":
            ticket = self.fal.ticket(response)
            # what names the job, under the studio's own words for it; whatever else the answer holds is not kept
            return {"ticket": self.named({"provider": "fal", "id": ticket["request_id"], "request_id": ticket["request_id"],
                                          "status_url": ticket["status_url"], "response_url": ticket["response_url"]})}
        if kind == "content":
            return {"receipt": self._content_output(request, route, job, response, streaming)}
        try:
            answer = response.json()
        except ValueError:
            raise FilmError("Gemini answered with something that is not JSON") from None
        if not isinstance(answer, dict):
            raise FilmError("Gemini's answer is not the JSON object its guide describes")
        ident = answer.get("id")
        if not isinstance(ident, str) or not INTERACTION_ID.fullmatch(ident):
            ident = None        # nothing that could be asked after
        block = output_media(answer, "video" if kind == "video" else "audio")
        if block:       # made while the request waited: the result is in the answer itself
            try:
                return {"receipt": self._interaction_output(request, route, job, answer, block)}
            except Exception:
                if not ident:
                    raise       # with a job on record, the result is asked after there instead
        if ident:               # not there yet, or over without a result: asked after like any job
            return {"ticket": self.named({"provider": "gemini", "id": ident})}
        raise FilmError("Gemini's answer held no result and no job to ask after")

    def answer_file(self, request, route, job) -> Path:
        """Where an answer the studio could not read is kept."""
        return self.work / FOLDER / "answers" / f"{job['id']}.{'sse' if self.shape(request, route)[2] else 'json'}"

    def keep(self, request, route, job, response: Response) -> str:
        """Keep an answer as it came - but for a key: an answer may quote what it was sent, and what is kept here
        is saved with the film."""
        target = self.answer_file(request, route, job)
        try:
            if not target.exists():
                atomic_bytes(target, scrub_bytes(response.content, self.gemini.key, self.fal.key))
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
        mime = _text(media[0].get("mimeType")) or _text(media[0].get("mime_type")) or ""
        if any((_text(p.get("mimeType")) or _text(p.get("mime_type")) or mime) != mime for p in media):
            raise FilmError("the stream changed its media type half way")
        try:
            raw = b"".join(base64.b64decode(p["data"], validate=True) for p in media)
        except (KeyError, ValueError, TypeError):
            raise FilmError("Gemini's media could not be decoded") from None
        if request.capability == "speech" and not raw.startswith(b"RIFF") and re.search(r"l16|pcm", mime, re.I):
            raw, mime = wav_of(raw, mime)
        usage = next((x["usageMetadata"] for x in reversed(chunks) if isinstance(x.get("usageMetadata"), dict)), None)
        reported = next((x["modelVersion"] for x in chunks if _text(x.get("modelVersion"))), None)
        return self.save_output(request, job, raw, mime, usage=usage, reported_model=reported,
                                amount=price_of(route, usage), confirmed=False)

    def _interaction_output(self, request, route, job, answer: dict, block: dict) -> dict:
        mime = _text(block.get("mime_type")) or _text(block.get("mimeType")) \
            or ("video/mp4" if request.capability == "video" else "audio/mpeg")
        if block.get("data"):
            try:
                raw = base64.b64decode(block["data"], validate=True)
            except (ValueError, TypeError):
                raise FilmError("Gemini's media could not be decoded") from None
        elif _text(block.get("uri")):
            raw = self.gemini.fetch(block["uri"])       # its own errors say what happened: they are not reworded
        else:
            raise FilmError("Gemini's result has neither its media nor an address for it")
        usage = answer.get("usage")
        return self.save_output(request, job, raw, mime, usage=usage, amount=price_of(route, usage),
                                reported_model=answer.get("model"), source_job_id=answer.get("id"), confirmed=False)

    # ---- asking after a job
    def collect(self, request, route, job) -> dict | None:
        """The saved result of a job that is done; None while it is still being made."""
        ticket = job.get("ticket")
        if not isinstance(ticket, dict):
            raise FilmError("this attempt has no job on record to ask after")
        if ticket.get("provider") == "fal":
            result = self.fal.wait(ticket)
            if result is None:
                return None
            if not isinstance(result, dict):
                raise FilmError("fal's result is not the JSON object its description gives")
            if request.capability == "image":
                images = result.get("images")
                if isinstance(images, list) and len(images) > 1:
                    raise FilmError("fal returned several pictures where one was asked for; none is chosen for you")
                made = images[0] if isinstance(images, list) and images else None
            else:
                made = result.get("video")
            if not isinstance(made, dict):
                raise FilmError(f"fal's result holds no {'picture' if request.capability == 'image' else 'clip'} "
                                "where its description puts one")
            url = made.get("url")
            if not isinstance(url, str) or urlparse(url).scheme != "https":
                raise FilmError("fal's result has no HTTPS address")
            raw, mime = self.fal.download(url)
            pictures = sum(k.startswith("image:") for k in request.references)
            return self.save_output(request, job, raw, mime, hint=made.get("content_type"),
                                    amount=route.estimate(request.ask.get("seconds", 0), pictures), confirmed=False,
                                    source_job_id=ticket.get("id"))
        if ticket.get("provider") != "gemini":
            raise FilmError("this job belongs to a provider the studio does not ask directly")
        answer = self.gemini.interaction(ticket.get("id"))
        if not isinstance(answer, dict):
            raise FilmError("Gemini's answer is not the JSON object its guide describes")
        block = output_media(answer, "video" if request.capability == "video" else "audio")
        if not block:
            status = answer.get("status")
            if status in PENDING:
                return None
            if status == "completed":
                # Done, Google says - and nothing where the studio reads a result. No file was looked at, so
                # nothing is said against the job: it stays open, to be asked after again or collected by hand.
                raise FilmError("Gemini says the job is done, but its result is not where the studio reads one"
                                f"{_why_not(answer)}; the job stays as it is. Nothing is sent again")
            if status in ENDED:
                raise Failed(f"Gemini's job ended without a result: {status}{_why_not(answer)}")
            raise FilmError(f"Gemini calls the job {str(status)[:40]!r}, which the studio cannot read; look at Google's "
                            "own record of it, then resume or reconcile. Nothing is sent again")
        return self._interaction_output(request, route, job, answer, block)
