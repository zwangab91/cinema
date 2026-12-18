// What the API returns (studio/webapp/desk.py and films.py).

export type Area = 'films' | 'experiments';
export type Verdict = 'keep' | 'fix' | 'retake';

export interface Me {
  role: 'edit' | 'view' | 'read' | null;
  canRead: boolean;
  canEdit: boolean;
  readOnly: string | null;
  signIn: boolean;
  viewPassword: boolean;
  bucket: string | null;
  store?: StoreInfo | null; // where the films are kept, and the bucket's page in the console (missing from an older server)
  vercel: boolean;
  demo?: boolean;
}

export interface VersionRow {
  version: number;
  saved: string | null;
  by: string | null;
  what: string | null;
  note: string | null;
  parent: string | null;
  label: string | null;
  restoredFrom: number | null;
  basedOn: number | null;
  commit: string | null;
  files: number;
  renders: number;
  bytes: number;
  shots: number | null;
  seconds: number | null;
}

export interface Ref {
  area: Area;
  film: string;
  version: number | null;
}

export interface DraftInfo {
  base: number;
  from: number | null;
  saved: string | null;
  what: string | null;
  stale: boolean;
  session?: string | null;
}

export interface LibraryRow {
  area: Area;
  film: string;
  versions: number;
  latest: VersionRow;
  origin: Ref | null;
  locked: boolean;
  draft: DraftInfo | null;
}

export interface Library {
  films: LibraryRow[];
  experiments: LibraryRow[];
  store?: StoreInfo; // missing from an older server
}

/** Where the films are kept (Paperwing's "Cloud Storage / Paperwing"): url is the bucket's page in the console. */
export interface StoreInfo {
  name: string;
  bucket: string | null;
  url: string | null;
}

/** A production's latest version counted for its Library card (GET /api/cards). */
export interface Card {
  title?: { zh: string | null; en: string | null };
  /** the first shot's key frame, as a media link */
  poster?: string | null;
  shots?: number;
  frames?: number;
  clips?: number;
  cast?: number;
  sheets?: number;
  lines?: number;
  cues?: number;
  languages?: string[];
  seconds?: number | null;
  films?: number;
  version?: number;
  saved?: string | null;
  error?: string;
}

export type Cards = Record<Area, Record<string, Card>>;

export interface ExperimentBranch {
  area: 'experiments';
  film: string;
  versions: number;
  from: Ref | null;
  promotedAs: { version: number; from: number }[];
  promoted: number | null;
  latest: VersionRow;
  history: VersionRow[];
}

export interface Versions {
  area: Area;
  film: string;
  latest: number;
  versions: VersionRow[];
  experiments: ExperimentBranch[];
  origin: Ref | null;
  promotedAs: { version: number; from: number }[];
  draft: DraftInfo | null;
  locked: boolean;
}

export interface Media {
  key: string;
  url: string;
  bytes: number;
}

export interface Still extends Media {
  id: string;
  prompt?: string;
  written?: string;
  route?: string;
  cost?: number;
  asked?: string;
  since?: number;
  references?: string[];
  made?: string;
  reused?: string;
}

export interface Take extends Media {
  frame?: string;
  prompt?: string;
  route?: string;
  cost?: number;
  asked?: string;
  version?: number;
}

export interface Clip extends Media {
  prompt?: string;
  written?: string;
  route?: string;
  cost?: number;
  seconds?: number;
  settings?: Record<string, unknown>;
  asked?: string;
  startFrame?: string;
}

export interface Voice extends Media {
  id: string;
  t: number;
  dur: number;
}

export interface Shot {
  id: string;
  act: string;
  start: number;
  dur: number;
  transition?: string | null;
  line: { zh?: string | null; en?: string | null; at?: number | null };
  caption?: string | string[] | null; // a title card's words: [zh, en] from the film, or one string
  camera?: string | null;
  spoken?: boolean | string | null;
  atmosphere: string[];
  ambience: string[];
  effects: string[];
  stills: Still[];
  takes: Take[];
  clip: Clip | null;
  voice: Voice[];
  grade?: Cdl | null; // the grade this version's film was rendered with (production.json grade), if any
  // the shot's prompts as the film writes them (film/shots.json), whether or not this version made the frame or clip
  prompts?: { still?: string; video?: string; reuses?: string };
}

export interface Act {
  id: string;
  zh: string;
  en: string;
  start: number;
  end: number;
  shots: string[];
}

export interface Render extends Media {
  kind: 'video' | 'audio';
  name: string;
}

export interface Mark {
  frame: number;
  where: 'film' | 'clip';
  note: string;
  render?: string;
  draw?: Stroke[]; // a note drawn on the frame
}

/** A stroke drawn on a frame: x, y, x, y, ... each from 0 to 1 across and down the picture. */
export interface Stroke {
  p: number[];
}

