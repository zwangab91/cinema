// Watch › Review: a playlist of the shots to look at in the film, stepped through one by one: those that need a fix
// or wait on a retake, those with a new take to judge, or those with notes. Each step goes to the shot in the film
// (to its first mark, for the noted ones) and stops there.
import { ChevronLeft, ChevronRight, ListChecks } from 'lucide-react';
import { useMemo, useState } from 'react';
import type { Edits, FilmView, Shot } from '../types';
import { cx } from '../util';
import { tracker } from './Status';
import type { Takes } from './takes';

type List = 'attention' | 'ready' | 'notes';
const LISTS: { id: List; label: string; empty: string }[] = [
  { id: 'attention', label: 'Needs a fix', empty: 'No shot needs a fix or waits on a retake.' },
  { id: 'ready', label: 'New takes', empty: 'No new take to judge in this version.' },
  { id: 'notes', label: 'With notes', empty: 'No shot has a note or a mark yet.' },
];

export function ReviewBar({ view, edits, takes, current, onGo }: {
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
  const btn = 'inline-flex h-7 w-7 items-center justify-center rounded-md border border-hairline bg-surface hover:bg-muted disabled:opacity-40';
  const info = LISTS.find((l) => l.id === list)!;
  return (
    <div className="flex flex-wrap items-center gap-2 rounded-lg border border-hairline bg-surface px-2.5 py-1.5 text-[12px]">
      <ListChecks size={14} className="text-ink-faint" />
      <span className="font-semibold">Review</span>
      <select value={list} onChange={(e) => setList(e.target.value as List)} aria-label="Which shots to review"
        className="rounded-md border border-hairline bg-canvas px-1.5 py-1 text-[12px]">
        {LISTS.map((l) => <option key={l.id} value={l.id}>{l.label}</option>)}
      </select>
      <button type="button" className={btn} disabled={!before} onClick={() => go(before)} title="The one before" aria-label="The shot before in the list">
        <ChevronLeft size={14} />
      </button>
      <button type="button" className={btn} disabled={!after} onClick={() => go(after)} title="The next one" aria-label="The next shot in the list">
        <ChevronRight size={14} />
      </button>
      <span className={cx('text-ink-muted', !shots.length && 'text-ink-faint')}>
        {!shots.length ? info.empty
          : at >= 0 ? `${current!.id} · ${at + 1} of ${shots.length}`
            : `${shots.length} shot${shots.length === 1 ? '' : 's'}: ${shots.slice(0, 6).map((s) => s.id).join(', ')}${shots.length > 6 ? '…' : ''}`}
      </span>
    </div>
  );
}
