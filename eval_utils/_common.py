"""Shared defaults for the eval_utils checks: where the work folder, the models and the outputs are.

Nothing here measures anything. Every path a check reads or writes can be given on its command line; these are only
the defaults used when it is not.

    work folder   --work, else $EVAL_WORK, else $CINEMA_WORK/<slug>, else <repo>/work/<slug> (the studio's own rule)
    outputs       <work>/checks/...  (inside the work folder; studio.store treats checks/ as scratch, so a save of
                  the work folder does not keep them: copy what is evidence into the review record,
                  experiments/<slug>_review)
    models        $CINEMA_MODELS, else <repo>/models (opencv/ for YuNet and SFace, liveportrait/ for lip landmarks)
    AST model     $AST_MODEL, else <models>/ast if it is there, else the Hugging Face id (downloaded on first use)
"""
import json
import os
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

# Tianmu's setting: the film these checks were written for. A new film passes --work (or sets EVAL_WORK).
TIANMU_DEFAULTS = {"slug": "tianmu"}

AST_ID = "MIT/ast-finetuned-audioset-10-10-0.4593"   # the AudioSet classifier every AST check used
YUNET = "face_detection_yunet_2023mar.onnx"
SFACE = "face_recognition_sface_2021dec.onnx"


def default_work() -> Path:
    """The film's work folder when --work is not given (no folder is created)."""
    if os.environ.get("EVAL_WORK"):
        return Path(os.environ["EVAL_WORK"])
    return Path(os.environ.get("CINEMA_WORK", REPO / "work")) / TIANMU_DEFAULTS["slug"]


def checks_dir(work) -> Path:
    """Where a check writes when no output is given: <work>/checks."""
    return Path(work) / "checks"


def models_dir() -> Path:
    return Path(os.environ.get("CINEMA_MODELS", REPO / "models"))


def opencv_model(name) -> Path:
    return models_dir() / "opencv" / name


def ast_model() -> str:
    """The AST model to load: $AST_MODEL, <models>/ast, or the Hugging Face id (about 350 MB, fetched once)."""
    if os.environ.get("AST_MODEL"):
        return os.environ["AST_MODEL"]
    local = models_dir() / "ast"
    return str(local) if (local / "config.json").exists() else AST_ID


def timeline(work) -> dict:
    return json.loads((Path(work) / "timeline.json").read_text())


def shot_texts(path) -> dict:
    """{shot id: what the clip shows} from a prompts file: the retake's retake.json ({"shots": {id: {"video": ...}}})
    or the studio's export films/<slug>/shots.json ({"shots": [{"id", "video_prompt"}]}). {} when no file is given."""
    if not path:
        return {}
    data = json.loads(Path(path).read_text())
    shots = data.get("shots", {})
    if isinstance(shots, dict):
        return {k: (v.get("video") or "") for k, v in shots.items()}
    return {s["id"]: (s.get("video_prompt") or "") for s in shots}


def cue_briefs(prompts=None, film=None) -> dict:
    """{cue id: the cue's brief}: from a prompts file with "cues" (the retake's retake.json), else from film.py CUES."""
    if prompts:
        cues = json.loads(Path(prompts).read_text()).get("cues")
        if cues:
            return {k: v.get("prompt", "") for k, v in cues.items()}
    if film:
        from studio import load_film
        return {c["id"]: c.get("prompt", "") for c in load_film(film).CUES}
    return {}