export interface ShotEdits {
  note?: string;
  verdict?: Verdict;
  still_prompt?: string;
  video_prompt?: string;
  marks?: Mark[];
  still_pick?: string; // a media object key from the takes index: use this take as the shot's key frame
  clip_pick?: string; // ... as the shot's clip
  grade?: Cdl; // the shot's colour grade (ASC CDL), applied when the film is rebuilt
}

/** An ASC CDL grade: per channel (R, G, B) out = clamp(in * slope + offset) ^ power, then saturation about Rec. 709 luma. */
export interface Cdl {
  slope: [number, number, number];
  offset: [number, number, number];
  power: [number, number, number];
  sat: number;
}

// a line, a cue, a character: a verdict, a note, and the take to use (a media object key from the takes index)
export interface ItemEdits {
  note?: string;
  verdict?: Verdict;
  pick?: string;
}

export interface CueEdits extends ItemEdits {
  gain?: number; // dB, -24..+12
}

export interface CastEdits extends ItemEdits {
  shots?: string[]; // shots to tag with this character's sheet
}

export type AskKind = 'image' | 'video' | 'speech' | 'music' | 'sheet';

// a retake request: run by `python -m studio.webapp apply` (or the Render Queue on a local studio)
export interface Ask {
  id: string; // /^a[0-9a-z]{4,16}$/, made in the page
  kind: AskKind;
  target: string; // shot or key-frame id | line id | cue id | character id
  route: string;
  prompt?: string;
  delivery?: string;
  takes?: number; // 1..4
  note?: string;
  added: string; // ISO time
  done?: number; // the version that ran it (set by the runner)
}

/** The site's record as the server kept it before format 2: read and upgraded (util.upgradeEdits). */
export interface EditsV1 {
  format: 1;
  shots: Record<string, ShotEdits>;
  film: { note?: string };
}

/** The site's record (site/edits.json), format 2: what the pages edit. */
export interface Edits {
  format: 2;
  film: { note?: string };
  shots: Record<string, ShotEdits>;
  voice: Record<string, ItemEdits>;
  cues: Record<string, CueEdits>;
  cast: Record<string, CastEdits>;
  style: { note?: string };
  asks: Ask[];
}

// ---------------------------------------------------------------- the production stages (built from the version's records)
export type RouteKind = 'image' | 'video' | 'speech' | 'music';

export interface RouteInfo {
  id: string;
  kind: RouteKind;
  name: string;
  price: string; // "$0.045 / image"
  estimate: { base: number; perSecond: number; perReference: number } | null;
  local: boolean;
  execution?: string; // 'api' | 'local' | 'agent'
  runnable?: boolean; // the site's runner can send it (an API); local and agent routes are made with the pipeline's own commands
}

export interface VoiceTake extends Media {
  take: string; // "u05_t1" (file stem)
  route?: string;
  wrong?: number;
  of?: number;
  heard?: string;
  rate?: number;
  tempo?: number;
  chosen: boolean; // the take this version's parts were cut from
  from?: string | null; // "experiments/<film>@1" when not this version
  version?: number;
  cost?: number;
  asked?: string;
  delivery?: string;
  voice?: string;
}

export interface VoicePart {
  id: string;
  key: string;
  url: string;
  t: number;
  dur: number;
  shot: string | null;
}

export interface VoiceLine {
  id: string; // "u05" | "eunuch" | ...
  kind: 'poem' | 'dialogue';
  unit?: number;
  speaker: string;
  text: string | null;
  say: string | null;
  en: string | null;
  delivery: string | null;
  parts: VoicePart[];
  takes: VoiceTake[]; // this version's takes (chosen first)
}

export interface CueTake extends Media {
  take: string; // "M3_s1"
  route?: string;
  score?: number;
  hears?: string[];
  feels?: string;
  mood?: number;
  cueFit?: number;
  chinese?: number;
  chosen: boolean;
  from?: string | null;
  version?: number;
  cost?: number;
  asked?: string;
  prompt?: string;
}

export interface Cue {
  id: string;
  t0: number;
  t1: number;
  fin: number;
  fout: number;
  gain: number;
  length: number;
  mood: string | null;
  prompt: string | null;
  bpm: number | null;
  key: string | null;
  takes: CueTake[];
}

export interface Character {
  id: string;
  name: string;
  description: string | null;
  sheet: Still | null; // stills/REF_<id>.png with its prompt/route
  sheets: Take[]; // earlier sheets of this version (stills/old)
  shots: string[]; // shots whose key-frame requests used the sheet
  tagged?: string[]; // shots tagged to use the sheet in this version (production.json cast); edits.cast[id].shots replaces it
  taggedByFilm?: string[]; // of those, the ones the film's own source tags (they cannot be untagged here)
  lines: string[]; // voice lines this character speaks
  voice: string | null; // provider voice, e.g. "Charon"
}

