// The preview build (VITE_DEMO=1): the same pages over a static copy of some versions (data/demo.json, the film views
// in data/v/, the records in data/r/, small media in media/), with the checkpoints played out in this browser: drafts,
// Save Version, Continue from, Restore and Lock are kept in localStorage, never sent anywhere. The real site does the
// same on the bucket (studio/webapp/desk.py).
import { ApiError } from './api';
import type { Backend } from './api';
import type { Area, DraftInfo, Edits, FilmView, Library, LibraryRow, Me, VersionRow, Versions } from './types';

interface DemoFilm {
  area: Area;
  film: string;
  origin: LibraryRow['origin'];
  history: VersionRow[];
  versions: Record<string, { view: string; records: Record<string, string> }>;
}
interface Made {
  row: VersionRow;
  source: number;
  edits: Edits | null;
}
interface DemoDraft extends DraftInfo {
  edits: Edits;
  gen: number;
}
interface State {
  made: Record<string, Made[]>;
  drafts: Record<string, DemoDraft | null>;
  locks: Record<string, boolean>;
  gen: number;
}

const KEY = 'cinema-studio-demo-v1';
const VERDICTS = ['keep', 'fix', 'retake'];

function load(): State {
  try {
    const s = JSON.parse(localStorage.getItem(KEY) || '');
    if (s && s.made) return s;
  } catch { /* a fresh start */ }
  return { made: {}, drafts: {}, locks: {}, gen: 1 };
}

function clean(e: Edits | null | undefined): Edits {
  const out: Edits = { format: 1, shots: {}, film: {} };
  if (!e) return out;
  if (e.film?.note?.trim()) out.film.note = e.film.note;
  for (const [id, s] of Object.entries(e.shots || {})) {
    const o: Record<string, unknown> = {};
    for (const k of ['note', 'still_prompt', 'video_prompt'] as const) if (s[k]?.trim()) o[k] = s[k];
    if (s.verdict && VERDICTS.includes(s.verdict)) o.verdict = s.verdict;
    if (s.marks?.length) o.marks = [...s.marks].sort((a, b) => (a.where === b.where ? a.frame - b.frame : a.where < b.where ? -1 : 1));
    if (Object.keys(o).length) out.shots[id] = o;
  }
  return out;
}

function changes(a: Edits, b: Edits): string {
  const kinds: Record<string, string[]> = { note: [], verdict: [], prompt: [], marks: [] };
  const ids = [...new Set([...Object.keys(a.shots), ...Object.keys(b.shots)])].sort();
  for (const id of ids) {
    const x = a.shots[id] || {};
    const y = b.shots[id] || {};
    if (x.note !== y.note) kinds.note.push(id);
    if (x.verdict !== y.verdict) kinds.verdict.push(`${id} (${y.verdict || 'cleared'})`);
    if (x.still_prompt !== y.still_prompt || x.video_prompt !== y.video_prompt) kinds.prompt.push(id);
    if (JSON.stringify(x.marks || []) !== JSON.stringify(y.marks || [])) kinds.marks.push(id);
  }
  const list = (xs: string[]) => xs.slice(0, 6).join(', ') + (xs.length > 6 ? ` and ${xs.length - 6} more` : '');
  const parts: string[] = [];
  if (kinds.note.length) parts.push(`note on ${list(kinds.note)}`);
  if (kinds.verdict.length) parts.push(`verdict on ${list(kinds.verdict)}`);
  if (kinds.prompt.length) parts.push(`proposed prompt for ${list(kinds.prompt)}`);
  if (kinds.marks.length) parts.push(`frame marks on ${list(kinds.marks)}`);
  if ((a.film.note || '') !== (b.film.note || '')) parts.push('a note on the film');
  return parts.join(' · ');
}

const now = () => new Date().toISOString().replace(/\.\d+Z$/, 'Z');
const fail = (status: number, error: string, more: Record<string, unknown> = {}): never => {
  throw new ApiError(status, { error, ...more });
};

