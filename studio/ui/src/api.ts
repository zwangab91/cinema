// The API (studio/webapp/hosted.py), or, in the demo build, the same calls answered in the browser (demo.ts).
import type { Area, CommitResult, Edits, FilmView, Library, Me, RunState, SaveResult, TakesIndex, Versions } from './types';
import { normalizeView } from './util';

export class ApiError extends Error {
  status: number;
  body: Record<string, unknown>;
  constructor(status: number, body: Record<string, unknown>) {
    super(String(body.error || `request failed (${status})`));
    this.status = status;
    this.body = body;
  }
}

/** A 501 from the run endpoints: runs are not made here; the body names the command to run instead. */
export const notHere = (e: unknown): string | null =>
  e instanceof ApiError && e.status === 501 ? String(e.body.command || '') : null;

export interface Backend {
  get<T>(path: string): Promise<T>;
  post<T>(path: string, body: unknown): Promise<T>;
  text(path: string): Promise<string>;
  media(url: string): string;
}

const http: Backend = {
  async get<T>(path: string): Promise<T> {
    const r = await fetch(`/api/${path}`, { credentials: 'same-origin', headers: { Accept: 'application/json' } });
    const b = await r.json().catch(() => ({}));
    if (!r.ok) throw new ApiError(r.status, b);
    return b as T;
  },
  async post<T>(path: string, body: unknown): Promise<T> {
    const r = await fetch(`/api/${path}`, {
      method: 'POST',
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify(body ?? {}),
    });
    const b = await r.json().catch(() => ({}));
    if (!r.ok) throw new ApiError(r.status, b);
    return b as T;
  },
  async text(path: string): Promise<string> {
    const r = await fetch(`/api/${path}`, { credentials: 'same-origin' });
    if (!r.ok) throw new ApiError(r.status, await r.json().catch(() => ({})));
    return r.text();
  },
  media: (url) => url,
};

let backend: Backend = http;
export function setBackend(b: Backend) {
  backend = b;
}
export const media = (url: string) => backend.media(url);

const q = (v: number | null | undefined) => (v ? `?version=${v}` : '');
const id = (area: Area, film: string) => `${area}/${encodeURIComponent(film)}`;

export const SESSION = Math.random().toString(36).slice(2, 12);

export const api = {
  me: () => backend.get<Me>('me'),
  library: () => backend.get<Library>('library'),
  versions: (area: Area, film: string) => backend.get<Versions>(`versions/${id(area, film)}`),
  // the view as the pages read it: the production stages present (empty from an older server), the edits as format 2
  film: (area: Area, film: string, version?: number | null) =>
    backend.get<FilmView>(`film/${id(area, film)}${q(version)}`).then(normalizeView),
  // every take of every slot across the film's versions and related films
  takes: (area: Area, film: string) => backend.get<TakesIndex>(`takes/${id(area, film)}`),
  // the Render Queue on a local studio (python -m studio.webapp --edit --work DIR) or the hosted site's Cloud Run job;
  // elsewhere 501 with { command }
  runStatus: (area: Area, film: string) => backend.get<RunState>(`run/${id(area, film)}`),
  runStart: (area: Area, film: string, body: { budget: number | null; dryRun: boolean; dependents?: boolean }) =>
    backend.post<RunState>(`run/${id(area, film)}`, body),
  runStop: (area: Area, film: string) => backend.post<RunState>(`run/${id(area, film)}`, { cancel: true }),
  record: (area: Area, film: string, key: string, version?: number | null) =>
    backend.text(`record/${id(area, film)}?key=${encodeURIComponent(key)}${version ? `&version=${version}` : ''}`),
  login: (password: string) => backend.post<{ ok: boolean; me: Me }>('login', { password }),
  logout: () => backend.post<{ ok: boolean }>('logout', {}),
  save: (area: Area, film: string, edits: Edits, draftGen: string, base: number) =>
    backend.post<SaveResult>(`save/${id(area, film)}`, { edits, draftGen, base, session: SESSION }),
  commit: (area: Area, film: string, body: { label?: string; draftGen: string; force?: boolean; rebase?: boolean }) =>
    backend.post<CommitResult>(`commit/${id(area, film)}`, body),
  discard: (area: Area, film: string, draftGen: string) => backend.post<SaveResult>(`discard/${id(area, film)}`, { draftGen }),
  continueFrom: (area: Area, film: string, version: number, replace = false) =>
    backend.post<SaveResult>(`continue/${id(area, film)}`, { version, replace, session: SESSION }),
  rebase: (area: Area, film: string, draftGen: string) => backend.post<SaveResult>(`rebase/${id(area, film)}`, { draftGen }),
  restore: (area: Area, film: string, version: number, label?: string) =>
    backend.post<CommitResult>(`restore/${id(area, film)}`, { version, label, session: SESSION }),
  promote: (film: string, body: { version?: number; target?: string; label?: string } = {}) =>
    backend.post<{ area: Area; film: string; version: number }>(`promote/experiments/${encodeURIComponent(film)}`, body),
  lock: (area: Area, film: string, locked: boolean) => backend.post<{ locked: boolean }>(`lock/${id(area, film)}`, { locked }),
};
