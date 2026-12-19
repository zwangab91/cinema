"""What a film asks of which model (docs/MODELS.md): the film script turned into requests.

A film chooses a route for each of four jobs in ``film.PRODUCTION``; what it leaves out is made by the studio's
own steps (the ``local:`` routes):

    PRODUCTION = dict(
        image_model="local:flux-2-klein-4b",        # key frames
        clip_model="fal:seedance-2.5",              # clips
        speech_model="gemini:gemini-3.8-flash-tts", # voices
        music_model="local:ace-step-1.5-xl-turbo",  # score
        overrides={"video:P08": "fal:seedance-2.5-reference"},   # one request (or one line's or cue's takes) elsewhere
        voices={"libai": "Charon", "friend": "Fenrir", "eunuch": "Orus"},   # a provider's voice for each speaker
        speech_takes=2, music_takes={"default": 1, "M6": 3},    # how many takes to choose from
        takes={"video:A05": 2},                     # a request made again: the earlier attempt is kept
    )

The studio site's asks (studio/webapp/apply.py) add four more, in production.json, each laid over key by key:

    prompts={"image:B11": "..."}                 # replaces the written text the plan builds the prompt from (a
                                                 # request id, or a line's or cue's takes: speech:u05, music:M3): a
                                                 # shot's still text (the look's lead, grade and tail stay around it),
                                                 # a cue's prompt (its tempo, key and the route's tail stay), a clip's
                                                 # prompt (a line said on camera stays); part of the fingerprint
    deliveries={"u05": "...", "u05_t2": "..."}   # replaces how a line (or one take of it) is to be said
    cast={"friend": {"prompt": "...", "shots": ["P07"]}}   # a character's reference sheet, image:REF_<id> (1:1),
                                                 # given to the key frames of the shots tagged with it (Li Bai keeps
                                                 # the shots film.py gives him, and these)
    cue_gain={"M3": 1.5}                         # a cue's level in dB, in place of film.CUES' gain (timeline, mix);
                                                 # remakes nothing
    grade={"P03": {"slope": [1.05, 1, 0.95], "offset": [0, 0, 0], "power": [1, 1, 1], "sat": 0.9}}
                                                 # a shot's colour grade (ASC CDL), applied to its clip by studio.edit;
                                                 # remakes nothing

Approval to spend, budgets and price quotes are not the film's but its maker's: they go in
``<work folder>/production.json``, which is laid over PRODUCTION and never committed:

    {"production_approved": true, "budgets": {"fal_usd": 40, "gemini_usd": 5}, "budget_usd": 45,
     "prices": {"fal:seedance-2.5-reference": {"per_second": 0.5, "source": "fal price page", "checked_at": "2026-12-13"}}}

Every picture, take and clip the film needs is one request, named after the file it fills in the work folder:

    image:<name>       stills/<name>.png           REF_libai, REF_libai_<look> (film.LIBAI_SHEETS), <shot>, <shot>b (second key frame), <shot>_fix
    speech:<line>_t<k> voice/raw/<line>_t<k>.wav   takes of a poem unit (u01 ..) or a spoken line
    music:<cue>_s<k>   score/takes/<cue>_s<k>.wav  takes of a cue
    video:<shot>       clips/<shot>.mp4

A request is known by its fingerprint: the route, the prompt, its settings and the content of the files it is made
from. How long a clip or cue has to run is not part of it: where a cue sits or how a shot is trimmed can change
without anything being made again, and a take is measured against the cut when it is accepted.

Building a plan reads the film script and the timeline only: no network, no model library, no media (but for
one thing: a shot whose clip says its line itself, studio.lipsync, is asked for the line's phrases at the times
the recorded line has them, measured on voice/parts/<line>.wav unless the film gives them).
"""
from __future__ import annotations

import json
import math
import re
from dataclasses import asdict, dataclass, field, replace
from datetime import date
from pathlib import Path

from . import work_dir
from .routes import CAPABILITIES, FIELDS, UNITS, FilmError, Route, catalog, digest, resolve

PROFILE = "cinema-studio/1"   # how requests are put together; a change here remakes everything, so it does not change
MODES = ("agent-assisted", "unattended")
KEYS = set(FIELDS.values()) | {"overrides", "takes", "speech_takes", "music_takes", "voices", "execution_mode",
                               "production_approved", "budgets", "budget_usd", "prices",
                               "prompts", "deliveries", "cast", "cue_gain", "grade"}