export interface StyleBlock {
  id: string;
  label: string;
  text: string;
  source: 'film' | 'code' | 'note';
  use?: string; // which prompt it is put in, or that no step sends it
  fixed?: boolean; // set by the film's fixes (film/fixes.json), laid over film.py as the studio loads the film
}

export interface RunsInfo {
  local: boolean; // this server runs them (a local studio with a work folder) and you may start one
  cloud?: boolean; // they run on the studio's Cloud Run job (the hosted site, once set up) and you may start one
  // what runs them on this site, whoever asks: null when nothing does (the Queue gives the command to copy instead);
  // missing from an older server
  runner?: 'local' | 'cloud' | null;
  hosted?: boolean; // the hosted site (Vercel): runs are turned on by setting up the Cloud Run job
  command: string;
}

/** One take of a slot, from any version of the film or its related films (GET /api/takes/<area>/<film>). */
export interface TakeRef extends Media {
  slot: string; // "speech:u05" | "music:M3" | "image:B11" | "video:B11" | "image:REF_libai" | "part:5a"
  file: string;
  area: Area;
  film: string;
  version: number;
  route?: string;
  take?: string;
  chosen?: boolean;
  record?: string; // the file's key in that version's record (media/voice/raw/u05_t1.wav)
}

export interface TakesIndex {
  slots: Record<string, TakeRef[]>; // newest version first
}

/** GET/POST /api/run/<area>/<film> on a local studio (the server's shape is read loosely: see work/Queue.tsx). */
export interface RunState {
  state?: string; // 'idle' | 'running' | 'done' | 'failed' ...
  running?: boolean;
  log?: string | string[];
  estimate?: number | { total?: number } | null;
  dryRun?: boolean;
  started?: string | null;
  finished?: string | null;
  exit?: number | null;
  code?: number | null;
  version?: number | null; // the version the run saved (only once it finished and saved)
  from?: number | null; // the version it started from (idle: the one a run would start from)
  pending?: number;
  nothing?: boolean; // nothing was sent, picked, levelled or tagged: no version saved
  label?: string | null;
  skipped?: { ask: string | null; why: string }[]; // asks the runner left out, and why
  notRun?: string[]; // asks for the studio machine's own routes (local or agent)
  failedAt?: string | null; // "studio.voicecheck: exit code 1": what was paid for is saved all the same
  notSaved?: string | null; // why the run's work was not saved (the folder is kept)
  refused?: string | null; // refused before anything was sent
  command?: string;
  error?: string;
  // on Cloud Run
  cloud?: boolean;
  execution?: string; // the job's execution
  url?: string | null; // its page in the Google Cloud console
  phase?: 'queued' | 'running' | 'succeeded' | 'failed' | 'cancelled';
  cancelled?: boolean;
  message?: string | null; // Cloud Run's word on a failure
  budget?: number | null;
  maxBudget?: number; // the most one run on Cloud Run may be given
}

export interface FilmView {
  key: string;
  area: Area;
  film: string;
  version: number;
  latest: number;
  meta: {
    saved: string | null;
    by: string | null;
    what: string | null;
    note: string | null;
    commit: string | null;
    link: string | null;
    session: string | null;
    parent: string | null;
    label: string | null;
    restoredFrom: number | null;
    basedOn: number | null;
    files: number;
    renders: number;
    bytes: number;
  };
  title: { zh: string | null; en: string | null };
  fps: number;
  size: [number, number];
  duration: number;
  acts: Act[];
  shots: Shot[];
  music: { id: string; t0: number; t1: number }[];
  titles: { kind: string; t0: number; t1: number; text: string[] }[];
  renders: Render[];
  notes: { key: string; kind: 'text' | 'image'; url?: string; bytes: number }[];
  records: { key: string; bytes: number }[];
  edits: Edits; // upgraded to format 2 by api.film (an older server sends format 1)
  // the production stages: missing from an older server's view, then [] / null (api.film fills them in)
  voice: VoiceLine[];
  cues: Cue[];
  cast: Character[];
  style: StyleBlock[];
  routes: RouteInfo[];
  runs: RunsInfo | null;
  repoFilm: string | null;
  editing: boolean;
  draft: DraftInfo | null;
  draftGen: string;
  draftElsewhere?: boolean;
  locked: boolean;
}

export interface SaveResult {
  draftGen: string;
  draft: DraftInfo | null;
  latest: number;
  base?: number;
  changed?: boolean;
  warnings?: string[]; // kept all the same: requests the runner will leave out, and why
}

export interface CommitResult {
  version: number;
  latest: number;
  changed: boolean;
  what?: string;
  label?: string;
  draftGen: string | null;
}
