// The takes index (GET /api/takes/<area>/<film>): every take of every slot across the film's versions and its related
// films. Asked for once per film when a page first needs it, and kept for the visit.
import { useCallback, useEffect, useRef, useState } from 'react';
import { api, ApiError } from '../api';
import type { Area, FilmView, TakeRef, TakesIndex } from '../types';

export interface Takes {
  index: TakesIndex | null;
  state: 'idle' | 'loading' | 'ready' | 'error';
  error: string | null;
  load: () => void;
  /** The takes of a slot ("image:B11"), newest version first; [] until loaded. */
  of: (slot: string) => TakeRef[];
}

const cache = new Map<string, Promise<TakesIndex>>();

/** latest: the film's newest version number; a newer one (after a run) asks again. version: the version on screen.
 *  A take of that version is given its key in the version (as the film view names it), others their object's. */
export function useTakes(area: Area, film: string, latest: number, version: number | null = null): Takes {
  const [index, setIndex] = useState<TakesIndex | null>(null);
  const [state, setState] = useState<Takes['state']>('idle');
  const [error, setError] = useState<string | null>(null);
  const key = `${area}/${film}@${latest}`;
  const alive = useRef(true);
  useEffect(() => {
    alive.current = true;
    setIndex(null);
    setState('idle');
    return () => {
      alive.current = false;
    };
  }, [key]);
  const load = useCallback(() => {
    if (state === 'loading' || state === 'ready') return;
    setState('loading');
    if (!cache.has(key)) cache.set(key, api.takes(area, film));
    cache.get(key)!
      .then((ix) => {
        if (!alive.current) return;
        setIndex({ slots: ix && typeof ix.slots === 'object' ? ix.slots : {} });
        setState('ready');
      })
      .catch((e) => {
        cache.delete(key);
        if (!alive.current) return;
        const er = e as ApiError;
        setError(er.status === 404 ? 'This server keeps no takes index (an older studio).' : er.message);
        setState('error');
      });
  }, [area, film, key, state]);
  const of = useCallback(
    (slot: string) =>
      (index?.slots[slot] || []).map((r) =>
        r.record && r.area === area && r.film === film && r.version === version ? { ...r, key: r.record } : r,
      ),
    [index, area, film, version],
  );
  return { index, state, error, load, of };
}

/** Load the index when a page that shows it opens. */
export function useTakesOnOpen(takes: Takes) {
  const { load, state } = takes;
  useEffect(() => {
    if (state === 'idle') load();
  }, [load, state]);
}

/** "v12", or "experiments/tianmu_x v3" for a take from another film. */
export function takeFrom(view: FilmView, r: Pick<TakeRef, 'area' | 'film' | 'version'>): string {
  const same = r.area === view.area && r.film === view.film;
  return same ? `v${r.version}` : `${r.area === view.area ? '' : `${r.area}/`}${r.film} v${r.version}`;
}

/** For a version with no takes of its own in a slot (it reused another version's lines or score): the take chosen in
 *  the newest version that has takes there, or none when that version chose none (it may have kept several). */
export function reusedTake(refs: TakeRef[]): TakeRef | undefined {
  const n = refs[0];
  return n ? refs.find((r) => r.chosen && r.area === n.area && r.film === n.film && r.version === n.version) : undefined;
}
