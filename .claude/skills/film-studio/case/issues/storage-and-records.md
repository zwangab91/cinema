# Storage and records

These are the owner's notes on where the film's work was kept and how it was recorded: delivery copies, the
versioned store in the cinema bucket (`studio.store`, append-only, after storyvid's STORAGE.md), the one-hour storage
token, the round logs, the conversation record and the saved cuts. They came back again and again, from the first
day (12 Dec) to the last hour (16 Dec 23:35), for four reasons. Records were rebuilt after the fact instead of saved
at the end of each round. Work lived on the container's RAM disk (`/dev/shm`) and scratchpad, which do not survive
the session. The bucket token lasts one hour and only the owner can renew it. And the save itself had silent gaps (a
cut looked up under the wrong name; files outside a keep-list passed over without a word). Out of these notes came
the owner's standing rule, now in the repo's CLAUDE.md: “REMEMBER AS A RULE that for any goal loop, you should be
KEEP DETAILED RECORD OF EVERYTHING in every iteration to Google Cloud.” [O156]. Prevention is taught in
`reference/15-storage-and-records.md`. Times are UTC. OWN-004 (the token) was moved here from the process file, to sit with
the other two token entries, OWN-247 and OWN-255.

**Contents:**
- Delivery and the bucket: [OWN-001](#own-001) Google Drive · [OWN-003](#own-003) save all artifacts ·
  [OWN-005](#own-005) only JSON files · [OWN-006](#own-006) the story and prompts · [OWN-033](#own-033) edit history
  as versions · [OWN-034](#own-034) links and storage used
- Tokens: [OWN-004](#own-004) the hourly token · [OWN-247](#own-247) it keeps expiring · [OWN-255](#own-255) a
  longer token
- Every round recorded: [OWN-246](#own-246) save before clips · [OWN-249](#own-249) the rule · [OWN-250](#own-250)
  the conversation record
- Cuts and renders: [OWN-251](#own-251) intermediate cuts · [OWN-252](#own-252) no render per version ·
  [OWN-253](#own-253) v16's cut · [OWN-254](#own-254) earlier versions

### OWN-001 · Save the film in Google Drive {#own-001}

**Raised** [O002] 12 Dec 16:21 · **Area** Delivery of prototype film v2 · **Status** partly fixed (14 parts); superseded by bucket

**The owner's words**

> “Can you save the MP4 in my Google Drive? I can view it there.” [O002]

**What was wrong.** The owner could not yet watch the film: a minute earlier the app had refused the 487 MiB delivery
copy (its limit turned out to be 400 MiB). The Google Drive connector refuses uploads above about 7 MB per file
("Sending it again won't help."). The encodes that did fit the app were 378.7 MiB at 1080p and 187 MiB at 720p.

**What was tried.**
1. Upload the 1080p film to Drive by file reference: refused.
2. Other channels, weighed and not used: Dropbox caps files at 150 MiB and had not been asked for; a release on the
   public repo would have published the film.
3. Deliver in the app instead: 720p at 16:24, 1080p at 16:35.

**The fix.** Film v2 (20:17–20:27) re-encoded at 720p H.264 and cut at hard cuts into 14 parts of about 5.85 MB
(boundaries 0, 55, 96, 140, 192, 235, 288, 338, 389, 446, 494.1, 546.1, 591.1, 640.1, 691.1 s). The parts went into a
private Drive folder with an index document saying which lines each part holds. Each part's Drive size matched its
local byte count; playback in Drive was not checked. The owner was told to save the in-app 1080p file to Drive
themselves. Claude's offer of one 150 MB file in Dropbox went unanswered. Cost $0.

**Before and after.** Before: no copy where the owner could watch it. After: 14 softer 720p parts in Drive. The next
day the owner asked for Google Cloud storage instead [OWN-003].

**Caught by** the owner only. Now the master lives in the bucket and the owner gets links.

**Lesson.** Check a delivery channel's size limit before promising it. Keep the master in versioned storage and send
links, not files.

### OWN-003 · Save ALL artifacts to Google Cloud {#own-003}

**Raised** [O005] 13 Dec 09:29 · **Area** Whole project · **Status** fixed (bae8425); came back

**The owner's words**

> “1. Can you merge the branch to main?
> 2. Can you follow the convention / process here [address omitted: the storyvid repository's docs/STORAGE.md] to save
> ALL the artifacts (story plot, prompts, generated assets) to Google Cloud?” [O005]

**What was wrong.** The work existed only in the container and in git. There was no cloud record of the story, the
prompts or the generated media.

**What was tried.** Storyvid's rules forbid deletion, so a wrong save would be permanent. Before the real run Claude
rehearsed at full size against the offline stand-in `tests/gcs_fake.py`, tested a restore, wrote manifests and added
guards against double saves.

**The fix.** `studio.store`, a versioned, append-only store following storyvid's STORAGE.md (31 tests), and
`scripts/setup_storage.sh` for the owner to make a token in Cloud Shell. Saved `films/tianmu` v1 and v2 and
`experiments/tianmu_ltx_video`: 436 objects, 6.04 GB, every file checked by SHA-256 read-back. Main at `bae8425`.
Cost: storage only.

**Before and after.** Before: nothing in the cloud. After: `store://films/tianmu@2`. The owner then could not find
the files [OWN-005] or the prompts [OWN-006].

**Caught by** the owner only. The request came back as [OWN-033] (edit history), [OWN-246] (save before clips),
[OWN-249] (every round, and the rule), [OWN-252] and [OWN-254] (renders missing). The CLAUDE.md goal-loop rule now
makes the save part of every iteration.

**Lesson.** Save every artifact (story, prompts, media, renders) to a versioned cloud store as you go, and verify it
by reading it back.

### OWN-004 · The hourly token and the secret form {#own-004}

**Raised** [O006] 13 Dec 10:34 (and [O007]–[O009]; 14 Dec [O053], [O054], [O057], [O060]) · **Area** Bucket access · **Status** open (recurs to O204)

**The owner's words**

> “What's the action item for now?” [O006]

> “Can you tell me how to get the secret?” [O007]

> “And what command to run, and the cloud shell link?” [O008]

> “OK got the token. Where should i paste it?” [O009]

> “What command should I run in the Cloud shell?” [O053]

> “Token's ready, bring up the form” [O054]

> “I'd added the token already” [O057]

> “Done refreshing the token” [O060]

**What was wrong.** Bucket access uses a one-hour access token. The owner makes it in Cloud Shell with
`scripts/setup_storage.sh` and saves it as a network secret on the session's environment, so every save more than an
hour after the last refresh needs the owner. On 13 Dec the first credential form was dismissed because Claude opened
it before the owner had a token. On 14 Dec the form failed because the conversation was too long; the owner added
the token by hand in the environment's settings; the first value was refused ("Invalid Credentials", probably a bad
paste), and it worked from 09:52.

**What was tried.** Step-by-step instructions each time; asking for the token only once the owner has it on screen;
the environment's network-secret settings as the fallback. A re-run of a save does not resend files already in the
bucket (`6d2b8e5`), so an expired token mid-save loses nothing.

**The fix.** None lasting on 13–14 Dec. Later mitigations: a waiter that saves as soon as a token arrives [OWN-247]
and a 12-hour option [OWN-255].

**Before and after.** Before and after alike, in this range: each save waited for the owner to make and paste a token.

**Caught by** the owner only.

**Lesson.** Set up a long-lived, least-privilege credential once (the web app later used workload identity, with no
key), or make saves wait for a token by themselves. Ask for a token only when a save is actually waiting.

### OWN-005 · "I only see the json files?" {#own-005}

**Raised** [O010] 13 Dec 10:55 · **Area** Bucket layout · **Status** fixed (explained)

**The owner's words**

> “I only see the json files?  Where are the 398 generated files?” [O010]

The owner sent a screenshot with this message; it is private (it shows account details) and is not shown or
described here.

**What was wrong.** The owner had opened `versions/`, which holds only the JSON version records. Media are stored by
content under `media/` (404 files) and renders under `renders/films/tianmu/`. The layout was not self-explanatory to
someone browsing the bucket console.

**What was tried.** Nothing before the answer.

**The fix.** Claude explained the layout with links, then offered readable copies of the records [OWN-006].

**Before and after.** Before: a console view of JSON files only. After: the same layout, explained; readable copies
beside each version from `cb51c42`.

**Caught by** the owner only.

**Lesson.** A person browsing the bucket console must find the media and the text without reading code. It came back
as "the storage interface has less clarity" [O094], fixed in the app [OWN-042].

### OWN-006 · Which files are the story and the prompts? {#own-006}

**Raised** [O011] 13 Dec 10:58 (follow-up [O012] 11:04) · **Area** Bucket records · **Status** fixed (cb51c42)

**The owner's words**

> “Which files are the stories and prompts?” [O011]

> “Yes” [O012] (to the offer of readable copies)

**What was wrong.** The screenplay, the shot list and the prompts existed only inside each version's JSON `records`.

**What was tried.** Nothing before the fix.

**The fix.** The store also writes each record as a plain file beside the version (for example
`versions/000002/film/screenplay.md`), and the earlier versions were backfilled. 33 tests; 461 objects; commit
`cb51c42` ("Store: a version's records are also plain files beside it, to read in the console").

**Before and after.** Before: the text only inside JSON. After: `store://films/tianmu@2/film/screenplay.md` and its
siblings, readable in the console.

**Caught by** the owner only.

**Lesson.** Keep a human-readable copy of every record next to the machine record.

### OWN-033 · Sync everything and save the edit history as versions {#own-033}

**Raised** [O050] 14 Dec 09:05 (follow-ups [O051] 09:08, [O052] 09:39) · **Area** Key-frame review rounds · **Status** fixed (28 versions); came back

**The owner's words**

> “Alright I think we're ready to start taking the full film for GPT and NB 3 versions. Before that, can we make sure
> the assets are all synced to Google Cloud? I also want our complete edit histories saved as previous separate
> versions in Google Cloud with proper folder structure and names, together with the rationale of the edits. Is it
> doable?” [O050] (sent again as [O052])

> “Don't forget about the exact prompt used for each image, and the prompt editing/ modifications we did, together
> with rationales.” [O051]

**What was wrong.** The twelve key-frame review rounds of that morning lived only in the scratchpad. Nothing had
recorded each round's prompts and reasons when the round ended.

**What was tried.** The rounds were rebuilt afterwards from the journal, where every attempt carries its time, prompt,
references, cost and file. `installs.py` matched every still to its attempt (all differences 0.0). `rounds.py` held
each round's boundary, the owner's quotes and the reasons. `build_history.py` staged one folder per round. The save
was rehearsed against the offline stand-in (28 saves, 0 problems) before the real run. The token had to be refreshed
first [OWN-004].

**The fix.** The store now keeps a work folder's `notes/` text files as records and its pictures as files (commit
`779f645`; 35 store tests, 206 in all). Saved: GPT key frames v1–v12, Nano Banana 3 key frames v1–v3, 11 comparison
sets, the sound and an overview, plus `films/tianmu` v3. 28 versions; the bucket then held 2,604 objects, 12.16 GB; "VERIFY: 28 versions,
0 with problems". Each version holds `notes/CHANGES.md` (the owner's request quoted, why, the exact prompt before and
after with a word diff, the takes not kept), `notes/prompts.json` and `changes.jpg` (before | now | not kept |
restored).

**Before and after.** Before: rounds only in the scratchpad. After: for example
`store://experiments/tianmu_full_gpt-image-2.6@6/notes/CHANGES.md`. The owner's screenshot p14 (16 Dec 04:17) shows
these versions in the app's Library ("14 versions" of the GPT film).

<!-- media: id=own-033-library kind=owner-picture file=p14_87418217a579.webp caption="After: the saved versions in the web app's Library, 16 Dec" -->
*Media:* [the owner's picture p14](../../media/owner/p14_87418217a579.webp) — After: the saved versions in the web app's Library, 16 Dec <!-- media-links -->

**Caught by** the owner only. Came back on 16 Dec [OWN-246], [OWN-249]. Since then the CLAUDE.md rule makes the save
part of each round.

**Lesson.** Save each iteration as its own version, with its prompts and reasons, at the end of the iteration. A
rebuild afterwards works only because the journal kept everything.

### OWN-034 · Links to the buckets and films; storage used {#own-034}

**Raised** [O055] 14 Dec 09:44 (and [O056] 09:44, [O063] 15 Dec 00:17) · **Area** Bucket · **Status** fixed (answered)

**The owner's words**

> “Show me the link to the buckets” [O055]

> “How much cloud storage is used and how much left?” [O056]

> “Show me the link to the bucket where you stored the films?” [O063]

**What was wrong.** Save reports did not give the location or the size.

**What was tried.** Nothing before the answers.

**The fix.** Links given. About 6 GB before and 12.16 GB after the history save; no fixed quota; about 2 cents per GB
per month. The films are under `renders/experiments/<name>/out/`.

**Before and after.** Before: the owner had to ask. After: answered; later save reports name the version, file count,
size and the cut's path.

**Caught by** the owner only.

**Lesson.** Every save report gives the location, the size and the monthly cost.

### OWN-246 · Save everything before clip generation {#own-246}

**Raised** [O149] 16 Dec 12:23 · **Area** Bucket · **Status** fixed (v15)

**The owner's words**

> “Before clip generation, Please remember to save our new scene keyframes, new prompts, etc. (and everything else) to
> a new version in the bucket. Basically a complete record / backup of what we've worked on so far in Google Cloud.”
> [O149]

**What was wrong.** The clips had already started (P01–P05 made) with the new key frames and prompts saved nowhere,
and the storage token had expired.

**What was tried.** The clip run was stopped; a P06 request cut off mid-send may have cost about $0.70. While waiting
for a token [OWN-247], the save was rehearsed against the offline stand-in bucket (2.77 GB, no differences).

**The fix.** Version 15 (`CHANGES.md` quoting the owner, the frame and clip prompts, the journal) and the companion
review record v1 (1.6 GB: review pages, audit, comparison takes, scripts, logs), saved and verified byte for byte at
12:41.

**Before and after.** Before: new key frames only in the container. After:
`store://experiments/tianmu_full_gpt-image-2.6@15` and `store://experiments/tianmu_retake_review@1`.

**Caught by** the owner only. Now the CLAUDE.md rule requires a save at the end of every round.

**Lesson.** Save a version before every paid stage. Rehearse the save offline while waiting for credentials.

### OWN-247 · The one-hour storage token keeps expiring {#own-247}

**Raised** [O150] 16 Dec 12:25 (and [O151], [O152], [O158], [O159], [O186], [O203]) · **Area** Bucket token · **Status** recurring; mitigated

**The owner's words**

> “Show me the setup script command again” [O150]

> “Open token form” [O151]

> “Done” [O152]

> “What is the shell command to retrieve updated token?” [O158]

> “Done updating the secret. Can you retry?” [O159]

> “storage token updated” [O186]

> “Token refreshed” [O203]

**What was wrong.** The same cause as [OWN-004]: the token lasts one hour. It had run out before the saves at 12:24
and 16:23. It ran out again about 17:27 and stayed expired until 19:48, and again at 21:12, until 23:35. The secure
credential form failed ("session is too long"), so each time the owner pasted the token into the environment's
network-secret settings by hand. While the round 6 cut waited to be saved, the owner reviewed the older round 5 cut
in the app and flagged several things round 6 had already fixed.

**What was tried.** Each time: the owner ran `scripts/setup_storage.sh` in Cloud Shell and replaced the secret
("Cinema bucket one-hour token"). In round 7 a background waiter (`save_when_token19.sh`; see 14, "Helper scripts")
probed every 30 s for up to two hours and saved and verified as soon as a token arrived (23:35).

**The fix.** Mitigated by the waiter; then a 12-hour option [OWN-255]. Still recurring at the end.

**Before and after.** Before: Claude stopped and asked for a token when a save failed. After: the save waits in the
background and runs the moment the owner refreshes the token.

**Caught by** the owner only.

**Lesson.** Make saves wait for credentials by themselves. Ask for a token only when a save is actually waiting, and
tell the owner which version the app shows meanwhile.

### OWN-249 · Document every round in Google Cloud; save the earlier rounds; the rule {#own-249}

**Raised** [O154] 16 Dec 16:18 (and [O155] 16:20, [O156] 16:22, [O160] 16:30) · **Area** Records · **Status** fixed (from v16)

**The owner's words**

> “Have you regularly documented your findings in each round and the fix we did and the artifacts to the Google
> Cloud? Otherwise the record will be lost after compatifying.” [O154]

> “Are you able to retrieve and save all the previous rounds of checkpoints, round notes, fix log, verdicts, and new
> clips to Google Cloud as well?” [O155]

> “REMEMBER AS A RULE that for any goal loop, you should be KEEP DETAILED RECORD OF EVERYTHING in every iteration to
> Google Cloud.” [O156]

> “Are you working on retrieving and saving all the previous rounds of checkpoints before 16 - including round notes,
> fix log, verdicts, and clips to Google Cloud as well?” [O160]

**What was wrong.** Clip rounds 1–4 (16 Dec, 12:22–16:27) lived only on the container's RAM disk and the scratchpad:
the round notes, the fix lists, the verdicts and the clips.

**What was tried.** Nothing had been saved since v15 [OWN-246].

**The fix.**
- A round log, `notes/ROUNDS.md` (every verdict per shot and round), and `notes/decisions.md`; a `*.rNpre.*` copy of
  every file before it changes.
- Version 16 with review record v2: every verdict with its evidence, the fix-file backups, the logs, the scripts and
  the conversation record [OWN-250].
- The rule added to the repo's CLAUDE.md (commit `bf2e1e5`, "Standing rule: keep a detailed record of every
  goal-loop iteration in Google Cloud"). Each iteration ends with the round log, the old copies, a new film version
  and a new review version, and `verify --download` on both.
- Every later round saved and verified: v17; v18 + review v3; v19 + review v4; v20 + review v5.

**Before and after.** Before: four rounds of evidence on a RAM disk. After: every round in the bucket. The rule paid
off: by 00:29 on 17 Dec the RAM-disk copies were gone, and the notes had to be pulled back from the bucket.

**Caught by** the owner only. Now the CLAUDE.md rule, loaded into every session in the repo.

**Lesson.** End every loop iteration with a round log, the old copies of changed files and a verified save. Never let
the RAM disk or the scratchpad hold the only copy.

### OWN-250 · Is the conversation lost at compaction? {#own-250}

**Raised** [O157] 16 Dec 16:24 · **Area** Session record · **Status** fixed

**The owner's words**

> “I'm now extracting our conversation into a session log so the record isn't lost with this container. --> Do you
> have access to this? They are lost during compactifying, right?” [O157]

**What was wrong.** Compaction only shortens Claude's working memory; the transcript stays on disk. But it lives in
the container, so it is lost with the container.

**What was tried.** The raw transcript was not saved, because it holds the owner's email address and environment
internals.

**The fix.** `session_log.py` (see 14, "Helper scripts") extracts `session_log.md` (1,345 messages then), the compaction summaries (63) and the
subagent reports (49), with emails and keys removed. Saved with review v2, and made again for review v4 (1,697
messages, 78 summaries, 71 reports).

**Before and after.** Before: the conversation only in the container. After:
`store://experiments/tianmu_retake_review@4/session/`.

**Caught by** the owner only. The CLAUDE.md rule now names the conversation record as part of every save.

**Lesson.** Save a scrubbed conversation record (owner's messages, replies, compaction summaries; no tool output,
addresses or keys) in every saved review version.

### OWN-251 · What are the intermediate full cuts? {#own-251}

**Raised** [O161] 16 Dec 16:30 · **Area** Renders · **Status** fixed going forward

**The owner's words**

> “What is the the intermediate full cuts?” [O161]

**What was wrong.** The whole-film renders edit1–edit5 each overwrote `out/tianmu.mp4`, so only the last survived.

**What was tried.** Claude answered that only the latest is kept, that from now on each round's cut is saved with
`--keep-renders`, and that the latest (edit5) "was saved in v16". That last part was wrong: at 17:03 Claude found that
v16 had skipped its cut [OWN-252].

**The fix.** From v17 each version keeps its own cut, content-named (`tianmu.<hash8>.mp4`).

**Before and after.** Before: one `out/tianmu.mp4`, overwritten by each render; edit1–edit5 lost. After: v17, v18 and
v19 each keep their cut.

**Caught by** the owner only.

**Lesson.** Name every render uniquely and keep it. Never let a cut overwrite the last. Check a claim about what was
saved before making it.

### OWN-252 · No render for each version {#own-252}

**Raised** [O162] 16 Dec 17:00 (follow-up [O163] 17:25) · **Area** Store / web app · **Status** fixed (v17+)

**The owner's words**

> “Why is there no rendering of each version of the film?” [O162]

<!-- media: id=own-252-norender kind=owner-picture file=p65_0dbce20929d0.webp caption="Before: version 16 in the app shows No render of this version yet, so this is its animatic" -->
*Media:* [the owner's picture p65](../../media/owner/p65_0dbce20929d0.webp) — Before: version 16 in the app shows No render of this version yet, so this is its animatic <!-- media-links -->

> “Version 16's cut is missing from the saved film because of a save bug that skipped the 817 MB file --> Does the
> bug also applies to the previous versions as well? I don't see the film rendering on the web app [address
> omitted].” [O163]

**What was wrong.** The save looked for the cut under the bucket id (`out/tianmu_full_gpt-image-2.6.mp4`) instead of
the slug in `film.py` (`out/tianmu.mp4`), and passed over the 817 MB file without a word. So v16 has no cut, and the
app plays its animatic [OWN-052].

**What was tried.** Nothing before the fix. O163's question about earlier versions got "Checking…" at 17:27 and no
full answer until 23:09 [OWN-254].

**The fix.** Commit `530cf1d` ("Save each version's cut: name it after the film's SLUG, not the bucket id"): the
store names the cut by the film's slug, with a new test `test_a_film_saved_under_another_id_keeps_its_cut` (356
tests). The same commit makes the mixer release its buses before the master. v17 saved with its cut
(`tianmu.b6b0e8ee.mp4`, verified byte for byte), then v18 (`tianmu.6adffa40.mp4`) and v19 (`tianmu.10e3df04.mp4`).

**Before and after.** Before: p65, version 16 shows its animatic. After: p87 (19:53), version 17 plays "Render
tianmu.mp4" in the app.

<!-- media: id=own-252-render kind=owner-picture file=p87_91239a75bb1c.webp caption="After: version 17 plays its own cut in the app" -->
*Media:* [the owner's picture p87](../../media/owner/p87_91239a75bb1c.webp) — After: version 17 plays its own cut in the app <!-- media-links -->

**Caught by** the owner only. Now the store test above.

**Lesson.** Test the save on a real film whose id differs from its slug, and have the save list what it saved.

### OWN-253 · Can v16's cut be rebuilt? {#own-253}

**Raised** [O165] 16 Dec 19:22 (follow-up [O166] 19:23) · **Area** Version 16 · **Status** open (owner's call)

**The owner's words**

> “One QQ - For the savings / storage bug for version 16, the clips themselves and all other artifacts are saved,
> right? It's just the full film mp4 has some bugs and is not saved? Is my understanding correct?” [O165]

> “If that's the case, then we can reconstruct the full film?” [O166]

**What was wrong.** The owner was right that only the cut was missing; but v16 also lacked the files the store's
keep-list passed over [OWN-254]. The bigger fault was the delay: the questions waited about 3.8 hours. Claude
answered only at 23:09, after O202, saying it had "never fully answered".

**What was tried.** Nothing until the answer.

**The fix.** Answer: v16's cut can be rebuilt from its own saved clips and mix. It would be v17's picture with an
earlier D02 take and the mix from before the effects were re-synced, so Claude recommended against it. The decision
is the owner's and is still pending (task #88).

**Before and after.** v16: no cut. v17: `tianmu.b6b0e8ee.mp4`.

**Caught by** the owner only.

**Lesson.** Answer a quick mid-turn question in the next message, even during long work, and keep a list of open
questions.

### OWN-254 · Does the bug hit earlier versions too? No film is shown {#own-254}

**Raised** [O202] 16 Dec 22:58 · **Area** Store / web app · **Status** fixed (v19); v16–v18 gaps stay

**The owner's words**

> “The bug also applies to the previous versions as well?! I don't see film rendering?” [O202]

**What was wrong.** Two things.
- Which versions hold a film: v1–v12 key frames only; v13 and v14 three films each; v15 five clips; v16 none (the
  slug bug); v17 and v18 their cuts; v19 then waiting for a token. The films live under
  `renders/experiments/tianmu_full_gpt-image-2.6/out/`, not in the version folders.
- A second gap: the store's keep-list silently passed over files it did not name: `clips/mended.json` and
  `clips/restored.json` (the only record of which clips were mended or restored), `cast/libai.png` (never saved in any
  version), the lip-sync and still-edit handoff folders, `voice/parts/old/`, `stills/imported/` and `clips/*.npy`.
  v16–v18 lack them.

**What was tried.** O163 had asked this at 17:25 and got "Checking…"; the full answer came at 23:09.

**The fix.** Commit `af8d8a1` ("Store: keep the mend and restore notes, the cast's pictures and handoff folders"):
the store keeps them, and `save` now names every file it passes over (37 store tests). v19 (23:37: 269 files,
3,770 MB, cut `tianmu.10e3df04.mp4`) is the first version that holds them. Review record v4 carries copies for the
earlier rounds (`rounds_5_7/work_extras/`) and 34 of the owner's 39 pasted pictures; five showing account details
were left out. "VERIFY: 2 versions, 0 with problems"; v20 and review v5 verified at 23:55.

**Before and after.** Before: v18's save list without those files. After: v19's (`r7_fix/logs/save19.log` in review
v4).

**Caught by** the owner's question. Now `save` names every file it passes over, so a gap shows in the save log.

**Lesson.** A save must report every file it leaves out. When a new kind of record appears, add it to the keep-list
the same day. Silent skips hide data loss for days.

### OWN-255 · Make the storage token last longer {#own-255}

**Raised** [O204] 16 Dec 23:35 · **Area** Bucket token · **Status** closed 17 Dec: one-hour tokens kept, the owner's choice

**The owner's words**

> “How do I increase the retention of the secret so that I don't have to refresh the token too often?” [O204]

**What was wrong.** Google caps an impersonated service-account token at 12 hours
(`gcloud auth print-access-token --lifetime=43200`), and only for an account named in the org policy
`iam.allowServiceAccountCredentialLifetimeExtension`. Key files and HMAC keys cannot be sent as the fixed header the
proxy adds, and would be long-lived secrets.

**What was tried.** Claude weighed key files and HMAC keys and ruled them out (above).

**The fix.** `HOURS=12` in `scripts/setup_storage.sh` (commit `ad9a5ce` on the branch, `aa4f2f4` on main). It asks
for the longer token; if refused, it names only the store's account in that policy on this project; otherwise it
falls back to one hour and shows Google's reason. Tested against a stand-in `gcloud` only. It probably fails for a
project with no organization above it (AI Studio projects usually have none). And a token is needed whenever the
bucket is used (save, pull, show, verify, history: all were refused with 401 while it was dead), not only
while a save is waiting [OWN-247]. On 17 Dec the token the owner refreshed at 00:56 [S3], after Claude asked for
`HOURS=12`, was refused under three hours later, so it is still unconfirmed (15, "Tokens and access").

**Before and after.** Before: one hour, always. After: up to 12 hours where the org policy allows it; unverified on
the real project.

**Diagnosed 17 Dec.** The owner: “It seems that the storage.googleapis.com secret still expires in 1 hour, even after we
tried to set the expiration time to 12 hours in the google cloud shell command. Can you help debug?” Findings: (1)
`main` serves the `HOURS` code, so the owner ran it. (2) gcloud sends the lifetime: in gcloud 570, `--lifetime` sets
`_lifetime` on google-auth's impersonated credentials, which post `"lifetime": "43200s"`. (3) The cause: setting the org
policy takes `orgpolicy.policy.set`. The Organization Policy Administrator role carries it and can be granted only on an
organization, and the Owner role does not carry it (docs.cloud.google.com/iam/docs/roles-permissions/orgpolicy). The
store's project was made by AI Studio under a personal account, so it almost certainly has no organization and can never
give a pass over an hour. The script fell back to one hour as designed, but said so in the middle of its output and
still ended as usual. **Fix to the script:** its line `above the project:` says what is above the project. With nothing
above it, it explains in plain words that HOURS cannot help, and skips the policy step, which would only fail. Its last
lines give the real lifetime and end time from Google's tokeninfo, and repeat beside the token why the pass is shorter
than asked; that also catches a pass Google issues shorter than it accepted. Tested in eight cases against stand-in
gcloud and curl; not yet run on the real project. **Open:** a pass that lasts longer needs either an organization for
the project (Cloud Identity Free needs a domain the owner controls; then 12 hours at most) or a set-once relay in the
project, which would add one long-lived secret.

**Decided 17 Dec.** Offered both, the owner answered: “NVM we'll stick to the 1 hour key”. Neither is built; saves
use one-hour tokens and the waiting saver. Do not propose a longer pass again unless the owner asks.

**Caught by** the owner only.

**Lesson.** Design storage credentials around the platform's maximum lifetime, with a waiter, instead of a long-lived
key.