# laid over key by key, not replaced whole
MERGED = ("overrides", "takes", "voices", "budgets", "prices", "prompts", "deliveries", "cast", "cue_gain", "grade")
CAST_ID = re.compile(r"[a-z][a-z0-9_]{0,31}")
GAIN = (-24.0, 12.0)    # dB a cue's level may be moved to
MAX_TAKE = 9      # a request can be made again this often; after that it is the request itself that has to change
SLOTS = {"image": "stills/{}.png", "speech": "voice/raw/{}.wav", "music": "score/takes/{}.wav", "video": "clips/{}.mp4"}
HANDLE = 0.2          # seconds asked of a video model beyond what the cut needs
RESOLUTION = "720p"   # what video routes are asked for; the edit scales clips to the film's size
SPEAKING = 'Spoken on camera, in Mandarin: "{}"'


def number(value, label, *, minimum=0):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < minimum:
        raise FilmError(f"{label} must be a number, {minimum} or more")
    return value


# ------------------------------------------------------------------------------------------------ requests
@dataclass(frozen=True)
class AssetRequest:
    id: str
    route: str
    prompt: str
    references: tuple[str, ...] = ()
    take: int = 1
    settings: dict = field(default_factory=dict)
    route_version: str = ""
    # how much is asked for and how much the cut needs, in seconds: where it sits, not what it is
    ask: dict = field(default_factory=dict, compare=False)

    @property
    def capability(self) -> str:
        return self.id.split(":", 1)[0]

    @property
    def name(self) -> str:
        return self.id.split(":", 1)[1]

    def identity(self) -> dict:
        return {k: v for k, v in asdict(self).items() if k != "ask"}

    def fingerprint(self, assets: dict) -> str:
        refs = []
        for key in self.references:
            if key not in assets or not assets[key].get("sha256"):
                raise FilmError(f"{self.id}: {key} is not there yet")
            refs.append({"id": key, "sha256": assets[key]["sha256"]})
        return digest({"request": self.identity(), "references": refs, "profile": PROFILE})


@dataclass(frozen=True)
class ImageRequest(AssetRequest):
    pass


@dataclass(frozen=True)
class VideoRequest(AssetRequest):
    pass


@dataclass(frozen=True)
class SpeechRequest(AssetRequest):
    pass


@dataclass(frozen=True)
class MusicRequest(AssetRequest):
    pass


KINDS = {"image": ImageRequest, "video": VideoRequest, "speech": SpeechRequest, "music": MusicRequest}


def prompt_as_sent(request: AssetRequest, route: Route) -> str:
    """The request's prompt as a provider or a connected tool is given it.

    A model that takes its length from the prompt is told here how long the cue runs. That is where the take sits
    in the cut, not what it is: it comes from ``ask`` when the request is sent and is no part of the fingerprint,
    so a cut that is timed again does not make (and pay for) the song again."""
    seconds = request.ask.get("seconds")
    if request.capability == "music" and route.transport.get("length_in_prompt") and seconds:
        return f"{request.prompt} About {seconds:g} seconds long."
    return request.prompt


def request_from(saved: dict) -> AssetRequest:
    """A request as an attempt recorded it."""
    saved = dict(saved, references=tuple(saved.get("references", ())))
    return KINDS[saved["id"].split(":", 1)[0]](**saved)


# ------------------------------------------------------------------------------------------------ the selection
GRADE_BOUNDS = {"slope": (0.0, 4.0), "offset": (-1.0, 1.0), "power": (0.1, 4.0)}


def check_grade(g, where: str) -> dict:
    """An ASC CDL grade as production.json keeps it: slope, offset and power (three numbers each, R G B) and sat."""
    if not isinstance(g, dict) or set(g) != {"slope", "offset", "power", "sat"}:
        raise FilmError(f"{where} must be an ASC CDL: {{\"slope\": [r, g, b], \"offset\": [...], \"power\": [...], "
                        "\"sat\": n}")
    for key, (lo, hi) in GRADE_BOUNDS.items():
        v = g[key]
        if not (isinstance(v, list) and len(v) == 3 and all(isinstance(x, (int, float)) and not isinstance(x, bool)
                                                            and lo <= x <= hi for x in v)):
            raise FilmError(f"{where}[{key!r}] must be three numbers from {lo:g} to {hi:g}")
    if not (isinstance(g["sat"], (int, float)) and not isinstance(g["sat"], bool) and 0 <= g["sat"] <= 4):
        raise FilmError(f"{where}['sat'] must be a number from 0 to 4")
    return g


