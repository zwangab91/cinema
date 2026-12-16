// The head of each pipeline step (Paperwing's pattern: "Step 03 · 41/62 frames", the name, one sentence, "Next: …")
// and its strip, one line: the steps it is made from, the model, what it makes, the steps that use it. Opened, the
// strip shows each input's file, the files made and where the exact requests are kept. A file opens in Files.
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
    <div className="space-y-2 border-b border-hairline pb-3">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
        <h2 className="font-display text-[26px] font-semibold leading-none">
          <span className="mr-2 font-mono text-[14px] font-medium text-ink-faint">{m.n}</span>{m.label}
        </h2>
        {c && (
          <span className={cx('inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-[12px] tabular-nums',
            c.done ? 'border-leaf/40 text-leaf' : 'border-hairline text-ink-muted')}>
            {c.done ? <Check size={11} strokeWidth={3} /> : <span className="h-1.5 w-1.5 rounded-full bg-amber" aria-hidden />}
            {c.text}
          </span>
        )}
        <div className="ml-auto flex flex-wrap items-center gap-2">
          {children}
          {next && (
            <button type="button" onClick={() => { p.openStage(next.id); window.scrollTo(0, 0); }}
              className="inline-flex items-center gap-1.5 rounded-md border border-hairline bg-surface px-3 py-1.5 text-[12.5px] font-semibold text-ink hover:bg-muted">
              Next: {next.n} {next.label} <ArrowRight size={13} />
            </button>
          )}
        </div>
      </div>
      <p className="max-w-3xl text-[13px] leading-relaxed text-ink-muted">{m.blurb}</p>
      <Flow step={step} view={p.view} openStage={p.openStage} />
    </div>
  );
}

// the files and requests behind a step: shown or not, per step, in this browser; folded at first
const SHOW = (step: StepId) => `cinema.flow2.${step}`;

/** One line, "from (steps) → model → what it makes · used by (steps)"; opened, the files each comes from and goes to. */
export function Flow({ step, view, openStage }: { step: StepId; view: FilmView; openStage: StageProps['openStage'] }) {
  const f = pipelineOf(step);
  const [open, setOpen] = useState(() => {
    try {
      return localStorage.getItem(SHOW(step)) === 'open';
    } catch {
      return false;
    }
  });
  const toggle = () => {
    setOpen(!open);
    try {
      localStorage.setItem(SHOW(step), open ? 'closed' : 'open');
    } catch { /* private mode */ }
  };
  const have = new Set(view.records.map((r) => r.key));
  const file = (key?: string) => key && (
    have.has(key)
      ? (
        <button type="button" onClick={() => openStage('files', key)} title={`Open ${key} in Files`}
          className="inline-flex items-center gap-1 rounded border border-hairline bg-canvas px-1.5 py-px font-code text-[11px] text-ink-muted hover:border-ink-muted hover:text-ink">
          <FileText size={10} /> {key}
        </button>
      )
      : <span className="rounded bg-muted px-1.5 py-px font-code text-[11px] text-ink-faint">{key}</span>
  );
  const stepChip = (id: StepId) => (
    <button key={id} type="button" onClick={() => { openStage(id); window.scrollTo(0, 0); }}
      className="rounded-full border border-hairline bg-surface px-2 py-px text-[11px] font-semibold text-ink-muted hover:border-ink-muted hover:text-ink">
      {STEP_NUMBER[id]} {STEP_NAME[id]}
    </button>
  );
  const from = [...new Set(f.reads.map((r) => r.from).filter((x): x is StepId => !!x && x !== step))];
  return (
    <section aria-label="How this step is made" className="text-[12px]">
      <div className="flex flex-wrap items-center gap-x-1.5 gap-y-1 text-ink-faint">
        {from.length > 0 && <>From {from.map(stepChip)}<ArrowRight size={12} aria-hidden /></>}
        <span className="text-ink-muted">{f.does}</span>
        <ArrowRight size={12} aria-hidden />
        <span className="text-ink-muted">{f.gives}</span>
        {f.feeds.length > 0 && <><span className="ml-2">Used by</span>{f.feeds.map(stepChip)}</>}
        <button type="button" onClick={toggle} aria-expanded={open}
          className="ml-auto inline-flex items-center gap-1 text-ink-muted hover:text-ink">
          {open ? <ChevronDown size={12} /> : <ChevronRight size={12} />} Files and requests
        </button>
      </div>
      {open && (
        <div className="mt-2 grid gap-3 rounded-lg border border-hairline bg-surface p-3 md:grid-cols-[minmax(0,1.4fr)_auto_minmax(0,0.8fr)_auto_minmax(0,1fr)] md:items-center">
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
          {f.sent.length > 0 && (
            <div className="flex flex-wrap items-center gap-1.5 border-t border-hairline pt-2 md:col-span-5">
              <span className="text-ink-faint">Exact requests kept in</span>
              {f.sent.map((k) => <span key={k}>{file(k)}</span>)}
            </div>
          )}
        </div>
      )}
    </section>
  );
}
