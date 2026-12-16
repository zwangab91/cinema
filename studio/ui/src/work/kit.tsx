// Small pieces the stage pages share: the page head, chips, a verdict, a note, "Use this take", empty states.
import { Check, CornerUpLeft } from 'lucide-react';
import { useState, type ReactNode } from 'react';
import { media } from '../api';
import type { FilmView, Verdict } from '../types';
import { cx, VERDICT_STYLE } from '../util';

export function PageHead({ title, hint, children }: { title: string; hint?: string; children?: ReactNode }) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-3 border-b border-hairline pb-3">
      <div className="min-w-0">
        <h2 className="font-display text-2xl font-semibold tracking-tight">{title}</h2>
        {hint && <p className="mt-0.5 max-w-3xl text-[13px] text-ink-muted">{hint}</p>}
      </div>
      {children && <div className="flex flex-wrap items-center gap-2">{children}</div>}
    </div>
  );
}

/** A small switch between the views of a place (Shots: List | Key frames | Clips; Sound: Dialogue | Music). */
export function Tabs<T extends string>({ items, on, onPick, label }: {
  items: readonly { id: T; label: string }[]; on: T; onPick: (id: T) => void; label: string;
}) {
  return (
    <div role="tablist" aria-label={label} className="inline-flex rounded-lg bg-muted p-0.5">
      {items.map((t) => (
        <button key={t.id} type="button" role="tab" aria-selected={on === t.id} onClick={() => onPick(t.id)}
          className={cx('rounded-md px-3 py-1 text-[12.5px] font-medium', on === t.id ? 'bg-surface text-ink shadow-sm' : 'text-ink-muted hover:text-ink')}>
          {t.label}
        </button>
      ))}
    </div>
  );
}

export function SectionTitle({ children, right }: { children: ReactNode; right?: ReactNode }) {
  return (
    <div className="mb-2 flex items-center justify-between gap-2">
      <h3 className="text-[12px] font-semibold text-ink-muted">{children}</h3>
      {right}
    </div>
  );
}

export function Chip({ children, tone, title }: { children: ReactNode; tone?: 'amber' | 'leaf' | 'red' | 'ink'; title?: string }) {
  return (
    <span title={title}
      className={cx('inline-flex items-center gap-1 rounded-full border px-2 py-0.5 font-mono text-[11px]',
        !tone && 'border-hairline bg-canvas text-ink-muted',
        tone === 'amber' && 'border-amber/30 bg-amber/10 text-amber',
        tone === 'leaf' && 'border-leaf/30 bg-leaf/10 text-leaf',
        tone === 'red' && 'border-cinnabar/30 bg-cinnabar/10 text-cinnabar',
        tone === 'ink' && 'border-ink bg-ink text-canvas')}>
      {children}
    </span>
  );
}

export function Empty({ children }: { children: ReactNode }) {
  return <div className="rounded-lg border border-dashed border-hairline bg-surface p-8 text-center text-[13px] text-ink-muted">{children}</div>;
}

export function Verdicts({ value, editable, onChange, small }: {
  value?: Verdict; editable: boolean; onChange: (v: Verdict | undefined) => void; small?: boolean;
}) {
  return (
    <div className="flex gap-1" role="group" aria-label="Verdict">
      {(['keep', 'fix', 'retake'] as Verdict[]).map((v) => (
        <button key={v} type="button" disabled={!editable} aria-pressed={value === v} onClick={() => onChange(value === v ? undefined : v)}
          className={cx('rounded-md border font-semibold transition-colors', small ? 'px-1.5 py-0.5 text-[11px]' : 'px-2 py-1 text-[12px]',
            value === v ? VERDICT_STYLE[v].chip : 'border-hairline text-ink-muted hover:bg-muted', !editable && 'opacity-60')}>
          {VERDICT_STYLE[v].label}
        </button>
      ))}
    </div>
  );
}