def production(film) -> dict:
    """film.PRODUCTION with the work folder's production.json laid over it, checked."""
    data = dict(getattr(film, "PRODUCTION", None) or {})
    overlay = work_dir(film.SLUG) / "production.json"
    if overlay.exists():
        try:
            private = json.loads(overlay.read_text(encoding="utf-8"))
        except ValueError as e:
            raise FilmError(f"{overlay}: not JSON ({e})") from None
        if not isinstance(private, dict):
            raise FilmError(f"{overlay}: must be one JSON object")
        for key, value in private.items():
            if key in MERGED and isinstance(value, dict) and isinstance(data.get(key), dict):
                data[key] = {**data[key], **value}
            else:
                data[key] = value
    unknown = set(data) - KEYS
    if unknown:
        raise FilmError(f"PRODUCTION: unknown settings {sorted(unknown)}; known: {sorted(KEYS)}")
    for capability, key in FIELDS.items():
        resolve(data.get(key), capability)
    for key in ("overrides", "takes", "voices", "budgets", "prices", "prompts", "deliveries", "cast", "cue_gain", "grade"):
        if not isinstance(data.setdefault(key, {}), dict):
            raise FilmError(f"PRODUCTION[{key!r}] must be a dict")
    if data.setdefault("execution_mode", MODES[0]) not in MODES:
        raise FilmError(f"execution_mode must be one of {MODES}")
    if not isinstance(data.setdefault("production_approved", False), bool):
        raise FilmError("production_approved must be true or false")
    if set(data["budgets"]) - set(UNITS):
        raise FilmError(f"budgets are kept per unit, one of {UNITS}; got {sorted(set(data['budgets']) - set(UNITS))}")
    for unit, value in data["budgets"].items():
        number(value, f"budgets[{unit!r}]")
    if data.get("budget_usd") is not None:
        number(data["budget_usd"], "budget_usd")
    for key, value in data["takes"].items():
        if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= MAX_TAKE:
            raise FilmError(f"takes[{key!r}] must be 1 to {MAX_TAKE}; a higher number is a new attempt, the earlier one is kept")
    for key, value in data["voices"].items():
        if not isinstance(value, str) or not value.strip():
            raise FilmError(f"voices[{key!r}] must name a voice")
    for label in ("prompts", "deliveries"):
        for key, value in data[label].items():
            if not isinstance(value, str) or not value.strip() or len(value) > 20000:
                raise FilmError(f"{label}[{key!r}] must be text (at most 20000 characters)")
    for key, value in data["cast"].items():
        if not isinstance(key, str) or not CAST_ID.fullmatch(key) or not isinstance(value, dict) \
                or set(value) - {"prompt", "shots"}:
            raise FilmError(f"cast[{key!r}]: a character is a lowercase id with a prompt for its sheet and the shots "
                            "it is in: {\"prompt\": \"...\", \"shots\": [\"P07\"]}")
        if "prompt" in value and (not isinstance(value["prompt"], str) or not value["prompt"].strip()):
            raise FilmError(f"cast[{key!r}]['prompt'] must be text")
        if not isinstance(value.get("shots", []), list) or not all(isinstance(x, str) for x in value.get("shots", [])):
            raise FilmError(f"cast[{key!r}]['shots'] must be a list of shot ids")
    for key, value in data["grade"].items():
        check_grade(value, f"grade[{key!r}]")
    for key, value in data["cue_gain"].items():
        number(value, f"cue_gain[{key!r}]", minimum=GAIN[0])
        if value > GAIN[1]:
            raise FilmError(f"cue_gain[{key!r}] must be {GAIN[0]:g} to {GAIN[1]:g} dB")
    for key in ("speech_takes", "music_takes"):
        value = data.setdefault(key, 1)
        counts = value.values() if isinstance(value, dict) else [value]
        if any(isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= 9 for n in counts):
            raise FilmError(f"{key} must be 1 to 9, or a dict of them with a 'default'")
    return data


def _takes(data, key, name) -> int:
    value = data[key]
    return value.get(name, value.get("default", 1)) if isinstance(value, dict) else value


def _group(request_id: str) -> str:
    """speech:u05_t1 -> speech:u05 and music:M3_s2 -> music:M3: the takes of one line or cue are chosen together."""
    capability, name = request_id.split(":", 1)
    if capability in ("speech", "music"):
        name = re.sub(r"_[ts]\d+$", "", name)
    return f"{capability}:{name}"


def request_ids(film, data: dict | None = None) -> list[str]:
    """Every request the film makes, in the order it is made. Needs no timeline."""
    from . import stills, voice
    data = production(film) if data is None else data
    done = stills.accepted(film)
    out = [f"image:{name}" for name, _, _ in stills.jobs(film) if not (name.endswith("_fix") and name[:-4] in done)]
    out[1:1] = [f"image:REF_{cid}" for cid in sheets(data) if cid != "libai"]
    for job in voice.jobs(film):
        out += [f"speech:{job['name']}_t{k}" for k in range(_takes(data, "speech_takes", job["name"]))]
    for cue in film.CUES:
        out += [f"music:{cue['id']}_s{k}" for k in range(1, _takes(data, "music_takes", cue["id"]) + 1)]
    return out + [f"video:{s['id']}" for s in film.all_shots()]


