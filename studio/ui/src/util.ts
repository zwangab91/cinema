import { useCallback, useEffect, useState } from 'react';
import type { Area, Ask, AskKind, Card, Cue, Edits, EditsV1, FilmView, ItemEdits, RouteInfo, Shot, ShotEdits } from './types';

// ---------------------------------------------------------------- routes (in the hash, so any path serves the app)
// The pipeline's steps (work/stages.tsx): 01 Story 'story' (tabs: the storyboard; 'script' the screenplay and
// breakdown); 02 Cast & Look 'cast'; 03 Key frames 'frames'; 04 Clips 'clips'; 05 Sound 'sound' (tabs 'voice',
// 'score', 'subtitles'); 06 Watch 'screening' (tab 'reel', the scene reel). Then Queue 'queue' (also 'runs'), Files
// 'files' and one shot's page, 'shot'. Earlier ids still open their place: 'shots' and 'scenes' (Story), 'status'
// (the scene reel), 'records' (Files).
export type Stage =
  | 'story' | 'script' | 'cast' | 'frames' | 'clips' | 'sound' | 'voice' | 'score' | 'subtitles' | 'screening' | 'reel'
  | 'queue' | 'runs' | 'files' | 'shot' | 'shots' | 'scenes' | 'status' | 'records';
export const STAGE_IDS: Stage[] = [
  'story', 'script', 'cast', 'frames', 'clips', 'sound', 'voice', 'score', 'subtitles', 'screening', 'reel', 'queue', 'runs',
  'files', 'shot', 'shots', 'scenes', 'status', 'records',
];
export type Route =
  | { page: 'library' }
  | { page: 'versions'; area: Area; film: string }
  | {
      page: 'film'; area: Area; film: string; version: number | null; stage: Stage; shot: string | null; t: number | null;
      item?: string | null; // a line, cue or character the stage opens on (?item=u05)
    };

