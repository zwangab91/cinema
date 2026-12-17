"""Quality checks for a film: the scripts that measured or judged frames, clips, faces, sound and mixes on Tianmu.

Each check runs from the repository root:

    PYTHONPATH=. python -m eval_utils.<name> --help

See README.md in this folder for the list, what each catches, and its status on Tianmu. The pass bars live in the
skill's playbook (.claude/skills/film-studio/checks.md); Tianmu's own numbers are in the case file
(.claude/skills/film-studio/case/13-automated-eval.md, "Bars").
"""
