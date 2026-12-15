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
}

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
  caption?: string | null;
  camera?: string | null;
  spoken?: boolean | string | null;
  atmosphere: string[];
  ambience: string[];
  effects: string[];
  stills: Still[];
  takes: Take[];
  clip: Clip | null;
  voice: Voice[];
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
}

export interface ShotEdits {
  note?: string;
  verdict?: Verdict;
  still_prompt?: string;
  video_prompt?: string;
  marks?: Mark[];
}

export interface Edits {
  format: 1;
  shots: Record<string, ShotEdits>;
  film: { note?: string };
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
  edits: Edits;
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
}

export interface CommitResult {
  version: number;
  latest: number;
  changed: boolean;
  what?: string;
  label?: string;
  draftGen: string | null;
}