export function parseRoute(hash: string): Route {
  const [path, query = ''] = hash.replace(/^#\/?/, '').split('?');
  const p = path.split('/').filter(Boolean).map(decodeURIComponent);
  const qs = new URLSearchParams(query);
  const area = (p[1] === 'experiments' ? 'experiments' : 'films') as Area;
  if (p[0] === 'versions' && p[2]) return { page: 'versions', area, film: p[2] };
  if (p[0] === 'film' && p[2]) {
    const v = p[3] && /^\d+$/.test(p[3]) ? Number(p[3]) : null;
    const stage = (STAGE_IDS.includes(qs.get('stage') as Stage) ? qs.get('stage') : 'screening') as Stage;
    const t = qs.get('t');
    return { page: 'film', area, film: p[2], version: v, stage, shot: qs.get('shot'), t: t ? Number(t) : null, item: qs.get('item') };
  }
  return { page: 'library' };
}

export function href(r: Route): string {
  if (r.page === 'library') return '#/';
  if (r.page === 'versions') return `#/versions/${r.area}/${encodeURIComponent(r.film)}`;
  const qs = new URLSearchParams();
  if (r.stage !== 'screening') qs.set('stage', r.stage);
  if (r.shot) qs.set('shot', r.shot);
  if (r.item) qs.set('item', r.item);
  if (r.t != null) qs.set('t', r.t.toFixed(3));
  const s = qs.toString();
  return `#/film/${r.area}/${encodeURIComponent(r.film)}${r.version ? `/${r.version}` : ''}${s ? `?${s}` : ''}`;
}

export function useRoute(): [Route, (r: Route, replace?: boolean) => void] {
  const [route, setRoute] = useState(() => parseRoute(location.hash));
  useEffect(() => {
    const on = () => setRoute(parseRoute(location.hash));
    window.addEventListener('hashchange', on);
    return () => window.removeEventListener('hashchange', on);
  }, []);
  const go = useCallback((r: Route, replace = false) => {
    const h = href(r);
    if (replace) history.replaceState(null, '', h);
    else history.pushState(null, '', h);
    setRoute(parseRoute(h));
  }, []);
  return [route, go];
}

// ---------------------------------------------------------------- formatting
export function timecode(t: number, fps: number): string {
  const f = Math.max(0, Math.floor(t * fps + 1e-6));
  const s = Math.floor(f / fps);
  const ff = f % fps;
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}:${String(ff).padStart(2, '0')}`;
}

export function clock(t: number): string {
  const s = Math.max(0, t);
  return `${Math.floor(s / 60)}:${(s % 60).toFixed(1).padStart(4, '0')}`;
}

export function bytes(n: number): string {
  if (!n) return '0 B';
  const u = ['B', 'KB', 'MB', 'GB'];
  const i = Math.min(u.length - 1, Math.floor(Math.log10(n) / 3));
  return `${(n / 1000 ** i).toFixed(i ? 1 : 0)} ${u[i]}`;
}

export function when(iso: string | null | undefined): string {
  if (!iso) return '';
  const d = new Date(iso);
  if (Number.isNaN(+d)) return iso;
  const ago = (Date.now() - +d) / 1000;
  if (ago < 60) return 'just now';
  if (ago < 3600) return `${Math.floor(ago / 60)} min ago`;
  if (ago < 86400) return `${Math.floor(ago / 3600)} h ago`;
  return d.toLocaleString(undefined, { year: 'numeric', month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' });
}

export function usd(n: number | undefined | null): string {
  return n == null ? '' : `$${n < 0.1 ? n.toFixed(3) : n.toFixed(2)}`;
}

// ---------------------------------------------------------------- the film's shots in time
export function shotAt(shots: Shot[], t: number): Shot | undefined {
  let lo = 0;
  let hi = shots.length - 1;
  let best: Shot | undefined;
  while (lo <= hi) {
    const mid = (lo + hi) >> 1;
    if (shots[mid].start <= t + 1e-6) {
      best = shots[mid];
      lo = mid + 1;
    } else hi = mid - 1;
  }
  return best;
}

// ---------------------------------------------------------------- edits (site/edits.json, format 2)
export const EMPTY_EDITS: Edits = { format: 2, film: {}, shots: {}, voice: {}, cues: {}, cast: {}, style: {}, asks: [] };

const obj = <T>(x: unknown): Record<string, T> => (x && typeof x === 'object' && !Array.isArray(x) ? (x as Record<string, T>) : {});

/** Any kept record (format 1 from an older server or draft, or format 2) as format 2, with every section present. */
export function upgradeEdits(e: Edits | EditsV1 | null | undefined): Edits {
  const x = (e || {}) as Partial<Edits>;
  return {
    format: 2,
    film: obj<string>(x.film),
    shots: obj<ShotEdits>(x.shots),
    voice: obj<ItemEdits>(x.voice),
    cues: obj(x.cues),
    cast: obj(x.cast),
    style: obj<string>(x.style),
    asks: Array.isArray(x.asks) ? x.asks.filter((a) => a && typeof a.id === 'string') : [],
  };
}

// keep: list fields where an empty list is meant (a character's shot tags: none at all)
const prune = <T extends object>(cur: T, keep: string[] = []): T => {
  for (const k of Object.keys(cur) as (keyof T)[]) {
    const v = cur[k];
    if (v === undefined || v === '' || (Array.isArray(v) && !v.length && !keep.includes(k as string))) delete cur[k];
  }
  return cur;
};

export function setShot(e: Edits, id: string, patch: Partial<ShotEdits>): Edits {
  const cur = prune({ ...(e.shots[id] || {}), ...patch });
  const shots = { ...e.shots };
  if (Object.keys(cur).length) shots[id] = cur;
  else delete shots[id];
  return { ...e, shots };
}

/** The same for a line (voice), a cue (cues) or a character (cast). */
export function setItem<S extends 'voice' | 'cues' | 'cast'>(e: Edits, section: S, id: string, patch: Partial<Edits[S][string]>): Edits {
  const cur = prune({ ...(e[section][id] || {}), ...patch } as Edits[S][string], section === 'cast' ? ['shots'] : []);
  const sec = { ...e[section] } as Edits[S];
  if (Object.keys(cur).length) (sec as Record<string, unknown>)[id] = cur;
  else delete (sec as Record<string, unknown>)[id];
  return { ...e, [section]: sec };
}

export function newAskId(): string {
  const r = new Uint8Array(8);
  crypto.getRandomValues(r);
  return 'a' + Array.from(r, (b) => (b % 36).toString(36)).join('');
}

export function putAsk(e: Edits, a: Ask): Edits {
  const i = e.asks.findIndex((x) => x.id === a.id);
  const asks = e.asks.slice();
  if (i >= 0) asks[i] = a;
  else asks.push(a);
  return { ...e, asks };
}

export const dropAsk = (e: Edits, id: string): Edits => ({ ...e, asks: e.asks.filter((x) => x.id !== id) });

/** How many picks (takes to use, levels, shot tags) the record holds. */
export function countPicks(e: Edits): number {
  let n = 0;
  for (const s of Object.values(e.shots)) n += (s.still_pick ? 1 : 0) + (s.clip_pick ? 1 : 0) + (s.grade ? 1 : 0);
  for (const s of Object.values(e.voice)) n += s.pick ? 1 : 0;
  for (const s of Object.values(e.cues)) n += (s.pick ? 1 : 0) + (s.gain != null ? 1 : 0);
  for (const s of Object.values(e.cast)) n += (s.pick ? 1 : 0) + (s.shots ? 1 : 0);
  return n;
}

// ---------------------------------------------------------------- estimates (the page's guess; the runner re-checks)
/** The route an ask goes to: a sheet is an image. */
export const routeKind = (k: AskKind) => (k === 'sheet' ? 'image' : k);

export function estimate(r: RouteInfo | undefined, seconds: number, references: number, takes = 1): number | null {
  if (!r?.estimate) return null;
  const e = r.estimate;
  return Math.max(0, (e.base || 0) + (e.perSecond || 0) * seconds + (e.perReference || 0) * references) * Math.max(1, takes);
}

/** What an ask's estimate is worked out from: seconds (a clip's length, a cue's, a line's) and references (sheets). */
export function askBasis(view: FilmView, a: Pick<Ask, 'kind' | 'target'>): { seconds: number; references: number } {
  if (a.kind === 'video') {
    const s = view.shots.find((x) => x.id === a.target);
    return { seconds: s?.clip?.seconds ?? s?.dur ?? 0, references: 0 };
  }
  if (a.kind === 'music') {
    const c: Cue | undefined = view.cues.find((x) => x.id === a.target);
    return { seconds: c ? c.length || c.t1 - c.t0 : 0, references: 0 };
  }
  if (a.kind === 'speech') return { seconds: lineSeconds(view, a.target), references: 0 };
  if (a.kind === 'image') {
    const still = view.shots.flatMap((s) => s.stills).find((x) => x.id === a.target)
      || view.shots.find((s) => s.id === a.target)?.stills[0];
    return { seconds: 0, references: still?.references?.length || 0 };
  }
  return { seconds: 0, references: 0 };
}

/** About how long a line is when said: its parts, else ~4 characters a second. */
export function lineSeconds(view: FilmView, id: string): number {
  const l = view.voice.find((x) => x.id === id);
  if (!l) return 0;
  const parts = l.parts.reduce((n, p) => n + (p.dur || 0), 0);
  if (parts) return parts;
  return Math.max(1, (l.say || l.text || l.en || '').replace(/\s/g, '').length / 4);
}

export function askEstimate(view: FilmView, a: Ask): number | null {
  const r = view.routes.find((x) => x.id === a.route && x.kind === routeKind(a.kind));
  const b = askBasis(view, a);
  return estimate(r, b.seconds, b.references, a.takes || 1);
}

// ---------------------------------------------------------------- the view, as the pages read it
/** An older server's view has none of the production stages: they read as empty, the edits as format 2. */
export function normalizeView(v: FilmView): FilmView {
  const arr = <T>(x: T[] | null | undefined): T[] => (Array.isArray(x) ? x : []);
  return {
    ...v,
    edits: upgradeEdits(v.edits),
    voice: arr(v.voice).map((l) => ({ ...l, parts: arr(l.parts), takes: arr(l.takes) })),
    cues: arr(v.cues).map((c) => ({ ...c, takes: arr(c.takes) })),
    cast: arr(v.cast).map((c) => ({ ...c, sheet: c.sheet || null, sheets: arr(c.sheets), shots: arr(c.shots), lines: arr(c.lines) })),
    style: arr(v.style),
    routes: arr(v.routes),
    runs: v.runs && typeof v.runs === 'object' ? v.runs : null,
  };
}

/** "media/stills/old/B11_2.png" -> "B11_2.png" */
export const baseName = (key: string) => key.split('/').pop() || key;

export const VERDICT_STYLE: Record<string, { label: string; dot: string; chip: string }> = {
  keep: { label: 'Keep', dot: 'bg-leaf', chip: 'bg-leaf/10 text-leaf border-leaf/30' },
  fix: { label: 'Fix', dot: 'bg-amber', chip: 'bg-amber/10 text-amber border-amber/30' },
  retake: { label: 'Retake', dot: 'bg-cinnabar', chip: 'bg-cinnabar/10 text-cinnabar border-cinnabar/30' },
};

export function cx(...xs: (string | false | null | undefined)[]): string {
  return xs.filter(Boolean).join(' ');
}

// ---------------------------------------------------------------- the Library's card (as studio/webapp/desk.card counts it)
export function cardOf(v: FilmView): Card {
  return {
    title: v.title, shots: v.shots.length, poster: v.shots.find((s) => s.stills.length)?.stills[0].url ?? null,
    frames: v.shots.filter((s) => s.stills.length).length,
    clips: v.shots.filter((s) => s.clip).length, cast: v.cast.length, sheets: v.cast.filter((c) => c.sheet).length,
    lines: v.voice.length, cues: v.cues.length,
    languages: [['ZH', 'zh'], ['EN', 'en']].filter(([, k]) => v.shots.some((s) => s.line[k as 'zh' | 'en'])).map(([n]) => n),
    seconds: v.duration || null, films: v.renders.filter((r) => r.kind === 'video').length,
  };
}

/** "Dec 15, 03:37 PM" (Paperwing's card and panel), the date left out when it is today's. */
export function stamp(iso: string | null | undefined, always = false): string {
  if (!iso) return '';
  const d = new Date(iso);
  if (Number.isNaN(+d)) return iso;
  const time = d.toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit' });
  const today = new Date().toDateString() === d.toDateString();
  return today && !always ? time : `${d.toLocaleDateString('en-US', { month: 'short', day: 'numeric' })}, ${time}`;
}
