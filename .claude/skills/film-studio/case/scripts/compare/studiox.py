"""Run a studio module with a work folder's own frame prompts.

If $CINEMA_WORK/prompt_patch.json exists ({frame name: prompt}), the frames it names are asked with those prompts
instead of the film's; everything else is the film's own. Nothing in the repository changes.
usage (from /home/user/cinema): python3 studiox.py <studio module> [args...]
"""
import json
import os
import pathlib
import runpy
import sys

sys.path.insert(0, "/home/user/cinema")
import studio  # noqa: E402

# $CINEMA_WORK/retouch.json ({frame: correction}) adds this folder's own corrections to the film's RETOUCH
retouch_file = pathlib.Path(os.environ["CINEMA_WORK"]) / "retouch.json"
if retouch_file.exists():
    extra = json.loads(retouch_file.read_text(encoding="utf-8"))
    load_film = studio.load_film

    def load_film_x(path):
        film = load_film(path)
        film.RETOUCH = {**getattr(film, "RETOUCH", {}), **extra}
        return film

    studio.load_film = load_film_x  # before any studio module binds it with "from . import load_film"

import studio.stills as stills  # noqa: E402

patch_file = pathlib.Path(os.environ["CINEMA_WORK"]) / "prompt_patch.json"
if patch_file.exists():
    patch = json.loads(patch_file.read_text(encoding="utf-8"))
    original = stills.jobs

    def jobs(film):
        # a patch value is a prompt, or {"prompt": ..., "edit_of": "<frame>"} to make the frame an edit of another one
        out = []
        for name, prompt, shot in original(film):
            p = patch.get(name, prompt)
            if isinstance(p, dict):
                shot = dict(shot, edit_of=p["edit_of"]) if p.get("edit_of") else shot
                p = p["prompt"]
            out.append((name, p, shot))
        return out

    stills.jobs = jobs

module = sys.argv[1]
sys.argv = [f"studio.{module}"] + sys.argv[2:]
runpy.run_module(f"studio.{module}", run_name="__main__", alter_sys=True)
