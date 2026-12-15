// The notes being written on a film, kept in its draft on the bucket a moment after each change (POST /api/save/...),
// the way Paperwing Studio keeps a story's edits: no version is made until Save Version. The record is format 2: the
// shots' notes, picks (takes to use) for shots, lines, cues and sheets, the cues' levels, and the retake requests (asks).
import { useCallback, useEffect, useRef, useState } from 'react';
import { api, ApiError } from '../api';
import type { DraftInfo, Edits, FilmView } from '../types';
import { upgradeEdits } from '../util';

export type SaveState = 'clean' | 'pending' | 'saving' | 'saved' | 'error' | 'conflict';

export interface Draft {
  edits: Edits;
  draft: DraftInfo | null;
  state: SaveState;
  error: string | null;
  warnings: string[]; // the last save's: requests the runner will leave out
  savedAt: number | null;
  update: (fn: (e: Edits) => Edits) => void;
  flush: () => Promise<string>;
  draftGen: () => string;
  setFrom: (r: { draftGen: string | null; draft: DraftInfo | null }) => void;
}

const DELAY = 700;

export function useDraft(view: FilmView | null, editable: boolean): Draft {
  const [edits, setEdits] = useState<Edits>(() => upgradeEdits(view?.edits));
  const [draft, setDraft] = useState<DraftInfo | null>(view?.draft || null);
  const [state, setState] = useState<SaveState>('clean');
  const [error, setError] = useState<string | null>(null);
  const [savedAt, setSavedAt] = useState<number | null>(null);
  const [warnings, setWarnings] = useState<string[]>([]);
  const gen = useRef(view?.draftGen || '0');
  const latest = useRef(edits);
  const dirty = useRef(false);
  const timer = useRef<number | null>(null);
  const running = useRef<Promise<string> | null>(null);
  const viewRef = useRef(view);

  useEffect(() => {
    viewRef.current = view;
    if (!view) return;
    // format 1 (an older server or draft) is upgraded here: voice, cues, cast, style and asks start empty
    const e = upgradeEdits(view.edits);
    setEdits(e);
    latest.current = e;
    setDraft(view.draft);
    gen.current = view.draftGen || '0';
    dirty.current = false;
    setState('clean');
    setError(null);
  }, [view]);

  const send = useCallback(async (): Promise<string> => {
    const v = viewRef.current;
    if (!v) return gen.current;
    while (dirty.current) {
      dirty.current = false;
      setState('saving');
      try {
        const r = await api.save(v.area, v.film, latest.current, gen.current, v.version);
        gen.current = r.draftGen;
        setDraft(r.draft);
        setWarnings(r.warnings || []);
        setSavedAt(Date.now());
        setError(null);
      } catch (e) {
        const err = e as ApiError;
        dirty.current = true;
        if (err.status === 409 && err.body?.conflict) {
          setState('conflict');
          setError(err.message);
        } else {
          setState('error');
          setError(err.message);
        }
        throw e;
      }
    }
    setState('saved');
    return gen.current;
  }, []);

  const flush = useCallback(async (): Promise<string> => {
    if (timer.current) {
      clearTimeout(timer.current);
      timer.current = null;
    }
    if (running.current) await running.current.catch(() => undefined);
    if (!dirty.current) return gen.current;
    running.current = send();
    try {
      return await running.current;
    } finally {
      running.current = null;
    }
  }, [send]);

  const update = useCallback(
    (fn: (e: Edits) => Edits) => {
      if (!editable) return;
      const next = fn(latest.current);
      latest.current = next;
      setEdits(next);
      dirty.current = true;
      setState('pending');
      if (timer.current) clearTimeout(timer.current);
      timer.current = window.setTimeout(() => {
        timer.current = null;
        flush().catch(() => undefined);
      }, DELAY);
    },
    [editable, flush],
  );

  // keep unsaved notes from being lost on leaving the page
  useEffect(() => {
    const on = (ev: BeforeUnloadEvent) => {
      if (dirty.current || running.current) {
        flush().catch(() => undefined);
        ev.preventDefault();
      }
    };
    window.addEventListener('beforeunload', on);
    return () => window.removeEventListener('beforeunload', on);
  }, [flush]);

  const setFrom = useCallback((r: { draftGen: string | null; draft: DraftInfo | null }) => {
    if (r.draftGen) gen.current = r.draftGen;
    setDraft(r.draft);
  }, []);

  return { edits, draft, state, error, warnings, savedAt, update, flush, draftGen: () => gen.current, setFrom };
}
