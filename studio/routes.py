"""The model routes a film can choose from (studio/models.toml, docs/MODELS.md).

A route is ``provider:model`` for one of four jobs: key frames (image), clips (video), voices (speech) and
score (music). This module only reads the catalog: no network, no model libraries. A price is an estimate in the
route's own unit; a missing price is unknown, never zero.

    python -m studio.produce routes        # the catalog as JSON
"""
from __future__ import annotations

import functools
import hashlib
import json
import math
import tomllib
from dataclasses import asdict, dataclass, field
from pathlib import Path

CAPABILITIES = ("image", "video", "speech", "music")
# What a film uses when it says nothing: the studio's own steps.
DEFAULTS = {
    "image": "local:flux-2-klein-4b",
    "video": "local:studio-2.5d",
    "speech": "local:qwen3-tts-customvoice",
    "music": "local:ace-step-1.5-xl-turbo",
}
FIELDS = {"image": "image_model", "video": "clip_model", "speech": "speech_model", "music": "music_model"}
UNITS = ("gemini_usd", "fal_usd", "runway_credits", "local_compute_seconds")
USD_UNITS = ("gemini_usd", "fal_usd")
EXECUTIONS = ("api", "agent", "local")
# Fields of a route that say what it costs, not what it makes: changing them never remakes anything.
PRICE_FIELDS = ("base", "per_second", "per_reference", "token_prices", "unit", "evidence_date", "evidence_source",
                "price_is_estimate", "credit")
TOKEN_PRICES = ("input", "output", "image_output", "video_output")   # dollars per million tokens of each kind


class FilmError(ValueError):
    """Something the studio refuses to do, said so that the person can put it right."""


def digest(value) -> str:
    """One name for a JSON value: the SHA-256 of its canonical text."""
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                                     allow_nan=False).encode()).hexdigest()


@dataclass(frozen=True)
class Route:
    name: str
    capability: str
    execution: str
    native_model: str
    unit: str
    max_refs: int = 0
    min_seconds: float = 0
    max_seconds: float = 0
    reference_audio: bool = False
    base: float | None = None
    per_second: float | None = None
    per_reference: float = 0
    price_is_estimate: bool = True
    evidence_date: str = ""
    evidence_source: str = ""
    credit: str = ""
    transport: dict = field(default_factory=dict)       # how the request is put together: part of what the route makes
    token_prices: dict = field(default_factory=dict)    # dollars per million tokens, to price what a provider reports

    @property
    def provider(self) -> str:
        return self.name.split(":", 1)[0]

    @property
    def local(self) -> bool:
        return self.execution == "local"

    def estimate(self, seconds: float = 0, references: int = 0) -> float | None:
        """What one request is expected to cost, in ``unit``; None when no price is known."""
        if self.base is None and self.per_second is None:
            return None
        return round((self.base or 0) + (self.per_second or 0) * seconds + self.per_reference * references, 6)

    def validate(self, *, seconds: float = 0, references: int = 0, audio: bool = False):
        """Refuse what the route cannot take, before anything is sent."""
        if references > self.max_refs:
            raise FilmError(f"{self.name} takes at most {self.max_refs} reference pictures; this needs {references}")
        if self.max_seconds and not self.min_seconds <= seconds <= self.max_seconds:
            limit = (f"{self.min_seconds:g} seconds" if self.min_seconds == self.max_seconds
                     else f"{self.min_seconds:g} to {self.max_seconds:g} seconds")
            raise FilmError(f"{self.name} makes {limit}; this needs {seconds:g}")
        if audio and not self.reference_audio:
            raise FilmError(f"{self.name} cannot be made to follow a selected voice recording")

    def version(self) -> str:
        """What the route makes and how it is asked, without its price: a change here remakes the route's assets."""
        return digest({k: v for k, v in asdict(self).items() if k not in PRICE_FIELDS})


@functools.lru_cache(maxsize=4)
def _load(path: str) -> dict:
    with open(path, "rb") as f:
        data = tomllib.load(f)
    if set(data) != {"routes"}:
        raise FilmError("models.toml must hold only routes")
    allowed = set(Route.__dataclass_fields__) - {"name"}
    out = {}
    for name, raw in data["routes"].items():
        if not isinstance(raw, dict) or set(raw) - allowed:
            raise FilmError(f"models.toml: unknown settings for {name}: {sorted(set(raw) - allowed)}")
        try:
            route = Route(name=name, **raw)
        except TypeError as e:
            raise FilmError(f"models.toml: {name}: {e}") from None
        if name.count(":") != 1 or route.capability not in CAPABILITIES or route.execution not in EXECUTIONS:
            raise FilmError(f"models.toml: {name}: bad name, capability or execution")
        if (route.provider == "local") != (route.execution == "local"):
            raise FilmError(f"models.toml: {name}: only local: routes run on this machine")
        if not route.native_model or route.unit not in UNITS or not isinstance(route.reference_audio, bool):
            raise FilmError(f"models.toml: {name}: bad model, unit or reference_audio")
        for key in ("max_refs", "min_seconds", "max_seconds", "base", "per_second", "per_reference"):
            value = getattr(route, key)
            if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float))
                                      or not math.isfinite(value) or value < 0):
                raise FilmError(f"models.toml: {name}: {key} must be a number, zero or more")
        if not isinstance(route.max_refs, int) or route.min_seconds > route.max_seconds:
            raise FilmError(f"models.toml: {name}: bad reference or duration limits")
        if not isinstance(route.transport, dict):
            raise FilmError(f"models.toml: {name}: transport must be a table")
        if "prices" in route.transport:     # a price inside transport would remake every asset when it changes
            raise FilmError(f"models.toml: {name}: prices go in token_prices, not in transport")
        if not isinstance(route.token_prices, dict) or any(
                isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0
                for v in route.token_prices.values()):
            raise FilmError(f"models.toml: {name}: token_prices must be a table of numbers, zero or more")
        if route.token_prices and (set(route.token_prices) - set(TOKEN_PRICES)
                                   or not {"input", "output"} <= set(route.token_prices)):
            raise FilmError(f"models.toml: {name}: token_prices needs input and output, and may have "
                            f"{', '.join(TOKEN_PRICES[2:])}")
        out[name] = route
    for capability, name in DEFAULTS.items():
        if name not in out or out[name].capability != capability or not out[name].local:
            raise FilmError(f"models.toml: the default {capability} route {name} is missing")
    return out


def catalog(path: str | Path | None = None) -> dict[str, Route]:
    return dict(_load(str(path or Path(__file__).with_name("models.toml"))))


def resolve(name: str | None, capability: str) -> Route:
    if capability not in CAPABILITIES:
        raise FilmError(f"unknown capability {capability!r}")
    name = DEFAULTS[capability] if name is None else name
    if not isinstance(name, str) or name.count(":") != 1:
        raise FilmError(f"{name!r}: a route is written provider:model")
    route = catalog().get(name)
    if not route or route.capability != capability:
        have = ", ".join(r for r, v in catalog().items() if v.capability == capability)
        raise FilmError(f"{name!r} is not a registered {capability} route (registered: {have})")
    return route


def describe() -> list[dict]:
    return [asdict(r) for r in catalog().values()]