export async function demoBackend(): Promise<Backend> {
  const data: { films: DemoFilm[]; note?: string } = await (await fetch('data/demo.json')).json();
  let st = load();
  const save = () => localStorage.setItem(KEY, JSON.stringify(st));
  const cache = new Map<string, Promise<FilmView>>();
  const film = (area: string, name: string) => data.films.find((f) => f.area === area && f.film === name) || fail(404, `${area}/${name}: not in this preview`);
  const key = (f: DemoFilm) => `${f.area}/${f.film}`;
  const rows = (f: DemoFilm): VersionRow[] => [...f.history, ...(st.made[key(f)] || []).map((m) => m.row)];
  const latest = (f: DemoFilm) => Math.max(...rows(f).map((r) => r.version));
  const made = (f: DemoFilm, n: number) => (st.made[key(f)] || []).find((m) => m.row.version === n);
  const original = (f: DemoFilm, n: number): Promise<FilmView> => {
    const k = `${key(f)}@${n}`;
    if (!cache.has(k)) cache.set(k, fetch(f.versions[n].view).then((r) => r.json()));
    return cache.get(k)!.then((v) => structuredClone(v));
  };
  const viewOf = async (f: DemoFilm, n: number): Promise<FilmView> => {
    const m = made(f, n);
    if (!m) {
      if (!f.versions[n]) fail(404, `version ${n} is not in this preview`);
      return original(f, n);
    }
    const v = await viewOf(f, m.source);
    if (m.edits) v.edits = clean(m.edits);
    v.version = n;
    v.meta = { ...v.meta, saved: m.row.saved, by: m.row.by, what: m.row.what, label: m.row.label, parent: m.row.parent,
      restoredFrom: m.row.restoredFrom, basedOn: m.row.basedOn, note: null };
    return v;
  };
  const sourceOf = (f: DemoFilm, n: number): number => made(f, n)?.source ?? n;
  const draftInfo = (f: DemoFilm): DraftInfo | null => {
    const d = st.drafts[key(f)];
    return d ? { base: d.base, from: d.from, saved: d.saved, what: d.what, stale: d.base !== latest(f) } : null;
  };
  const gen = (f: DemoFilm) => String(st.drafts[key(f)]?.gen || 0);
  const checkGen = (f: DemoFilm, g: unknown) => {
    if (g != null && String(g) !== gen(f))
      fail(409, "This film's unsaved changes were changed in another window; reload to see them.", { conflict: true });
  };
  const newVersion = (f: DemoFilm, source: number, edits: Edits | null, what: string, extra: Partial<VersionRow>) => {
    if (st.locks[key(f)]) fail(409, `${key(f)} is locked as Golden Master: unlock it on its Versions page first.`, { locked: true });
    const n = latest(f) + 1;
    const base = rows(f).find((r) => r.version === source)!;
    const row: VersionRow = { ...base, version: n, saved: now(), by: 'you (preview)', what, note: null,
      parent: `${key(f)}@${n - 1}`, label: null, restoredFrom: null, basedOn: null, commit: null, ...extra };
    (st.made[key(f)] ||= []).push({ row, source: sourceOf(f, source), edits });
    return n;
  };

  const get = async (path: string): Promise<unknown> => {
    const [p, query = ''] = path.split('?');
    const parts = p.split('/').map(decodeURIComponent);
    const qs = new URLSearchParams(query);
    const v = qs.get('version') ? Number(qs.get('version')) : null;
    if (parts[0] === 'me')
      return { role: 'edit', canRead: true, canEdit: true, readOnly: null, signIn: false, viewPassword: false, bucket: null,
        vercel: false, demo: true } satisfies Me;
    if (parts[0] === 'library') {
      const lib: Library = { films: [], experiments: [] };
      for (const f of data.films) {
        const r = rows(f);
        lib[f.area].push({ area: f.area, film: f.film, versions: r.length, latest: r[r.length - 1], origin: f.origin,
          locked: !!st.locks[key(f)], draft: draftInfo(f) });
      }
      return lib;
    }
    const f = film(parts[1], parts[2]);
    if (parts[0] === 'versions')
      return { area: f.area, film: f.film, latest: latest(f), versions: rows(f).slice().reverse(), experiments: [],
        origin: f.origin, promotedAs: [], draft: draftInfo(f), locked: !!st.locks[key(f)] } satisfies Versions;
    if (parts[0] === 'film') {
      const L = latest(f);
      const d = st.drafts[key(f)];
      if (v != null && (v < 1 || v > L)) fail(404, `${key(f)} has versions up to ${L}`);
      if (v == null || (v === L && !d)) {
        const view = await viewOf(f, d ? d.from || d.base : L);
        if (d) view.edits = clean(d.edits);
        return { ...view, latest: L, editing: true, draft: draftInfo(f), draftGen: gen(f), locked: !!st.locks[key(f)] };
      }
      const view = await viewOf(f, v);
      return { ...view, latest: L, editing: false, draft: null, draftGen: gen(f), draftElsewhere: !!d, locked: !!st.locks[key(f)] };
    }
    return fail(404, 'not found');
  };

  const post = async (path: string, body: Record<string, unknown>): Promise<unknown> => {
    const [act, area, name] = path.split('/').map(decodeURIComponent);
    const f = film(area, name);
    const k = key(f);
    const L = latest(f);
    const d = st.drafts[k];
    const done = (r: unknown) => {
      save();
      return r;
    };
    if (act === 'save') {
      checkGen(f, body.draftGen);
      const base = d ? d.base : typeof body.base === 'number' && body.base >= 1 && body.base <= L ? body.base : L;
      const from = d?.from ?? null;
      const edits = clean(body.edits as Edits);
      const ref = clean((await viewOf(f, from || base)).edits);
      let what = changes(ref, edits);
      if (!what && !from) {
        st.drafts[k] = null;
        return done({ draftGen: gen(f), draft: null, latest: L, changed: false });
      }
      if (from) what = `from version ${from}${what ? `; ${what}` : ''}`;
      st.drafts[k] = { base, from, saved: now(), what, stale: base !== L, edits, gen: ++st.gen };
      return done({ draftGen: gen(f), draft: draftInfo(f), latest: L, changed: true });
    }
    if (act === 'commit') {
      checkGen(f, body.draftGen);
      if (!d) return { version: L, latest: L, changed: false, draftGen: gen(f) };
      if (d.base !== L && !body.force && !body.rebase)
        fail(409, `These notes started from version ${d.base}, and version ${L} was saved since.`, { stale: true, base: d.base, latest: L });
      const source = d.from || (body.rebase ? L : d.base);
      const content = await viewOf(f, source);
      let what = changes(clean(content.edits), clean(d.edits)) || 'notes from the studio site';
      const extra: Partial<VersionRow> = { label: String(body.label || '').trim().slice(0, 120) || null };
      if (d.from) {
        extra.restoredFrom = d.from;
        what = `from version ${d.from}${what !== 'notes from the studio site' ? `; ${what}` : ''}`;
      } else if (source !== L) {
        extra.basedOn = source;
        what = `on version ${source}: ${what}`;
      }
      const n = newVersion(f, source, d.edits, what, extra);
      st.drafts[k] = null;
      return done({ version: n, latest: n, changed: true, what, label: extra.label, draftGen: gen(f) });
    }
    if (act === 'discard') {
      checkGen(f, body.draftGen);
      st.drafts[k] = null;
      return done({ draftGen: gen(f), draft: null, latest: L });
    }
    if (act === 'continue') {
      const n = Number(body.version);
      if (!(n >= 1 && n <= L)) fail(400, `version must be 1 to ${L}`);
      if (d && !body.replace) fail(409, `This film has unsaved changes (${d.what}); continuing from version ${n} replaces them.`, { draftOpen: true });
      if (n === L) {
        st.drafts[k] = null;
        return done({ draftGen: gen(f), draft: null, latest: L });
      }
      const edits = clean((await viewOf(f, n)).edits);
      st.drafts[k] = { base: L, from: n, saved: now(), what: `from version ${n}`, stale: false, edits, gen: ++st.gen };
      return done({ draftGen: gen(f), draft: draftInfo(f), latest: L });
    }
    if (act === 'rebase') {
      checkGen(f, body.draftGen);
      if (d) st.drafts[k] = { ...d, base: L, saved: now(), gen: ++st.gen };
      return done({ draftGen: gen(f), draft: draftInfo(f), latest: L });
    }
    if (act === 'restore') {
      const n = Number(body.version);
      if (!(n >= 1 && n < L)) fail(400, `version ${n} cannot be restored`);
      const m = made(f, n);
      const v = newVersion(f, n, m ? m.edits : null, `restored version ${n}`, { restoredFrom: n });
      return done({ version: v, latest: v, changed: true, draftGen: gen(f) });
    }
    if (act === 'lock') {
      st.locks[k] = !!body.locked;
      return done({ locked: st.locks[k] });
    }
    if (act === 'promote') return fail(400, 'This preview holds no film to promote an experiment into.');
    return fail(404, 'not found');
  };

  // a fresh copy of the preview's own data (and nothing kept) when the data changes
  const stamp = JSON.stringify(data.films.map((f) => [key(f), f.history.length]));
  if (localStorage.getItem(`${KEY}:stamp`) !== stamp) {
    st = { made: {}, drafts: {}, locks: {}, gen: 1 };
    localStorage.setItem(`${KEY}:stamp`, stamp);
    save();
  }

  return {
    get: (path) => get(path) as Promise<never>,
    post: (path, body) => post(path, (body || {}) as Record<string, unknown>) as Promise<never>,
    async text(path) {
      const [p, query = ''] = path.split('?');
      const parts = p.split('/').map(decodeURIComponent);
      const qs = new URLSearchParams(query);
      const f = film(parts[1], parts[2]);
      const v = qs.get('version') ? Number(qs.get('version')) : latest(f);
      const src = f.versions[sourceOf(f, v)];
      const k = qs.get('key') || '';
      if (k === 'site/edits.json') return JSON.stringify((await viewOf(f, v)).edits, null, 1);
      const rel = src?.records[k];
      if (!rel) fail(404, `no record ${k} in this preview`);
      return (await fetch(rel!)).text();
    },
    media: (url) => url,
  };
}