def sheets(data: dict) -> list[str]:
    """The characters the plan makes a reference sheet of: the lead (REF_libai, from film.py) and every one in
    PRODUCTION['cast'] given a prompt."""
    return sorted({"libai"} | {cid for cid, c in data["cast"].items() if c.get("prompt")})


def prompt_for(data: dict, request_id: str, built: str, wrap=None) -> str:
    """The prompt a request is sent with: the plan's own, or one given in PRODUCTION['prompts'] for it (or for its
    line's or cue's takes). A given prompt is the written one (a shot's still text, a cue's prompt, a character):
    wrap(text) puts around it what the plan puts around the film's own text for this request and route (the look's
    lead and tail, a cue's tempo, key and the route's tail, a line said on camera), so a retake asked with a new
    prompt keeps them."""
    given = data["prompts"].get(request_id) or data["prompts"].get(_group(request_id))
    if not given:
        return built
    return wrap(given) if wrap else given


def _still_wrap(film, name: str, shot):
    """text -> the key frame's (or Li Bai's sheet's) prompt as studio.stills builds it from its written text. A text
    that already begins as that prompt does (a prompt as sent, kept from before) is taken as it is. A shot's key
    frame begins with the shot's own still_lead where it has one (stills.still_lead): a text that begins with that
    lead is taken as it is, and one given for a shot whose still_lead is "" is always built around."""
    from . import stills

    def whole(lead, make):
        return lambda text: text if text.startswith(lead.strip()) else make(text)
    leads = stills.lead_lines(film)
    if name == "REF_libai":
        template = stills.ref_prompt(film)
        return whole(template.split("{who}")[0], lambda text: template.format(who=text))
    if name.startswith("REF_libai_"):
        return whole(leads["sheet"], lambda text: leads["sheet"] + stills._cap(text) + ". " + stills.SHEET_TAIL)
    if shot is None:
        return lambda text: text
    if name.endswith("_fix"):
        return whole(stills.FIX_LEAD, lambda text: stills.FIX_LEAD + stills._cap(text) + ". " + stills.POSE_TAIL)
    if shot.get("edit_of"):
        lead = leads["pose"] if shot.get("libai") and shot.get("pose2") else stills.EDIT_LEAD
        return whole(lead, lambda text: lead + stills._cap(text) + ". " + stills.POSE_TAIL)
    lead = stills.still_lead(film, shot)

    def make(text):
        return stills.prompt_for(film, dict(shot, still=text))
    return whole(lead, make) if lead.strip() else make


def route_for(film, request_id: str, data: dict | None = None) -> Route:
    """The route that makes a request: its own, its line's or cue's, or the film's choice for the job."""
    data = production(film) if data is None else data
    capability = request_id.split(":", 1)[0]
    over = data["overrides"]
    return resolve(over.get(request_id) or over.get(_group(request_id)) or data.get(FIELDS[capability]), capability)


def route_names(film, data: dict | None = None) -> dict[str, str]:
    """{request id: route name} for every request the film makes."""
    from . import stills
    data = production(film) if data is None else data
    ids = request_ids(film, data)
    # a correction that has been taken over is no longer made, but a word about it is not a mistake
    known = set(ids) | {_group(i) for i in ids} | {f"image:{name}" for name, _, _ in stills.jobs(film)}
    for label in ("overrides", "takes", "prompts"):
        if set(data[label]) - known:
            raise FilmError(f"PRODUCTION[{label!r}] names requests the film does not have: "
                            f"{sorted(set(data[label]) - known)}")
    lines = {i.split(":", 1)[1] for i in known if i.startswith("speech:")}
    if set(data["deliveries"]) - lines:
        raise FilmError(f"PRODUCTION['deliveries'] names lines the film does not have: "
                        f"{sorted(set(data['deliveries']) - lines)}")
    cues = {c["id"] for c in film.CUES}
    if set(data["cue_gain"]) - cues:
        raise FilmError(f"PRODUCTION['cue_gain'] names cues the film does not have: {sorted(set(data['cue_gain']) - cues)}")
    shots, drawn = {s["id"] for s in film.all_shots()}, set(sheets(data))
    if set(data["grade"]) - shots:
        raise FilmError(f"PRODUCTION['grade'] names shots the film does not have: {sorted(set(data['grade']) - shots)}")
    for cid, c in data["cast"].items():
        if set(c.get("shots", [])) - shots:
            raise FilmError(f"cast[{cid!r}] tags shots the film does not have: {sorted(set(c['shots']) - shots)}")
        if c.get("shots") and cid not in drawn:
            raise FilmError(f"cast[{cid!r}] tags shots but has no sheet to give them: give it a prompt")
    return {i: route_for(film, i, data).name for i in ids}


