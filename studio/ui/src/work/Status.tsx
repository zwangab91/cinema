// 06 Watch › Scene reel: one row per shot, act by act, with the state of each of its parts (key frame, clip, voice, music,
// cast) by the item cards' rule (ItemCard.statusOf), its verdict and its notes. One toggle keeps the rows that need
// attention. A cell opens the shot, or the line, cue or character in its place.
import { StickyNote } from 'lucide-react';
import { useState } from 'react';
import { media } from '../api';
import type { Edits, FilmView, Shot } from '../types';
import type { Stage } from '../util';
import { clock, cx, VERDICT_STYLE } from '../util';
import { misheard } from './Dialogue';
import type { Status as State } from './ItemCard';
import { statusOf, StatusChip } from './ItemCard';
import type { StageProps } from './stage';
import { useTakesOnOpen } from './takes';

interface Cell {
  status: State | null; // null: the shot has none
  items: { id: string; status: State }[];
  open: () => void;
}
export interface Row { s: Shot; cells: Cell[]; notes: number }

const COLUMNS = ['Key frame', 'Clip', 'Voice', 'Music', 'Cast'];
// several items in one cell show the most pressing: one still to fix, then one waiting in the Queue, then a new take
const RANK: State[] = ['fix', 'requested', 'ready', 'ok'];
const worst = (xs: State[]): State | null => (xs.length ? RANK.find((r) => xs.includes(r))! : null);
const LABEL: Record<State, string> = { ok: 'OK', fix: 'Needs fix', requested: 'Retake requested', ready: 'New take ready' };

export function Status(p: StageProps) {
  const { view, edits, takes, openShot, openStage } = p;
  useTakesOnOpen(takes);
  const [only, setOnly] = useState(false);
  const rows = tracker(view, edits, takes, openShot, openStage);
  const attention = (r: Row) => r.cells.some((c) => c.status && c.status !== 'ok');
  const fix = rows.filter((r) => r.cells.some((c) => c.status === 'fix')).length;
  const ready = rows.filter((r) => r.cells.some((c) => c.status === 'ready')).length;
  const queued = edits.asks.filter((a) => !a.done).length;
  const flagged = rows.filter(attention).length;
  const summary = [
    `${rows.length} shot${rows.length === 1 ? '' : 's'}`,
    fix ? `${fix} need${fix === 1 ? 's' : ''} a fix` : null,
    queued ? `${queued} retake${queued === 1 ? '' : 's'} queued` : null,
    ready ? `${ready} with a new take ready` : null,
  ].filter(Boolean).join(' · ') + (flagged || queued ? '' : ' · all OK');
  const byId = new Map(rows.map((r) => [r.s.id, r]));
  const inAct = new Set(view.acts.flatMap((a) => a.shots));
  const groups = [...view.acts, { id: '', zh: '', en: 'In no act', shots: view.shots.map((x) => x.id).filter((id) => !inAct.has(id)) }]
    .map((a) => ({ a, rows: a.shots.map((id) => byId.get(id)).filter((r): r is Row => !!r && (!only || attention(r))) }))
    .filter((g) => g.rows.length);
  const th = 'px-2 py-1.5 text-left text-[11px] font-semibold uppercase tracking-wide text-ink-faint';
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-[13px] text-ink-muted">{summary}</p>
        <button type="button" aria-pressed={only} onClick={() => setOnly(!only)} disabled={!flagged && !only}
          className={cx('rounded-full border px-2.5 py-1 text-[12px] disabled:opacity-40',
            only ? 'border-ink bg-ink text-white' : 'border-hairline bg-surface text-ink-muted hover:bg-muted')}>
          Needs attention ({flagged})
        </button>
      </div>
      <div className="overflow-x-auto rounded-lg border border-hairline bg-surface">
        <table className="w-full min-w-[860px] border-collapse text-[12px]">
          <thead className="border-b border-hairline bg-canvas">
            <tr>
              <th className={th}>Shot</th>
              {COLUMNS.map((c) => <th key={c} className={th}>{c}</th>)}
              <th className={th}>Verdict</th>
              <th className={cx(th, 'text-right')}>Notes</th>
            </tr>
          </thead>
          {groups.map(({ a, rows: rs }) => (
            <tbody key={a.id || 'none'}>
              <tr className="border-b border-hairline bg-canvas/60">
                <th colSpan={COLUMNS.length + 3} className="px-2 pb-1 pt-3 text-left font-normal">
                  <span className="font-display text-[15px] font-semibold">{a.zh || a.en}</span>
                  {a.zh && a.en && <span className="ml-2 text-[12px] text-ink-muted">{a.en}</span>}
                </th>
              </tr>
              {rs.map((r) => (
                <ShotRow key={r.s.id} r={r} edits={edits} onOpen={() => openShot(r.s.id)} />
              ))}
            </tbody>
          ))}
        </table>
        {!groups.length && (
          <p className="p-8 text-center text-[13px] text-ink-faint">{only ? 'Nothing needs attention.' : 'This version has no shots.'}</p>
        )}
      </div>
    </div>
  );
}