export const field =
  'w-full rounded-md border border-hairline bg-surface px-2.5 py-1.5 text-[13px] leading-relaxed outline-none focus:border-ink-muted disabled:bg-muted/50 disabled:text-ink-muted';

export function NoteField({ value, editable, onChange, placeholder, label, rows = 2 }: {
  value?: string; editable: boolean; onChange: (v: string) => void; placeholder?: string; label: string; rows?: number;
}) {
  return (
    <label className="block">
      <span className="mb-1 block text-[12px] font-semibold text-ink-muted">{label}</span>
      <textarea rows={rows} disabled={!editable} value={value || ''} maxLength={4000}
        placeholder={editable ? placeholder || 'What is wrong, what to keep, what to try…' : 'No note'}
        onChange={(e) => onChange(e.target.value)} className={field} />
    </label>
  );
}

/** A verdict and a note on an item (in its Details). */
export function Review({ verdict, note, editable, onVerdict, onNote, label, placeholder }: {
  verdict?: Verdict; note?: string; editable: boolean; onVerdict: (v: Verdict | undefined) => void; onNote: (v: string) => void;
  label: string; placeholder?: string;
}) {
  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-[12px] font-semibold text-ink-muted">Verdict</span>
        <Verdicts value={verdict} editable={editable} onChange={onVerdict} small />
      </div>
      <NoteField label={label} value={note} editable={editable} onChange={onNote} placeholder={placeholder} />
    </div>
  );
}

/** A take's state and its button: in use (this version), picked (to use next), or "Use this take". */
export function UseTake({ inUse, picked, editable, onUse, onUndo }: {
  inUse: boolean; picked: boolean; editable: boolean; onUse: () => void; onUndo: () => void;
}) {
  if (picked)
    return (
      <span className="inline-flex items-center gap-1">
        <Chip tone="leaf"><Check size={10} /> to use</Chip>
        {editable && (
          <button type="button" onClick={onUndo} title="Keep the take in use instead"
            className="inline-flex items-center gap-0.5 rounded px-1 text-[11px] text-ink-muted hover:bg-muted hover:text-ink">
            <CornerUpLeft size={11} /> undo
          </button>
        )}
      </span>
    );
  if (inUse) return <Chip tone="ink">in use</Chip>;
  if (!editable) return null;
  return (
    <button type="button" onClick={onUse}
      className="rounded-md border border-hairline bg-surface px-2 py-0.5 text-[11px] font-semibold hover:border-ink-muted hover:bg-muted">
      Use this take
    </button>
  );
}

export function Prompt({ label, text, clamp = 4 }: { label: string; text?: string | null; clamp?: number }) {
  const [open, setOpen] = useState(false);
  if (!text) return <p className="text-[12px] text-ink-faint">{label}: not recorded in this version</p>;
  return (
    <div>
      <div className="mb-0.5 text-[11.5px] font-semibold text-ink-muted">{label}</div>
      <p className={cx('whitespace-pre-wrap font-mono text-[11.5px] leading-relaxed text-ink', !open && (clamp === 2 ? 'line-clamp-2' : 'line-clamp-4'))}>
        {text}
      </p>
      {text.length > 200 && (
        <button type="button" className="mt-0.5 text-[11px] text-ink-muted underline" onClick={() => setOpen(!open)}>
          {open ? 'less' : 'all of it'}
        </button>
      )}
    </div>
  );
}

/** Where `part` sits in `whole`, case aside: [before, part as sent, after]; null when it is not in it. */
export function splitAround(whole: string, part: string): [string, string, string] | null {
  const p = part.trim().replace(/[.\s]+$/, '');
  const low = whole.toLowerCase();
  if (!p || low.length !== whole.length) return null;
  const i = low.indexOf(p.toLowerCase());
  return i < 0 ? null : [whole.slice(0, i), whole.slice(i, i + p.length), whole.slice(i + p.length)];
}