def routed_elsewhere(film) -> dict[str, str]:
    """{request id: route} for what this film has made by something other than the studio's own steps."""
    return {i: r for i, r in route_names(film).items() if not r.startswith("local:")}


def credit_rows(film) -> list[str]:
    """Who made picture, recitation and score, for the end credits: [picture, recitation, score]."""
    names = route_names(film)
    used = {c: [] for c in CAPABILITIES}
    for i, name in names.items():
        route = resolve(name, i.split(":", 1)[0])
        label = route.credit or f"{route.native_model} ({route.provider})"
        if label not in used[route.capability]:
            used[route.capability].append(label)
    picture = used["image"] + [c for c in used["video"] if c not in used["image"]]
    return [" · ".join(picture), " · ".join(used["speech"]), " · ".join(used["music"])]


# ------------------------------------------------------------------------------------------------ the plan
@dataclass
class Plan:
    film: object
    data: dict                      # the selection, approval, budgets and quotes
    requests: list[AssetRequest]    # in the order they can be made
    routes: dict[str, Route]        # the routes in use, with the film's own price quotes
    slots: dict[str, str]           # request id -> the file it fills, relative to the work folder
    sources: dict[str, str]         # files requests are made from that no request makes: the selected voice parts
    timeline: dict
    notes: list[str] = field(default_factory=list)

    @property
    def slug(self) -> str:
        return self.film.SLUG

    @property
    def estimated(self) -> bool:
        """Shot lengths are guesses until the recitation has been made and measured."""
        return bool(self.timeline.get("voice_estimated"))

    def request(self, request_id: str) -> AssetRequest:
        for r in self.requests:
            if r.id == request_id:
                return r
        raise FilmError(f"the film has no request {request_id!r}")

    def price(self, request: AssetRequest) -> float | None:
        route = self.routes[request.route]
        return route.estimate(request.ask.get("seconds", 0), sum(x.startswith("image:") for x in request.references))

    def command(self, request: AssetRequest, *, again=False) -> str:
        """The studio step that makes a local request."""
        film_dir = _film_arg(self.film)
        force = " --force" if again else ""
        name = request.name
        if request.capability == "image":
            return (f"python -m studio.stills encode {film_dir} --only {name} && "
                    f"python -m studio.stills render {film_dir} --only {name}{force}")
        if request.capability == "speech":
            line, k = name.rsplit("_t", 1)
            return f"venv_tts/bin/python -m studio.voice {film_dir} --only {line} --takes {int(k) + 1}{force}"
        if request.capability == "music":
            cue, seed = name.rsplit("_s", 1)
            return f"python -m studio.score gen {film_dir} --only {cue} --seeds {seed}{force}"
        return f"python -m studio.motion {film_dir} --only {name}{force}"

    def estimate(self, *, items=False) -> dict:
        totals, unpriced, rows, by_route = {}, [], [], {}
        for r in self.requests:
            route = self.routes[r.route]
            price = self.price(r)
            seconds = r.ask.get("seconds", 0)
            rows.append({"id": r.id, "route": route.name, "execution": route.execution, "unit": route.unit,
                         "estimate": price, "seconds": seconds, "references": list(r.references), "take": r.take})
            group = by_route.setdefault(route.name, {"requests": 0, "seconds": 0, "unit": route.unit, "estimate": 0,
                                                     "execution": route.execution, "unpriced": 0})
            group["requests"] += 1
            group["seconds"] = round(group["seconds"] + seconds, 3)
            if route.local:
                group["estimate"] = None
            elif price is None:
                unpriced.append(r.id)
                group["unpriced"] += 1
            else:
                totals[route.unit] = round(totals.get(route.unit, 0) + price, 6)
                group["estimate"] = round(group["estimate"] + price, 6)
        out = {"film": self.slug, "seconds": self.timeline["duration"], "requests": len(rows), "routes": by_route,
               "totals": totals, "unpriced": unpriced, "budgets": self.data["budgets"],
               "budget_usd": self.data.get("budget_usd"), "production_approved": self.data["production_approved"],
               "execution_mode": self.data["execution_mode"], "lengths_estimated": self.estimated, "notes": self.notes}
        if items:
            out["items"] = rows
        return out


def _film_arg(film) -> str:
    """The film's folder as the steps take it on the command line."""
    from . import ROOT
    path = Path(film.__dir_path__).resolve()
    try:
        return path.relative_to(ROOT).as_posix()
    except ValueError:
        return str(path)