function ShotRow({ r, edits, onOpen }: { r: Row; edits: Edits; onOpen: () => void }) {
  const v = edits.shots[r.s.id]?.verdict;
  const still = r.s.stills[0];
  return (
    <tr className="border-b border-hairline last:border-b-0 hover:bg-canvas">
      <td className="px-2 py-1">
        <button type="button" onClick={onOpen} className="flex items-center gap-2 text-left hover:text-cinnabar">
          <span className="block h-7 w-12 shrink-0 overflow-hidden rounded-sm bg-muted">
            {still && <img src={media(still.url)} alt="" loading="lazy" className="h-full w-full object-cover" />}
          </span>
          <span>
            <span className="block font-mono text-[12px] font-semibold">{r.s.id}</span>
            <span className="block font-mono text-[10px] text-ink-faint">{clock(r.s.start)}</span>
          </span>
        </button>
      </td>
      {r.cells.map((c, i) => (
        <td key={COLUMNS[i]} className="px-2 py-1">
          {c.status ? (
            <button type="button" onClick={c.open} title={c.items.map((x) => `${x.id}: ${LABEL[x.status]}`).join('\n')}
              aria-label={`${COLUMNS[i]} of ${r.s.id}: ${LABEL[c.status]}`} className="inline-flex items-center gap-1 rounded-full hover:opacity-80">
              <StatusChip status={c.status} />
              {c.items.length > 1 && <span className="font-mono text-[10px] text-ink-faint">×{c.items.length}</span>}
            </button>
          ) : (
            <span className="pl-2 text-ink-faint" title="None in this shot">—</span>
          )}
        </td>
      ))}
      <td className="px-2 py-1">
        {v ? (
          <button type="button" onClick={onOpen} className={cx('rounded-full border px-2 py-0.5 text-[11px] font-semibold', VERDICT_STYLE[v].chip)}>
            {VERDICT_STYLE[v].label}
          </button>
        ) : <span className="pl-2 text-ink-faint">—</span>}
      </td>
      <td className="px-2 py-1 text-right">
        {r.notes ? (
          <button type="button" onClick={onOpen} title={`${r.notes} note${r.notes === 1 ? '' : 's'} (the shot's note and its frame marks)`}
            className="inline-flex items-center gap-1 text-[12px] text-amber hover:underline">
            <StickyNote size={12} /> {r.notes}
          </button>
        ) : <span className="text-ink-faint">—</span>}
      </td>
    </tr>
  );
}

/** Each shot's cells, by the same rule as each item's card. */
export function tracker(view: FilmView, edits: Edits, takes: StageProps['takes'], openShot: (id: string) => void,
  openStage: (stage: Stage, item?: string | null) => void): Row[] {
  const loaded = takes.state === 'ready' || takes.state === 'error';
  const line = new Map(view.voice.map((l) => {
    const e = edits.voice[l.id];
    const shown = l.takes.length > 0 || takes.of(`speech:${l.id}`).length > 0; // a take to show, as its card has
    return [l.id, statusOf(view, edits, ['speech'], [l.id], e?.verdict, misheard(l) || (!shown && loaded))];
  }));
  const cue = new Map(view.cues.map((c) => [c.id, statusOf(view, edits, ['music'], [c.id], edits.cues[c.id]?.verdict)]));
  const sheet = new Map(view.cast.map((c) => [c.id, statusOf(view, edits, ['sheet'], [c.id], edits.cast[c.id]?.verdict)]));
  const cell = (items: { id: string; status: State }[], open: (id: string) => void): Cell => {
    const status = worst(items.map((x) => x.status));
    const first = items.find((x) => x.status === status);
    return { status, items, open: () => first && open(first.id) };
  };
  return view.shots.map((s) => {
    const e = edits.shots[s.id];
    const end = s.start + s.dur;
    const asked = (kind: 'image' | 'video', ids: string[]) => edits.asks.some((a) => a.kind === kind && !a.done && ids.includes(a.target));
    const frames = s.stills.map((st) => ({ id: st.id, status: statusOf(view, edits, ['image'], [st.id, s.id], e?.verdict) }));
    const stillIds = [s.id, ...s.stills.map((st) => st.id)];
    const keyframe = frames.length || asked('image', stillIds) ? cell(frames.length ? frames : [{ id: s.id, status: 'requested' }], openShot) : cell([], openShot);
    const clip = s.clip || asked('video', [s.id]) ? cell([{ id: s.id, status: statusOf(view, edits, ['video'], [s.id], e?.verdict) }], openShot) : cell([], openShot);
    const lines = view.voice
      .filter((l) => l.parts.some((x) => (x.shot ? x.shot === s.id : x.t >= s.start && x.t < end)))
      .map((l) => ({ id: l.id, status: line.get(l.id)! }));
    const cues = view.cues.filter((c) => c.t0 < end && c.t1 > s.start).map((c) => ({ id: c.id, status: cue.get(c.id)! }));
    const cast = view.cast
      .filter((c) => c.shots.includes(s.id) || (edits.cast[c.id]?.shots ?? c.tagged ?? []).includes(s.id))
      .map((c) => ({ id: c.id, status: sheet.get(c.id)! }));
    return {
      s,
      cells: [
        keyframe,
        clip,
        cell(lines, (id) => openStage('voice', id)),
        cell(cues, (id) => openStage('score', id)),
        cell(cast, (id) => openStage('cast', id)),
      ],
      notes: (e?.note ? 1 : 0) + (e?.marks?.length || 0),
    };
  });
}
