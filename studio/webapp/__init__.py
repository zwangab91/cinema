"""The studio site (docs/SITE.md): a film's versions scene by scene and frame by frame, over the bucket.

    auth.py     passwords, signed session cookies, the read token for machines (as middleware.ts checks them)
    films.py    a version's record as the site shows it: acts, shots, key frames, clips, voice, renders, notes
    drafts.py   drafts and versions: every change kept in the film's draft, Save Version, Discard, Continue from,
                Restore, Promote, Lock (docs/STORAGE.md, "The site's drafts and versions")
    hosted.py   the JSON API (api/studio.py on Vercel; python -m studio.webapp locally, with the built pages)

The pages are the React app in studio/ui (built by scripts/build_site.sh into studio/ui/dist/studio/).
"""