def _quote(route: Route, quote) -> Route:
    """The film's own dated price for a route."""
    label = f"prices[{route.name!r}]"
    if not isinstance(quote, dict):
        raise FilmError(f"{label} must be a dict")
    extra = set(quote) - {"base", "per_second", "per_reference", "source", "checked_at"}
    if extra or not {"source", "checked_at"} <= set(quote):
        raise FilmError(f"{label}: needs source and checked_at, and base or per_second; unknown: {sorted(extra)}")
    if not isinstance(quote["source"], str) or not quote["source"].strip():
        raise FilmError(f"{label}: source must say where the price is from")
    try:
        if not isinstance(quote["checked_at"], str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", quote["checked_at"]):
            raise ValueError
        date.fromisoformat(quote["checked_at"])
    except ValueError:
        raise FilmError(f"{label}: checked_at must be a date, YYYY-MM-DD") from None
    values = {k: number(quote[k], f"{label}.{k}") for k in ("base", "per_second", "per_reference") if k in quote}
    if not {"base", "per_second"} & set(values):
        raise FilmError(f"{label}: needs base or per_second")
    return replace(route, base=values.get("base"), per_second=values.get("per_second"),
                   per_reference=values.get("per_reference", 0), evidence_date=quote["checked_at"],
                   evidence_source=quote["source"])


def key_frames(film, shot) -> tuple[str, str | None, list[str]]:
    """(the picture a shot starts on, the one it ends on if that is another, every picture the 2.5D step reads)."""
    by_id = {s["id"]: s for s in film.all_shots()}
    src = by_id[shot["reuse"]] if shot.get("reuse") else shot
    sid = src["id"]
    has_b = bool(src.get("still2") or src.get("pose2") or src.get("pre2") or src.get("strike"))
    every = [sid] + ([sid + "b"] if has_b else [])
    every += [f.split(":", 1)[1] for f in shot["fx"] if ":" in f and f.split(":", 1)[1] not in every]
    if shot.get("reuse"):                      # carries on from another shot: from its last pose, if it has one
        return (sid + "b" if src.get("pose2") else sid), None, every
    if shot.get("pre2") or shot.get("strike"):  # starts on the re-made picture and turns into (or flashes to) its own
        return sid + "b", (sid if shot.get("pre2") else None), every
    pose = shot.get("pose2")
    undone = bool(pose) and len(pose) > 3 and pose[3] is not None
    if shot.get("still2") or (pose and not undone):
        return sid, sid + "b", every
    return sid, None, every


# What the 2.5D step reads of a shot. Its clip is made from these and the key frames, not from the video prompt.
ENGINE = ("cam", "fx", "grade", "reuse", "pose2", "pre2", "strike", "recede", "sun", "match2", "face")


def build(film) -> Plan:
    """The film's requests, or a FilmError that lists everything a chosen route cannot do."""
    from . import cli, lipsync, stills, timeline, voice
    work = work_dir(film.SLUG)
    data = production(film)
    names = route_names(film, data)
    tl = timeline.build(film)
    notes, errors, routes, requests, slots, sources = [], [], {}, [], {}, {}

    saved = work / "timeline.json"
    if tl["voice_estimated"]:
        notes.append("shot lengths are estimates: no recitation has been measured yet (studio.voicecheck)")
    elif not saved.exists():
        notes.append(f"no timeline.json yet: python -m studio.timeline {_film_arg(film)}")
    elif json.loads(saved.read_text()) != json.loads(json.dumps(tl)):
        notes.append(f"timeline.json is out of date: python -m studio.timeline {_film_arg(film)}")

    def routed(request_id) -> Route:
        route = resolve(names[request_id], request_id.split(":", 1)[0])
        if route.name not in routes:
            routes[route.name] = _quote(route, data["prices"][route.name]) if route.name in data["prices"] else route
        return routes[route.name]

    def add(kind, request_id, route, prompt, references=(), settings=None, ask=None, wrap=None, **check):
        try:
            route.validate(references=sum(r.startswith("image:") for r in references), **check)
        except FilmError as e:
            hint = ""
            if check.get("audio") and not route.reference_audio:
                can = [r.name for r in catalog().values() if r.capability == "video" and r.reference_audio]
                hint = (f". Someone speaks on camera in this shot: give it a route that can, "
                        f"PRODUCTION['overrides'][{request_id!r}] = one of {can}")
                if lipsync.makes_sound(route):
                    hint += (f"; or let {route.name} say the line itself: lipsync=dict(...) on the shot "
                             "(studio.lipsync)")
            errors.append(f"{request_id}: {e}{hint}")
        take = data["takes"].get(request_id) or data["takes"].get(_group(request_id)) or 1
        requests.append(kind(request_id, route.name, prompt_for(data, request_id, prompt, wrap), tuple(references), take,
                             settings or {}, route.version(), ask or {}))
        capability, name = request_id.split(":", 1)
        slots[request_id] = SLOTS[capability].format(name)

    # key frames, and the characters' reference sheets they are made from
    cast, tagged = data["cast"], {}
    for cid in sheets(data):
        for sid in cast.get(cid, {}).get("shots", []):
            tagged.setdefault(sid, []).append(f"image:REF_{cid}")
    for cid in sheets(data):
        if cid != "libai":
            rid = f"image:REF_{cid}"
            add(ImageRequest, rid, routed(rid), cast[cid]["prompt"], (), {"aspect_ratio": "1:1"})
    for name, prompt, shot in stills.jobs(film):
        rid = f"image:{name}"
        if rid not in names:
            continue    # a correction that has been taken over
        wrap = _still_wrap(film, name, shot)
        if name == "REF_libai" and cast.get("libai", {}).get("prompt"):
            prompt = wrap(cast["libai"]["prompt"])      # who he is: the sheet's prompt is built around it
        refs = () if shot is None else (f"image:{shot['edit_of']}",) if shot.get("edit_of") else \
            (f"image:{stills.sheet_of(shot)}",) if shot.get("libai") else ()
        if name.endswith("_fix") and shot.get("fix_sheet"):
            # a correction of his face: the frame, then the sheet his face is taken from (fix_sheet: a look, or true)
            look = shot["fix_sheet"]
            refs += (f"image:{stills.sheet_of({'sheet': look if isinstance(look, str) else None})}",)
        if name == "REF_libai" and getattr(film, "LIBAI_PICTURE", None):
            # made from a picture the maker gives (a portrait to follow), kept in the work folder: no request makes it
            sources["image:PICTURE_libai"] = film.LIBAI_PICTURE
            refs = ("image:PICTURE_libai",)
        if shot is not None and not shot.get("edit_of"):
            refs += tuple(r for r in tagged.get(shot["id"], []) if r not in refs)
            # other key frames this one is made with (the same mountain, room or animal seen in another shot)
            refs += tuple(f"image:{x}" for x in shot.get("refs") or () if f"image:{x}" not in refs)
        for ref in refs:
            if ref not in names and ref not in sources:
                errors.append(f"{rid}: needs the picture {ref}, which the film does not make"
                              + (" (a sheet is one of film.LIBAI_SHEETS)" if "REF_libai_" in ref else ""))
        add(ImageRequest, rid, routed(rid), prompt, refs, {"aspect_ratio": "1:1" if name.startswith("REF_") else "16:9"},
            wrap=wrap)

    # voices
    for job in voice.jobs(film):
        for k in range(_takes(data, "speech_takes", job["name"])):
            rid = f"speech:{job['name']}_t{k}"
            route = routed(rid)
            if route.local:
                binding = voice.SPEAKER if job["kind"] == "custom" else "designed from the delivery"
            else:
                binding = data["voices"].get(job["speaker"])
                if not binding:
                    errors.append(f"{rid}: {route.name} needs a voice for {job['speaker']!r}: PRODUCTION['voices'][{job['speaker']!r}]")
            delivery = data["deliveries"].get(f"{job['name']}_t{k}") or data["deliveries"].get(job["name"]) \
                or job["instruct"]
            add(SpeechRequest, rid, route, job["text"], (),
                {"speaker": job["speaker"], "voice": binding, "delivery": delivery, "language": "zh",
                 "original_text": job["original"]})

    # score
    spans = {c["id"]: c for c in tl["music"]}
    for cue in film.CUES:
        span = spans[cue["id"]]
        needed = round(span["t1"] - span["t0"], 3)
        key = cue.get("key", film.KEY)
        for k in range(1, _takes(data, "music_takes", cue["id"]) + 1):
            rid = f"music:{cue['id']}_s{k}"
            route = routed(rid)
            asked = span["length"]
            if route.max_seconds:
                if needed > route.max_seconds:
                    errors.append(f"{rid}: {route.name} makes {route.max_seconds:g} seconds; the cue runs {needed:g}")
                asked = min(route.max_seconds, max(route.min_seconds, asked))
            def wrap(text, route=route, bpm=cue["bpm"], key=key):
                if route.local or f"Tempo {bpm} BPM" in text:   # how long it should run: said when it is sent
                    return text
                return f"{text}. Tempo {bpm} BPM, in {key}. {route.transport.get('prompt_tail', '')}".strip()
            add(MusicRequest, rid, route, wrap(cue["prompt"]), (), {"bpm": cue["bpm"], "key": key, "instrumental": True},
                {"seconds": asked, "needed": needed}, wrap=wrap, seconds=asked)

    # clips
    at = {s["id"]: s for s in tl["shots"]}
    for shot in film.all_shots():
        rid = f"video:{shot['id']}"
        route = routed(rid)
        t = at[shot["id"]]
        needed = round(t["head"] + t["dur"] + t["tail"], 4)
        first, last, every = key_frames(film, shot)
        spoken, lip = [], None
        if shot["say"] and shot["vo"]:      # someone is seen saying the line: the clip has to follow the recording
            line = next(v for v in tl["vo"] if v["shot"] == shot["id"])
            if lipsync.speaks_itself(shot, route):
                # ... or its model says the line itself, phrase by phrase at the times asked (studio.lipsync): no
                # recording is sent, so none is part of the request, and the line is later cut from the take
                try:
                    lip = lipsync.asked(film, shot, line, t, route)
                    spoken.append({"id": line["id"], "offset": lip["phrases"][0][0]})
                except FilmError as e:
                    errors.append(f"{rid}: {e}")
            else:
                spoken.append({"id": line["id"], "offset": round(line["t"] - t["start"] + t["head"], 3)})
                sources[f"part:{line['id']}"] = f"voice/parts/{line['id']}.wav"
        spec = route.transport
        settings = {"aspect_ratio": "16:9", "speech": spoken}
        if route.local:
            mode, pictures, asked, prompt = "key_frames", every, needed, ""
            settings["engine"] = {k: shot[k] for k in ENGINE}
        else:
            prompt = lip["base"] if lip else cli.video_prompt(film, shot)
            # a model that ends on a given picture only for short clips (Omni: 10 s) starts a longer one on its first,
            # unless all that runs past that is under the shot's fade out, where the edit holds the clip's last frame
            ends_within = spec.get("first_last_max_seconds", math.inf)
            held = 0.0
            faded = (t.get("out_fade") or (None, 0.0))[1]
            if spec.get("frame") == "image_urls" or spec.get("audio_image_mode") == "reference":
                mode, pictures = "reference", [first] + ([stills.sheet_of(shot)] if shot.get("libai") else [])
            elif spec.get("frames") == "first_last" and last and needed - faded <= ends_within:
                mode, pictures = "first_last", [first, last]
            else:
                mode, pictures = "start_frame", [first]
            asked = math.ceil(needed + HANDLE)
            if route.max_seconds:
                if needed > route.max_seconds:
                    errors.append(f"{rid}: {route.name} makes at most {route.max_seconds:g} seconds; the shot runs {needed:g}")
                asked = min(route.max_seconds, max(route.min_seconds, asked))
            if mode == "first_last" and asked > ends_within:
                asked = ends_within
                held = round(max(0.0, needed - asked), 4)   # under the fade out: the edit holds the last frame
        said = lip["said"] if lip else SPEAKING.format(shot["say"][1]) if spoken and not route.local else ""

        def wrap(text, said=said):
            return text + " " + said if said and said not in text else text
        prompt = wrap(prompt)
        refs = [f"image:{p}" for p in pictures] + [f"part:{s['id']}" for s in spoken if not lip]
        for ref in refs:
            if ref.startswith("image:") and ref not in names:
                errors.append(f"{rid}: needs the picture {ref}, which the film does not make")
        settings["image_mode"] = mode
        if not route.local:
            settings["resolution"] = spec.get("args", {}).get("resolution", RESOLUTION)
        if lip:
            settings.update(speaks_itself=True, phrases=lip["phrases"], language=lip["language"])
        add(VideoRequest, rid, route, prompt, refs, settings,
            {"seconds": asked, "needed": needed, **({"held": held} if not route.local and held else {})},
            wrap=wrap, seconds=asked, audio=bool(spoken) and not lip)

    unused = set(data["prices"]) - set(routes)
    if unused:
        errors.append(f"prices: {sorted(unused)} are not routes this film uses")
    if errors:
        raise FilmError("The plan cannot be made as chosen; nothing is sent until it can:\n  " + "\n  ".join(errors))

    # in an order in which everything a request is made from comes before it
    by_id = {r.id: r for r in requests}
    ordered, visiting, done = [], set(), set()

    def visit(key):
        if key in done:
            return
        if key in visiting:
            raise FilmError(f"{key} is made from itself")
        visiting.add(key)
        for ref in by_id[key].references:
            if ref in by_id:
                visit(ref)
        visiting.discard(key)
        done.add(key)
        ordered.append(by_id[key])

    for key in by_id:
        visit(key)
    return Plan(film, data, ordered, routes, slots, sources, tl, notes)
