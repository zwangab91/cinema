# Cloud edit workspace

Run the production task in the user's selected Codex Cloud environment. Verify the execution target before setup. Keep media, downloads, caches, processing and renders in the cloud workspace and the approved private store. Never move this work to a desktop or another machine as a fallback.

Use the private brief attached to the task. Copy it unchanged to `work/brief.md` in the cloud checkout, after verifying that path is ignored. Reuse an identical copy on restart. Read the brief, the existing project rules in `CLAUDE.md` and any private handoff before restoring data. A new session should continue a live edit or the most recent verified checkpoint pair.

- Check that the selected repository, branch and ancestry match the brief. Restrict all pushes to that branch. No force-pushes, merges, releases, publication or deployments.
- Follow [the cloud edit guide](docs/CLOUD_EDIT.md). In each cloud shell run `source scripts/activate_edit_cloud.sh` after setup. Use the attached Google Cloud identity and run the scoped storage checks before a restore. Keep renders content-named with `--keep-renders`. Complete the creative work and verify both picture and sound. Keep review evidence, recovery instructions and delivery files private.
- Commit and push reusable code, tests and non-sensitive documentation after meaningful milestones. Use explicit paths and inspect the staged diff. Run `python -m studio.rounds scan` on those paths before each commit. Keep briefs, storage references, source metadata, logs, media, private prompts, personal details, credentials and review decisions out of git.
- Never inherit prior spending authority. Use existing assets first. Only use paid services within explicit authorization for this task. If a capability is missing, continue independent checks and report the exact dependency.
