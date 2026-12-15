import { useCallback, useEffect, useState } from 'react';
import type { Area, Edits, Shot, ShotEdits } from './types';

// ---------------------------------------------------------------- routes (in the hash, so any path serves the app)
export type Stage = 'screening' | 'scenes' | 'shot' | 'frames' | 'records';
export type Route =
  | { page: 'library' }
  | { page: 'versions'; area: Area; film: string }
  | { page: 'film'; area: Area; film: string; version: number | null; stage: Stage; shot: string | null; t: number | null };

export function parseRoute(hash: string): Route {
  const [path, query = ''] = hash.replace(/^#\/?/, '').split('?');
  const p = path.split('/').filter(Boolean).map(decodeURIComponent);
  const qs = new URLSearchParams(query);
  const area = (p[1] === 'experiments' ? 'experiments' : 'films') as Area;
  if (p[0] === 'versions' && p[2]) return { page: 'versions', area, film: p[2] };
  if (p[0] === 'film' && p[2]) {
    const v = p[3] && /^\d+$/.test(p[3]) ? Number(p[3]) : null;
    const stage = (['screening', 'scenes', 'shot', 'frames', 'records'].includes(qs.get('stage') || '')
      ? qs.get('stage') : 'screening') as Stage;
    const t = qs.get('t');
    return { page: 'film', area, film: p[2], version: v, stage, shot: qs.get('shot'), t: t ? Number(t) : null };
  }
  return { page: 'library' };
}

export function href(r: Route): string {
  if (r.page === 'library') return '#/';
  if (r.page === 'versions') return `#/versions/${r.area}/${encodeURIComponent(r.film)}`;
  const qs = new URLSearchParams();
  if (r.stage !== 'screening') qs.set('stage', r.stage);
  if (r.shot) qs.set('shot', r.shot);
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

// ---------------------------------------------------------------- edits
export const EMPTY_EDITS: Edits = { format: 1, shots: {}, film: {} };

export function setShot(e: Edits, id: string, patch: Partial<ShotEdits>): Edits {
  const cur = { ...(e.shots[id] || {}), ...patch };
  for (const k of Object.keys(cur) as (keyof ShotEdits)[]) {
    const v = cur[k];
    if (v === undefined || v === '' || (Array.isArray(v) && !v.length)) delete cur[k];
  }
  const shots = { ...e.shots };
  if (Object.keys(cur).length) shots[id] = cur;
  else delete shots[id];
  return { ...e, shots };
}

export const VERDICT_STYLE: Record<string, { label: string; dot: string; chip: string }> = {
  keep: { label: 'Keep', dot: 'bg-leaf', chip: 'bg-leaf/10 text-leaf border-leaf/30' },
  fix: { label: 'Fix', dot: 'bg-amber', chip: 'bg-amber/10 text-amber border-amber/30' },
  retake: { label: 'Retake', dot: 'bg-cinnabar', chip: 'bg-cinnabar/10 text-cinnabar border-cinnabar/30' },
};

export function cx(...xs: (string | false | null | undefined)[]): string {
  return xs.filter(Boolean).join(' ');
}
