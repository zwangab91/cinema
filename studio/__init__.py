"""cinema — a small AI film studio.

A film is a Python module (see ``films/tianmu/film.py``) holding the script,
shot list and sound design.  The modules here turn it into picture and sound:

    stills    photoreal key frames (FLUX.2 klein, runs on CPU)
    motion    2.5D camera moves and atmosphere from a key frame + depth
    voice     narration (Qwen3-TTS)
    score     music cues (ACE-Step 1.5)
    foley     procedural ambience and spot effects
    titles    subtitles, cards and credits
    edit      timeline, mix and final export (ffmpeg)
    produce   key frames, clips, voices and music from other models a film chooses (docs/MODELS.md)
    store     keeps all of it in a private bucket, as versions (docs/STORAGE.md)

Heavy assets live in a work directory outside git (``CINEMA_WORK``).
"""
import importlib.util
import os
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent


def work_dir(slug: str) -> pathlib.Path:
    base = pathlib.Path(os.environ.get("CINEMA_WORK", ROOT / "work"))
    d = base / slug
    d.mkdir(parents=True, exist_ok=True)
    return d


def models_dir() -> pathlib.Path:
    return pathlib.Path(os.environ.get("CINEMA_MODELS", ROOT / "models"))


def load_film(path, *, fixes: bool = True):
    """Import ``<path>/film.py`` and return the module, with the fixes beside it (``fixes.json``, studio.fixes) laid
    over it. fixes=False: the film as its film.py writes it."""
    path = pathlib.Path(path)
    f = path / "film.py" if path.is_dir() else path
    if not f.is_file():
        raise FileNotFoundError(f"{f}: no film script there (a film is a folder with a film.py in it)")
    spec = importlib.util.spec_from_file_location("film", f)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.__dir_path__ = f.parent
    if fixes:
        from . import fixes as _fixes
        _fixes.apply(mod)
    return mod
