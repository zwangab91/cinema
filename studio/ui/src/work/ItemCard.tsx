// The one card every item has (a key frame, a clip, a line, a cue, a cast sheet): the take in use on top, a plain
// status, exactly two actions ("Use another take", "Retake…"), and the prompts, ratings, models and costs folded away
// in "Details".
import { ChevronDown, ChevronRight, RefreshCw } from 'lucide-react';
import { useState, type ReactNode } from 'react';
import type { AskKind, Edits, FilmView, Verdict } from '../types';
import { cx } from '../util';
import { RetakeDialog, type RetakeSpec } from './RetakeDialog';

export type Status = 'ok' | 'fix' | 'requested' | 'ready';

const STATUS: Record<Status, { label: string; cls: string }> = {
  ok: { label: 'OK', cls: 'border-hairline bg-canvas text-ink-muted' },
  fix: { label: 'Needs fix', cls: 'border-cinnabar/30 bg-cinnabar/10 text-cinnabar' },
  requested: { label: 'Retake requested', cls: 'border-amber/30 bg-amber/10 text-amber' },
  ready: { label: 'New take ready', cls: 'border-leaf/30 bg-leaf/10 text-leaf' },
};

/** Retake requested (waiting in the Queue) > needs fix (a verdict, or an automatic flag with no verdict) > new take
 *  ready (a request this version ran) > OK. */
export function statusOf(view: FilmView, edits: Edits, kinds: AskKind[], targets: string[], verdict?: Verdict, flagged = false): Status {
  const asks = edits.asks.filter((a) => kinds.includes(a.kind) && targets.includes(a.target));
  if (asks.some((a) => !a.done)) return 'requested';
  if (verdict === 'fix' || verdict === 'retake') return 'fix';
  if (asks.some((a) => a.done === view.version)) return 'ready';
  if (!verdict && flagged) return 'fix';
  return 'ok';
}

export function StatusChip({ status }: { status: Status }) {
  const s = STATUS[status];
  return <span className={cx('shrink-0 rounded-full border px-2 py-0.5 text-[11px] font-semibold', s.cls)}>{s.label}</span>;
}

interface Props {
  layout: 'row' | 'side' | 'stack';
  title: ReactNode;
  subtitle?: ReactNode;
  media: ReactNode;
  thumb?: ReactNode; // the 'row' layout: a picture before the title (the shot a line or a cue is heard in)
  take?: ReactNode; // the take in use, named
  badge?: ReactNode; // one plain badge: "2 wrong syllables", "rated 0.88"
  changed?: boolean; // another take chosen here (used when the Queue runs)
  status: Status;
  others: () => ReactNode; // the other takes, shown on "Use another take"
  retake?: RetakeSpec | null; // null: no retake for this item
  details: () => ReactNode;
  extra?: ReactNode; // always shown, under the top (e.g. the frames a sheet made)
  view: FilmView;
  edits: Edits; // a retake already queued for the item is reopened, not added twice
  editable: boolean;
  update: (fn: (e: Edits) => Edits) => void;
  className?: string;
  sideClass?: string; // the 'side' layout's columns (a Tailwind class)
}

