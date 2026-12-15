// Small pieces the stage pages share: the page head, chips, a verdict, a note, "Use this take", empty states.
import { Check, CornerUpLeft } from 'lucide-react';
import { useState, type ReactNode } from 'react';
import type { Verdict } from '../types';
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
      <h3 className="text-[11px] font-semibold uppercase tracking-wide text-ink-faint">{children}</h3>
      {right}
    </div>
  );
}

export function Chip({ children, tone, title }: { children: ReactNode; tone?: 'amber' | 'leaf' | 'red' | 'ink'; title?: string }) {
  return (
    <span title={title}
      className={cx('inline-flex items-center gap-1 rounded-full border px-2 py-0.5 font-mono text-[10px]',
        !tone && 'border-hairline bg-canvas text-ink-muted',
        tone === 'amber' && 'border-amber/30 bg-amber/10 text-amber',
        tone === 'leaf' && 'border-leaf/30 bg-leaf/10 text-leaf',
        tone === 'red' && 'border-cinnabar/30 bg-cinnabar/10 text-cinnabar',
        tone === 'ink' && 'border-ink bg-ink text-white')}>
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
      <span className="mb-1 block text-[11px] font-semibold uppercase tracking-wide text-ink-faint">{label}</span>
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
        <span className="text-[11px] font-semibold uppercase tracking-wide text-ink-faint">Verdict</span>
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
      <div className="mb-0.5 text-[10px] font-semibold uppercase tracking-wide text-ink-faint">{label}</div>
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