/**
 * The prompt a model was sent, once: the shot's own text (written in 01 Story) in full ink, the look it was wrapped in
 * (02 Cast & Look) folded away until opened, then greyed. Not sent yet: the text as written, marked so.
 */
export function SentPrompt({ sent, story, what, rewritten, empty }: {
  sent?: string | null; story?: string | null; what: string; rewritten?: boolean; empty: string;
}) {
  const [open, setOpen] = useState(false);
  const parts = sent && story ? splitAround(sent, story) : null;
  const folded = !!parts && !!(parts[0].trim() || parts[2].replace(/^[.\s]+/, ''));
  const more = sent && (folded || (!parts && sent.length > 240));
  const look = 'The look, from 02 Cast & Look';
  return (
    <div className="text-[12.5px] leading-relaxed">
      <div className="mb-0.5 flex items-baseline gap-2 text-[11.5px]">
        <span className="font-semibold text-ink-muted">{sent ? 'Prompt sent' : `${what} · not sent yet`}</span>
        {more && (
          <button type="button" onClick={() => setOpen(!open)} className="text-[11px] text-ink-faint underline hover:text-ink">
            {open ? 'fold the look' : 'whole prompt'}
          </button>
        )}
      </div>
      {!sent && (story ? <p className="line-clamp-3 text-ink" title={story}>{story}</p> : <p className="text-ink-faint">{empty}</p>)}
      {sent && parts && (
        <p className={cx(!open && 'line-clamp-3')}>
          {open ? <span className="text-ink-faint" title={look}>{parts[0]}</span>
            : parts[0].trim() && <span className="text-ink-faint" title={look}>… </span>}
          <span className="text-ink" title={`The ${what.toLowerCase()}, written in 01 Story`}>{parts[1]}</span>
          {open ? <span className="text-ink-faint" title={look}>{parts[2]}</span>
            : parts[2].replace(/^[.\s]+/, '') && <span className="text-ink-faint" title={look}> …</span>}
        </p>
      )}
      {sent && !parts && <p className={cx('text-ink', !open && 'line-clamp-3')}>{sent}</p>}
      {rewritten && <p className="text-[11px] text-amber">Rewritten since: the next retake sends the new text (01 Story)</p>}
    </div>
  );
}

/** The key frame of the first of some shots (where a line or a cue is heard), its name on it, "+N" for the rest;
 *  it opens that shot. */
export function ShotThumb({ view, ids, onOpen }: { view: FilmView; ids: string[]; onOpen: (id: string) => void }) {
  const first = ids.length ? view.shots.find((s) => s.id === ids[0]) : undefined;
  if (!first) return <span className="flex aspect-video w-28 items-center justify-center rounded bg-muted text-[11px] text-ink-faint">not in the cut</span>;
  const still = first.stills[0];
  return (
    <button type="button" onClick={() => onOpen(first.id)} title={`Open ${ids.length > 1 ? `${first.id} (heard over ${ids.join(', ')})` : first.id}`}
      className="relative block aspect-video w-28 overflow-hidden rounded bg-muted hover:ring-1 hover:ring-ink-muted">
      {still && <img src={media(still.url)} alt="" loading="lazy" className="h-full w-full object-cover" />}
      <span className="absolute bottom-1 left-1 rounded bg-black/70 px-1 font-mono text-[11px] text-white">{first.id}</span>
      {ids.length > 1 && <span className="absolute right-1 top-1 rounded bg-black/70 px-1 font-mono text-[11px] text-white">+{ids.length - 1}</span>}
    </button>
  );
}

/** A list cut to its first n, with "all N". */
export function useMore<T>(items: T[], n: number): [T[], ReactNode] {
  const [all, setAll] = useState(false);
  if (items.length <= n) return [items, null];
  return [
    all ? items : items.slice(0, n),
    <button key="more" type="button" onClick={() => setAll(!all)} className="text-[11px] text-ink-muted underline hover:text-ink">
      {all ? 'fewer' : `all ${items.length}`}
    </button>,
  ];
}