export function ItemCard(p: Props) {
  const [open, setOpen] = useState<'others' | 'details' | null>(null);
  const [retaking, setRetaking] = useState(false);
  const flip = (w: 'others' | 'details') => setOpen(open === w ? null : w);
  const queued = p.retake ? p.edits.asks.some((a) => !a.done && a.kind === p.retake!.kind && a.target === p.retake!.target) : false;
  const takeLine = (p.take || p.badge || p.changed) && (
    <div className="flex flex-wrap items-center gap-1.5 text-[11px] text-ink-muted">
      {p.take}
      {p.badge}
      {p.changed && <span className="text-leaf">chosen here · used when the Queue is run</span>}
    </div>
  );
  const actions = (
    <div className="flex flex-wrap items-center gap-1.5">
      <button type="button" aria-expanded={open === 'others'} onClick={() => flip('others')}
        className={cx('inline-flex items-center gap-1 rounded-md border px-2 py-1 text-[12px] font-semibold',
          open === 'others' ? 'border-ink bg-ink text-canvas' : 'border-hairline bg-surface hover:bg-muted')}>
        {p.editable ? 'Use another take' : 'Other takes'}
      </button>
      {p.editable && p.retake && (
        <button type="button" onClick={() => setRetaking(true)}
          className="inline-flex items-center gap-1 rounded-md border border-hairline bg-surface px-2 py-1 text-[12px] font-semibold hover:bg-muted">
          <RefreshCw size={12} /> {queued ? 'Retake (queued)…' : 'Retake…'}
        </button>
      )}
      <button type="button" aria-expanded={open === 'details'} onClick={() => flip('details')}
        className="inline-flex items-center gap-0.5 rounded-md px-1.5 py-1 text-[12px] text-ink-muted hover:bg-muted hover:text-ink">
        {open === 'details' ? <ChevronDown size={13} /> : <ChevronRight size={13} />} Details
      </button>
    </div>
  );
  const head = (
    <div className="flex min-w-0 items-start gap-2">
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-baseline gap-x-2">{p.title}</div>
        {p.subtitle && <div className="mt-0.5 min-w-0">{p.subtitle}</div>}
      </div>
      <StatusChip status={p.status} />
    </div>
  );
  return (
    <div className={cx('overflow-hidden rounded-lg border border-hairline bg-surface', p.className)}>
      {p.layout === 'row' && (
        <div className={cx('grid items-center gap-x-4 gap-y-2 p-3',
          p.thumb ? 'md:grid-cols-[auto_minmax(0,1fr)_minmax(220px,300px)]' : 'md:grid-cols-[minmax(0,1fr)_minmax(220px,300px)]')}>
          {p.thumb && <div className="self-start md:row-span-2">{p.thumb}</div>}
          {head}
          <div className="min-w-0 space-y-1">
            {p.media}
            {takeLine}
          </div>
          <div className={p.thumb ? 'md:col-span-2 md:col-start-2' : 'md:col-span-2'}>{actions}</div>
        </div>
      )}
      {p.layout === 'side' && (
        <div className={cx('grid gap-0', p.sideClass || 'md:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)]')}>
          <div className="min-w-0 bg-black">{p.media}</div>
          <div className="min-w-0 space-y-2 p-3">
            {head}
            {takeLine}
            {actions}
          </div>
        </div>
      )}
      {p.layout === 'stack' && (
        <div className="space-y-2 p-3">
          {head}
          {p.media}
          {takeLine}
          {actions}
        </div>
      )}
      {p.extra && <div className="border-t border-hairline px-3 py-2">{p.extra}</div>}
      {open === 'others' && <div className="border-t border-hairline bg-canvas p-3">{p.others()}</div>}
      {open === 'details' && <div className="space-y-3 border-t border-hairline bg-canvas p-3 text-[12px]">{p.details()}</div>}
      {retaking && p.retake && (
        <RetakeDialog view={p.view} spec={p.retake} update={p.update} onClose={() => setRetaking(false)}
          existing={p.edits.asks.find((a) => !a.done && a.kind === p.retake!.kind && a.target === p.retake!.target)} />
      )}
    </div>
  );
}

/** A row of label: value pairs for Details. */
export function Facts({ rows }: { rows: [string, ReactNode][] }) {
  const shown = rows.filter(([, v]) => v != null && v !== '' && v !== false);
  if (!shown.length) return null;
  return (
    <dl className="grid gap-x-6 gap-y-0.5 sm:grid-cols-2">
      {shown.map(([k, v]) => (
        <div key={k} className="flex min-w-0 gap-2">
          <dt className="shrink-0 text-ink-faint">{k}</dt>
          <dd className="min-w-0 break-words text-ink-muted">{v}</dd>
        </div>
      ))}
    </dl>
  );
}
