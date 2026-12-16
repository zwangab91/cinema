// The head of each pipeline step (Paperwing's pattern: "Step 03 · 41/62 frames", the name, one sentence, "Next: …")
// and its strip: what the step is made from (and which step or file each input comes from), the model, what it makes,
// where the exact requests are kept, and which steps use the result. A file opens in Files; a step opens that step.
import { ArrowRight, Check, ChevronDown, ChevronRight, FileText } from 'lucide-react';
import { useState, type ReactNode } from 'react';
import type { FilmView } from '../types';
import { cx } from '../util';
import type { StepId } from './files';
import { pipelineOf, STEP_NAME, STEP_NUMBER } from './files';
import type { StageProps } from './stage';
import { stepMeta, STEPS } from './steps';

export function StepHead({ step, p, children }: { step: StepId; p: StageProps; children?: ReactNode }) {
  const m = stepMeta(step);
  const c = m.count(p.view, p.edits);
  const i = STEPS.findIndex((s) => s.id === step);
  const next = STEPS[i + 1];
  return (
    <div className="space-y-3 border-b border-hairline pb-3">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="min-w-0">
          <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
            <h2 className="font-display text-[28px] font-semibold leading-none">
              <span className="mr-2 font-mono text-[15px] font-medium text-ink-faint">{m.n}</span>{m.label}
            </h2>
            {c && (
              <span className={cx('inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-[12px] tabular-nums',
                c.done ? 'border-leaf/40 text-leaf' : 'border-hairline text-ink-muted')}>
                {c.done ? <Check size={11} strokeWidth={3} /> : <span className="h-1.5 w-1.5 rounded-full bg-amber" aria-hidden />}
                {c.text}
              </span>
            )}
          </div>
          <p className="mt-2 max-w-3xl text-[13.5px] leading-relaxed text-ink-muted">{m.blurb}</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {children}
          {next && (
            <button type="button" onClick={() => { p.openStage(next.id); window.scrollTo(0, 0); }}
              className="inline-flex items-center gap-1.5 rounded-md bg-ink px-3 py-1.5 text-[12.5px] font-semibold text-canvas hover:bg-white">
              Next: {next.n} {next.label} <ArrowRight size={13} />
            </button>
          )}
        </div>
      </div>
      <Flow step={step} view={p.view} openStage={p.openStage} />
    </div>
  );
}

// open or closed, per step, in this browser; Watch starts closed (its picture comes first)
const HIDE = (step: StepId) => `cinema.flow.${step}`;

/** "Made from → model → makes → used by", for one step. */
export function Flow({ step, view, openStage }: { step: StepId; view: FilmView; openStage: StageProps['openStage'] }) {
  const f = pipelineOf(step);
  const [open, setOpen] = useState(() => {
    try {
      const v = localStorage.getItem(HIDE(step));
      return v ? v === 'open' : step !== 'screening';
    } catch {
      return step !== 'screening';
    }
  });
  const toggle = () => {
    setOpen(!open);
    try {
      localStorage.setItem(HIDE(step), open ? 'closed' : 'open');
    } catch { /* private mode */ }
  };
  const have = new Set(view.records.map((r) => r.key));
  const file = (key?: string) => key && (
    have.has(key)
      ? (
        <button type="button" onClick={() => openStage('files', key)} title={`Open ${key} in Files`}
          className="inline-flex items-center gap-1 rounded border border-hairline bg-canvas px-1.5 py-px font-mono text-[10.5px] text-ink-muted hover:border-ink-muted hover:text-ink">
          <FileText size={10} /> {key}
        </button>
      )
      : <span className="rounded bg-muted px-1.5 py-px font-mono text-[10.5px] text-ink-faint">{key}</span>
  );
  const stepChip = (id: StepId) => (
    <button key={id} type="button" onClick={() => { openStage(id); window.scrollTo(0, 0); }}
      className="rounded-full border border-hairline bg-surface px-2 py-px text-[10.5px] font-semibold text-ink-muted hover:border-ink-muted hover:text-ink">
      {STEP_NUMBER[id]} {STEP_NAME[id]}
    </button>
  );
  return (
    <section aria-label="How this step is made" className="rounded-lg border border-hairline bg-surface">
      <button type="button" onClick={toggle} aria-expanded={open}
        className="flex w-full items-center gap-1.5 px-3 py-1.5 text-left text-[12px] font-semibold text-ink-muted hover:text-ink">
        {open ? <ChevronDown size={12} /> : <ChevronRight size={12} />} How this step is made
        {!open && <span className="ml-1 truncate font-normal normal-case tracking-normal">· {f.model}</span>}
      </button>
      {open && (
        <div className="grid gap-3 border-t border-hairline p-3 text-[12px] md:grid-cols-[minmax(0,1.4fr)_auto_minmax(0,0.8fr)_auto_minmax(0,1fr)] md:items-center">
          <div>
            <div className="mb-1 text-[11.5px] font-semibold text-ink-muted">Made from</div>
            <ul className="space-y-1">
              {f.reads.map((r, i) => (
                <li key={i} className="flex flex-wrap items-center gap-1.5">
                  <span>{r.what}</span>
                  {r.from && r.from !== step && stepChip(r.from)}
                  {file(r.file)}
                </li>
              ))}
            </ul>
          </div>
          <ArrowRight size={16} className="hidden text-ink-faint md:block" />
          <div className="rounded-md border border-ink-faint/40 bg-canvas px-3 py-2">
            <div className="text-[11px] text-ink-faint">Model</div>
            <div className="text-[12.5px] font-semibold">{f.model}</div>
          </div>
          <ArrowRight size={16} className="hidden text-ink-faint md:block" />
          <div>
            <div className="mb-1 text-[11.5px] font-semibold text-ink-muted">Makes</div>
            <ul className="space-y-1">
              {f.makes.map((m, i) => (
                <li key={i} className="flex flex-wrap items-center gap-1.5"><span>{m.what}</span>{file(m.file)}</li>
              ))}
            </ul>
          </div>
          {(f.sent.length > 0 || f.feeds.length > 0) && (
            <div className="flex flex-wrap items-center gap-x-4 gap-y-1.5 border-t border-hairline pt-2 md:col-span-5">
              {f.sent.length > 0 && (
                <span className="flex flex-wrap items-center gap-1.5">
                  <span className="text-ink-faint">Exact requests kept in</span>
                  {f.sent.map((k) => <span key={k}>{file(k)}</span>)}
                </span>
              )}
              {f.feeds.length > 0 && (
                <span className="flex flex-wrap items-center gap-1.5">
                  <span className="text-ink-faint">Used by</span>
                  {f.feeds.map(stepChip)}
                </span>
              )}
            </div>
          )}
        </div>
      )}
    </section>
  );
}
