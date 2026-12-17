# Tools: the skill's pictures, clips and HTML copy


The markdown files point to pictures and clips under `media/` (for example `media/gen/p06-futou-after.jpg` and
`media/owner/p26_….png`). The media is not in git. It is kept with this skill in the cinema bucket, as
`experiments/film_studio_skill`, with an HTML copy (`html/`) that shows every picture and clip in place for a person
to read. The sources the skill was written from (the phase notes, the issue ledgers, the whole conversation without
tool output) are in `experiments/film_studio_skill_sources`.

Each picture or clip is requested in the markdown by an HTML comment that starts with `media:` and names a shot, a
`before` and an `after` (for example `before="film v17 +2.0s" after="film v19 +2.0s"`: a cut version and a time into
the shot). `tools/` holds the scripts that build both from these requests; each file's first lines give its usage.

**Rebuild the HTML after editing the markdown** (from the repository root; needs the storage token for the pull,
and `pip install markdown`). Pull into a separate folder and copy only `media/` across: a pull also writes the
bucket's older markdown, which must not overwrite the repository's.

```bash
python -m studio.store pull experiments/film_studio_skill --work <scratch>/skill_pull
cp -r <scratch>/skill_pull/media .claude/skills/film-studio/
python3 .claude/skills/film-studio/tools/make_html.py .claude/skills/film-studio .claude/skills/film-studio/html
```

**Add or change a picture or clip.** Write or edit its `media:` comment, then render it and link it. `fetch_sources.py`
downloads the cuts and stored files every request names (several GB for all of them) and writes `sources.json`;
`make_media.py` renders with ffmpeg (DejaVu Sans for the labels); `link_media.py` writes the `*Media:*` line under
each request; `make_index.py` rebuilds `case/issues/INDEX.md` after an issue file changes. Sides are parsed by
`tools/mediaspec.py`, which maps "film vN" to Tianmu's saved cuts (`experiments/tianmu_full_gpt-image-2.6@N`).

```bash
PYTHONPATH=. python3 .claude/skills/film-studio/tools/fetch_sources.py .claude/skills/film-studio <scratch>/cache
python3 .claude/skills/film-studio/tools/make_media.py .claude/skills/film-studio <scratch>/cache/sources.json --only <id>
python3 .claude/skills/film-studio/tools/link_media.py .claude/skills/film-studio
```

Then rebuild the HTML as above, and save the skill as the next version of `experiments/film_studio_skill`
(`python -m studio.store save experiments/film_studio_skill --folder <a folder holding the markdown, media/ and
html/> --what "…"`; `reference/15-storage-and-records.md`). `media/` and `html/` stay out of git (`.gitignore`).
