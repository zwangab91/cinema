// Watch › the strip's stepper: the shots to look at in the film, stepped through one by one: those to fix or that wait
// on a retake, those with a new take to judge, or those with notes. Each step goes to the shot in the film (to its first
// mark, for the noted ones) and stops there. It only moves the picture: the verdict itself is set in the notes beside it.
import { ChevronLeft, ChevronRight } from 'lucide-react';
import { useMemo, useState } from 'react';
import type { Edits, FilmView, Shot } from '../types';
import { cx } from '../util';
import { tracker } from './Status';
import type { Takes } from './takes';

type List = 'attention' | 'ready' | 'notes';
const LISTS: { id: List; label: string; one: string; empty: string }[] = [
  { id: 'attention', label: 'Shots to fix', one: 'shot to fix', empty: 'No shot needs a fix or waits on a retake.' },
  { id: 'ready', label: 'New takes', one: 'shot with a new take', empty: 'No new take to judge in this version.' },
  { id: 'notes', label: 'Shots with notes', one: 'shot with notes', empty: 'No shot has a note or a mark yet.' },
];

export function ReviewStep({ view, edits, takes, current, onGo }: {
  view: FilmView; edits: Edits; takes: Takes; current: Shot | undefined; onGo: (t: number) => void;
}) {
  const [list, setList] = useState<List>('attention');
  const rows = useMemo(() => tracker(view, edits, takes, () => undefined, () => undefined), [view, edits, takes]);
  const shots = useMemo(() => {
    const pick: Record<List, (r: (typeof rows)[number]) => boolean> = {
      attention: (r) => r.cells.some((c) => c.status === 'fix' || c.status === 'requested'),
      ready: (r) => r.cells.some((c) => c.status === 'ready'),
      notes: (r) => r.notes > 0,
    };
    return rows.filter(pick[list]).map((r) => r.s);
  }, [rows, list]);
  const at = current ? shots.findIndex((s) => s.id === current.id) : -1;
  // the next one after the shot on screen, or the one before it, in film order (also when the shot on screen is not in the list)
  const after = shots.find((s) => current && s.start > current.start) ?? (current ? undefined : shots[0]);
  const before = [...shots].reverse().find((s) => current && s.start < current.start);
  const go = (s: Shot | undefined) => {
    if (!s) return;
    const marks = (edits.shots[s.id]?.marks || []).filter((m) => m.where === 'film');
    onGo(list === 'notes' && marks.length ? (marks[0].frame + 0.25) / view.fps : s.start + Math.min(0.04, s.dur / 2));
  };
  const btn = 'inline-flex h-6 w-6 items-center justify-center rounded hover:bg-muted disabled:opacity-40';
  const info = LISTS.find((l) => l.id === list)!;
  return (
    <span className="inline-flex items-center gap-1">
      <button type="button" className={btn} disabled={!before} onClick={() => go(before)}
        title={`The ${info.one} before`} aria-label={`The ${info.one} before`}>
        <ChevronLeft size={14} />
      </button>
      <select value={list} onChange={(e) => setList(e.target.value as List)} aria-label="Which shots to step through"
        title="Step through these shots with the arrows on either side"
        className="rounded border border-hairline bg-canvas px-1 py-0.5 text-[11px] text-ink">
        {LISTS.map((l) => <option key={l.id} value={l.id}>{l.label}</option>)}
      </select>
      <button type="button" className={btn} disabled={!after} onClick={() => go(after)}
        title={`The next ${info.one}`} aria-label={`The next ${info.one}`}>
        <ChevronRight size={14} />
      </button>
      <span className={cx('font-mono', !shots.length && 'text-ink-faint')}
        title={!shots.length ? info.empty : shots.map((s) => s.id).join(', ')}>
        {!shots.length ? 'none' : at >= 0 ? `${at + 1} of ${shots.length}` : `${shots.length}`}
      </span>
    </span>
  );
}
