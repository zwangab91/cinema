// Queue (the render queue): the draft's retake requests (each with the page's estimate) and the other takes chosen
// (with levels and shots tagged with a sheet), the total, a spending limit, and how to run them: Dry run / Run on a
// local studio started with a work folder (python -m studio.webapp --edit --work DIR) or, on the hosted site, on the
// studio's Cloud Run job (docs/CLOUD_RUN.md; Stop ends it). Where nothing runs them (view.runs.runner null) there is
// no Run button: the page says runs happen in a studio on your own computer, gives the command to copy, and says in
// one line how to turn runs on here.
// While a run is going its state and the end of its log are read every 5 seconds (every 10 on Cloud Run).
import { Check, ClipboardCopy, ExternalLink, LoaderCircle, Play, Square, Terminal, TriangleAlert } from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import { api, notHere } from '../api';
import { isIdentity } from '../cdl';
import type { Ask, Edits, FilmView, RunState } from '../types';
import { askEstimate, baseName, countPicks, cx, dropAsk, setItem, setShot, usd, when } from '../util';
import { Chip, Empty, PageHead, SectionTitle } from './kit';
import { Delivery } from './Delivery';
import { kindLabel, RetakeDialog } from './RetakeDialog';
import { Spend } from './Spend';
import type { StageProps } from './stage';
import type { Takes } from './takes';
import { takeFrom } from './takes';

const running = (s: RunState | null) => !!s && (s.running || ['running', 'starting', 'queued'].includes(String(s.state || '')));

export function Queue(p: StageProps) {
  const { view, edits, editable, update, takes, flush, reload, dialog } = p;
  const queued = edits.asks.filter((a) => !a.done);
  const done = edits.asks.filter((a) => a.done);
  const ests = queued.map((a) => askEstimate(view, a));
  const total = ests.reduce<number>((n, x) => n + (x || 0), 0);
  const unknown = ests.filter((x) => x == null).length;
  const picks = usePicks(view, edits, takes, p.openShot, p.openStage);
  const nPicks = countPicks(edits);
  const [budget, setBudget] = useState('');
  const budgetNum = budget.trim() && Number(budget) >= 0 ? Number(budget) : null;
  const [run, setRun] = useState<RunState | null>(null);
  const [remote, setRemote] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [poll, setPoll] = useState(0);
  const [dependents, setDependents] = useState(false);
  const local = !!view.runs?.local && !remote;
  const cloud = !!view.runs?.cloud && !remote;
  const maxBudget = run?.maxBudget ?? 50;
  const overBudget = cloud && budgetNum != null && (budgetNum <= 0 || budgetNum > maxBudget);
  const base = remote || view.runs?.command || `python -m studio.webapp apply ${view.area}/${view.film} --draft --work <folder>`;
  // the asks and picks still in the draft: the runner reads them only with --draft
  const withDraft = view.draft && !/--draft\b/.test(base) ? base.replace(/^(python -m studio\.webapp apply \S+)/, '$1 --draft') : base;
  // the limit the field suggests (its placeholder) stands in the command until one is typed, so the two agree
  const suggested = total ? Math.ceil(total * 1.25 * 100) / 100 : null;
  const command = withBudget(withDraft, budgetNum ?? suggested);

  useEffect(() => {
    if (nPicks && takes.state === 'idle') takes.load();
  }, [nPicks, takes]);

  // the run's state, and every 5 s while it runs (10 s on Cloud Run: its logs are read against a shared quota)
  const follows = !!view.runs?.local || !!view.runs?.cloud;
  const every = view.runs?.cloud ? 10000 : 5000;
  useEffect(() => {
    if (!follows) return;
    let alive = true;
    let timer = 0;
    const get = async () => {
      try {
        const s = await api.runStatus(view.area, view.film);
        if (!alive) return;
        setRun(s);
        if (running(s)) timer = window.setTimeout(get, every);
      } catch (e) {
        if (!alive) return;
        const c = notHere(e);
        if (c != null) setRemote(c || null);
        else setErr((e as Error).message);
      }
    };
    get();
    return () => {
      alive = false;
      clearTimeout(timer);
    };
  }, [view.area, view.film, follows, every, poll]);

  const start = async (dryRun: boolean) => {
    if (!dryRun) {
      const ok = await dialog(
        `Run ${queued.length} retake${queued.length === 1 ? '' : 's'} and ${nPicks} other take${nPicks === 1 ? '' : 's'}? ` +
          `About ${usd(total)}${unknown ? ` (${unknown} not priced)` : ''}; the runner checks the price again and stops at ` +
          `${budgetNum != null ? usd(budgetNum) : 'its own limit'}. The result is saved as the next version.` +
          (cloud ? ' It runs on the studio\'s Cloud Run job, which is billed to the Google Cloud project as it runs.' : ''),
        { ok: 'Run' },
      );
      if (ok === null) return;
    }
    setBusy(true);
    setErr(null);
    try {
      await flush();
      const s = await api.runStart(view.area, view.film, { budget: budgetNum, dryRun, ...(dependents ? { dependents } : {}) });
      setRun(s);
      setPoll((n) => n + 1);
    } catch (e) {
      const c = notHere(e);
      if (c != null) setRemote(c || base);
      else setErr((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const stop = async () => {
    const ok = await dialog('Stop this run? What it has made so far is not saved, and what it already spent is spent.', { ok: 'Stop' });
    if (ok === null) return;
    setBusy(true);
    setErr(null);
    try {
      setRun(await api.runStop(view.area, view.film));
      setPoll((n) => n + 1);
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const shotOf = (t: string) => view.shots.find((s) => s.id === t || s.stills.some((x) => x.id === t))?.id;
  const goTo = (a: Ask) => () => {
    if (a.kind === 'image' || a.kind === 'video') {
      const s = shotOf(a.target);
      if (s) p.openShot(s);
    } else p.openStage(a.kind === 'speech' ? 'voice' : a.kind === 'music' ? 'score' : 'cast', a.target);
  };

  const empty = !queued.length && !nPicks;
  return (
    <div className="space-y-5">
      <PageHead title="Queue" hint="Retakes and other takes you chose wait here until you run them; each run is saved as the next version." />
      {!editable && (
        <p className="text-[12px] text-ink-muted">
          You are looking at version {view.version}; requests are added and run on the film's latest version.
        </p>
      )}
      {empty && <Empty>Nothing to run yet: use "Retake…" or "Use another take" on a key frame, clip, line, cue or sheet.</Empty>}

      {queued.length > 0 && (
        <section>
          <SectionTitle right={<span className="text-[12px] text-ink-muted">about <b className="text-ink">{usd(total)}</b>{unknown ? `, ${unknown} not priced` : ''}</span>}>
            Retakes ({queued.length})
          </SectionTitle>
          <ul className="divide-y divide-hairline rounded-lg border border-hairline bg-surface">
            {queued.map((a) => (
              <JobRow key={a.id} view={view} a={a} editable={editable} update={update} onOpen={goTo(a)} />
            ))}
          </ul>
        </section>
      )}

      {picks.length > 0 && (
        <section>
          <SectionTitle>Other takes to use ({picks.length})</SectionTitle>
          <ul className="divide-y divide-hairline rounded-lg border border-hairline bg-surface">
            {picks.map((x) => (
              <li key={x.id} className="flex flex-wrap items-center gap-2 px-3 py-1.5 text-[12px]">
                <button type="button" onClick={x.go} className="font-semibold hover:text-cinnabar">{x.what}</button>
                <span className="min-w-0 flex-1 truncate text-ink-muted" title={x.title}>{x.detail}</span>
                {editable && (
                  <button type="button" onClick={() => update(x.clear)} className="rounded px-1.5 py-0.5 text-[11px] text-ink-muted hover:bg-muted hover:text-cinnabar">
                    Remove
                  </button>
                )}
              </li>
            ))}
          </ul>
        </section>
      )}

      {!empty && (
        <section className="space-y-3 rounded-lg border border-hairline bg-surface p-4">
          <div className="flex flex-wrap items-end gap-3">
            <label className="text-[12px]">
              <span className="mb-1 block font-semibold">Spend at most (USD)</span>
              <input type="number" min={0} max={cloud ? maxBudget : undefined} step={0.5} value={budget} onChange={(e) => setBudget(e.target.value)}
                placeholder={suggested != null ? suggested.toFixed(2) : '5.00'}
                className="w-28 rounded-md border border-hairline px-2.5 py-1.5 font-mono text-[13px] outline-none focus:border-ink-muted" />
            </label>
            {(local || cloud) && editable && (
              <label className="flex items-center gap-1.5 pb-1.5 text-[12px] text-ink-muted" title="Also make again what these changes make out of date: the key frames of shots tagged with a new sheet, the clips of shots with a new key frame">
                <input type="checkbox" checked={dependents} onChange={(e) => setDependents(e.target.checked)} />
                Also remake what they affect
              </label>
            )}
            {(local || cloud) && editable && (
              <div className="ml-auto flex gap-2">
                {cloud && running(run) && (
                  <button type="button" disabled={busy} onClick={stop} title="Stop the run on Cloud Run"
                    className="inline-flex items-center gap-1.5 rounded-md border border-hairline bg-surface px-3 py-1.5 text-[12px] font-semibold hover:bg-muted disabled:opacity-40">
                    <Square size={12} /> Stop
                  </button>
                )}
                <button type="button" disabled={busy || running(run) || overBudget} onClick={() => start(true)} title="Show what would run and what it costs; spends nothing"
                  className="inline-flex items-center gap-1.5 rounded-md border border-hairline bg-surface px-3 py-1.5 text-[12px] font-semibold hover:bg-muted disabled:opacity-40">
                  Dry run
                </button>
                <button type="button" disabled={busy || running(run) || overBudget} onClick={() => start(false)}
                  className="inline-flex items-center gap-1.5 rounded-md bg-cinnabar px-3.5 py-1.5 text-[12px] font-semibold text-white hover:bg-cinnabar-hover disabled:opacity-40">
                  {busy ? <LoaderCircle size={13} className="animate-spin" /> : <Play size={13} />} Run
                </button>
              </div>
            )}
          </div>
          {cloud && (
            <p className={cx('text-[12px]', overBudget ? 'text-cinnabar' : 'text-ink-faint')}>
              Runs on the studio's Cloud Run job in Google Cloud: at most {usd(maxBudget)} a run, one run of a film at a time.
              A dry run shows what would be sent and what it costs, and spends nothing.
            </p>
          )}
          {!local && !cloud && <Command command={command} none={view.runs?.runner === null || !!remote} hosted={!!view.runs?.hosted} />}
          {err && <p className="flex items-center gap-1.5 text-[12px] text-cinnabar"><TriangleAlert size={13} /> {err}</p>}
          {run && <RunPanel run={run} onOpen={reload} />}
        </section>
      )}
      {empty && run && <RunPanel run={run} onOpen={reload} />}

      {done.length > 0 && (
        <details>
          <summary className="cursor-pointer text-[12px] text-ink-muted">Already run ({done.length})</summary>
          <ul className="mt-2 divide-y divide-hairline rounded-lg border border-hairline bg-surface">
            {done.map((a) => <JobRow key={a.id} view={view} a={a} editable={editable} update={update} onOpen={goTo(a)} />)}
          </ul>
        </details>
      )}

      <div className="space-y-2 border-t border-hairline pt-4">
        <Spend view={view} />
        <Delivery view={view} openStage={p.openStage} />
      </div>
    </div>
  );
}

/** One retake request: what, with which model, about how much; Change… (the Retake dialog) and Remove. */
function JobRow({ view, a, editable, update, onOpen }: {
  view: FilmView; a: Ask; editable: boolean; update: (fn: (e: Edits) => Edits) => void; onOpen: () => void;
}) {
  const [editing, setEditing] = useState(false);
  const est = askEstimate(view, a);
  const model = view.routes.find((r) => r.id === a.route)?.name || a.route;
  return (
    <li className="flex flex-wrap items-center gap-x-3 gap-y-1 px-3 py-2 text-[12px]">
      <button type="button" onClick={onOpen} className="font-semibold hover:text-cinnabar">
        Retake {kindLabel(a.kind)} <span className="font-mono">{a.target}</span>
      </button>
      <span className="min-w-0 flex-1 truncate text-ink-muted" title={a.prompt || a.delivery || ''}>
        {model}{(a.takes || 1) > 1 ? ` · ${a.takes} takes` : ''}{a.done ? ` · ran in version ${a.done}` : ''}
      </span>
      <span className="font-mono text-ink-muted">{est != null ? `about ${usd(est)}` : ''}</span>
      {editable && !a.done && (
        <button type="button" onClick={() => setEditing(true)} className="rounded px-1.5 py-0.5 text-[11px] text-ink-muted hover:bg-muted hover:text-ink">
          Change…
        </button>
      )}
      {editable && (
        <button type="button" onClick={() => update((e) => dropAsk(e, a.id))} className="rounded px-1.5 py-0.5 text-[11px] text-ink-muted hover:bg-muted hover:text-cinnabar">
          Remove
        </button>
      )}
      {editing && (
        <RetakeDialog view={view} spec={{ kind: a.kind, target: a.target, prompt: promptOf(view, a), delivery: a.kind === 'speech' ? view.voice.find((l) => l.id === a.target)?.delivery : null, route: a.route }} existing={a}
          update={update} onClose={() => setEditing(false)} />
      )}
    </li>
  );
}

function withBudget(cmd: string, budget: number | null): string {
  if (budget == null) return cmd;
  const b = budget.toFixed(2);
  return /--budget\s+\S+/.test(cmd) ? cmd.replace(/--budget\s+\S+/, `--budget ${b}`) : `${cmd} --budget ${b}`;
}

/** The command that runs the asks on a computer with the studio. none: nothing runs them on this site, so it says where
 *  runs happen and, in one line, how to turn them on here (hosted: the Cloud Run job; a local studio: a work folder). */
function Command({ command, none, hosted }: { command: string; none: boolean; hosted: boolean }) {
  const [copied, setCopied] = useState(false);
  return (
    <div className="space-y-1.5">
      <p className="text-[12px] text-ink-muted">
        {none
          ? 'Runs happen in a studio on your own computer: copy this command and run it there, in the repository, with the model keys.'
          : 'Run this in the repository on a computer with the studio and the model keys:'}
      </p>
      <div className="flex items-start gap-2 rounded-md border border-hairline bg-[#141414] p-2.5">
        <Terminal size={14} className="mt-0.5 shrink-0 text-white/60" />
        <code className="min-w-0 flex-1 select-all whitespace-pre-wrap break-all font-code text-[12px] text-white">{command}</code>
        <button type="button" aria-label="Copy the command"
          onClick={() => navigator.clipboard?.writeText(command).then(() => {
            setCopied(true);
            setTimeout(() => setCopied(false), 1500);
          }).catch(() => undefined)}
          className="inline-flex shrink-0 items-center gap-1 rounded bg-white/10 px-2 py-1 text-[11px] text-canvas hover:bg-white/20">
          {copied ? <Check size={12} /> : <ClipboardCopy size={12} />} {copied ? 'Copied' : 'Copy'}
        </button>
      </div>
      {!/--yes\b/.test(command) && (
        <p className="text-[11px] text-ink-faint">Without --yes it is a dry run: it prints the requests, routes and estimates and spends nothing. Add --yes to run them.</p>
      )}
      {none && (
        <p className="text-[11px] text-ink-faint">
          {hosted
            ? <>To run from this site instead, set up the studio's Cloud Run job: <code className="font-code">scripts/setup_cloud_run.sh</code> (docs/CLOUD_RUN.md).</>
            : <>To run from this page instead, start the studio with a work folder: <code className="font-code">python -m studio.webapp --edit --work DIR</code>.</>}
        </p>
      )}
    </div>
  );
}

function RunPanel({ run, onOpen }: { run: RunState; onOpen: () => void }) {
  const state = run.state || (run.running ? 'running' : 'idle');
  const log = Array.isArray(run.log) ? run.log.join('\n') : run.log || '';
  const est = typeof run.estimate === 'number' ? run.estimate : run.estimate?.total;
  const exit = run.exit ?? run.code;
  const ok = state === 'done' || state === 'finished' || exit === 0;
  return (
    <div className="space-y-2 border-t border-hairline pt-3">
      <div className="flex flex-wrap items-center gap-2 text-[12px]">
        <span className="font-semibold">Run</span>
        <Chip tone={running(run) ? 'amber' : ok ? 'leaf' : state === 'idle' ? undefined : 'red'}>
          {running(run) && <LoaderCircle size={10} className="animate-spin" />} {state}{run.dryRun ? ' · dry run' : ''}
        </Chip>
        {run.started && <span className="text-ink-faint">started {when(run.started)}</span>}
        {run.finished && <span className="text-ink-faint">· finished {when(run.finished)}</span>}
        {exit != null && <span className="text-ink-faint">· exit {exit}</span>}
        {est != null && <span className="font-mono text-ink-muted">· the runner's estimate {usd(est)}</span>}
        {run.error && <span className="text-cinnabar">{run.error}</span>}
        {run.phase && running(run) && <span className="text-ink-faint">· on Cloud Run, {run.phase}</span>}
        {run.url && (
          <a href={run.url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-ink-muted hover:text-cinnabar">
            <ExternalLink size={11} /> {run.execution || 'the execution'} in Google Cloud
          </a>
        )}
        {!running(run) && run.version != null && !run.dryRun && (
          <button type="button" onClick={onOpen} className="ml-auto rounded-md bg-ink px-2.5 py-1 font-semibold text-canvas hover:bg-white">
            Open version {run.version}
          </button>
        )}
      </div>
      {!running(run) && state !== 'idle' && <RunOutcome run={run} />}
      {log && (
        <pre className={cx('max-h-80 overflow-auto whitespace-pre-wrap break-words rounded-md bg-[#141416] p-2.5 font-code text-[11px] leading-relaxed text-white/85')}
          aria-label="The end of the run's log" aria-live="polite">
          {log}
        </pre>
      )}
    </div>
  );
}

/** What a finished run did, in sentences: saved or not, what failed, what was left out. */
function RunOutcome({ run }: { run: RunState }) {
  const lines: { tone: 'ok' | 'warn' | 'bad'; text: string }[] = [];
  if (run.cancelled) lines.push({ tone: 'warn', text: 'Stopped before it ended: what it made is not saved.' });
  else if (run.refused) lines.push({ tone: 'bad', text: run.refused });
  if (run.message && !run.cancelled && run.message !== run.refused) lines.push({ tone: 'bad', text: `Cloud Run: ${run.message}` });
  if (run.nothing) lines.push({ tone: 'warn', text: 'Nothing was run: no request was sent and nothing was picked, levelled or tagged, so no version was saved.' });
  if (run.failedAt) lines.push({ tone: 'bad', text: `Stopped at ${run.failedAt}.${run.version != null ? ' What was paid for is saved in the new version.' : ''}` });
  if (run.notSaved) lines.push({ tone: 'bad', text: `Not saved: ${run.notSaved}` });
  if (run.version != null && !run.dryRun) lines.push({ tone: 'ok', text: `Saved as version ${run.version}${run.from != null ? `, from version ${run.from}` : ''}${run.label ? `: ${run.label}` : ''}.` });
  const skipped = run.skipped || [];
  const notRun = run.notRun || [];
  if (!lines.length && !skipped.length && !notRun.length) return null;
  return (
    <div className="space-y-1 text-[12px]">
      {lines.map((l, i) => (
        <p key={i} className={l.tone === 'ok' ? 'text-leaf' : l.tone === 'bad' ? 'text-cinnabar' : 'text-ink-muted'}>{l.text}</p>
      ))}
      {skipped.length > 0 && (
        <details open={skipped.length <= 3}>
          <summary className="cursor-pointer text-amber">{skipped.length} request{skipped.length === 1 ? '' : 's'} left out (still in the queue)</summary>
          <ul className="mt-1 list-disc space-y-0.5 pl-5 text-ink-muted">
            {skipped.map((x, i) => <li key={i}>{x.ask ? <span className="font-mono">{x.ask}: </span> : null}{x.why}</li>)}
          </ul>
        </details>
      )}
      {notRun.length > 0 && (
        <p className="text-ink-muted">
          Not run here: {notRun.join(', ')} (the studio machine's own models make these; see Files for the steps).
        </p>
      )}
    </div>
  );
}

interface PickRow { id: string; what: string; detail: string; title: string; go: () => void; clear: (e: Edits) => Edits }

/** Every pick in the record, each with where its take was made (from the takes index, once loaded). */
function usePicks(view: FilmView, edits: Edits, takes: Takes, openShot: (id: string) => void, openStage: StageProps['openStage']): PickRow[] {
  return useMemo(() => {
    const out: PickRow[] = [];
    const from = new Map<string, string>();
    for (const refs of Object.values(takes.index?.slots || {})) for (const r of refs) from.set(r.key, takeFrom(view, r));
    const use = (key: string) => `use ${baseName(key)}${from.has(key) ? ` (${from.get(key)})` : ''}`;
    for (const [sid, s] of Object.entries(edits.shots)) {
      if (s.still_pick)
        out.push({ id: `still:${sid}`, what: `Key frame of ${sid}`, detail: use(s.still_pick), title: s.still_pick,
          go: () => openShot(sid), clear: (e) => setShot(e, sid, { still_pick: undefined }) });
      if (s.clip_pick)
        out.push({ id: `clip:${sid}`, what: `Clip of ${sid}`, detail: use(s.clip_pick), title: s.clip_pick,
          go: () => openShot(sid), clear: (e) => setShot(e, sid, { clip_pick: undefined }) });
      if (s.grade)
        out.push({ id: `grade:${sid}`, what: `Grade of ${sid}`, detail: isIdentity(s.grade) ? 'no grade' : 'a new grade (rebuilds the film)', title: '',
          go: () => openShot(sid), clear: (e) => setShot(e, sid, { grade: undefined }) });
    }
    for (const [id, s] of Object.entries(edits.voice))
      if (s.pick) out.push({ id: `voice:${id}`, what: `Line ${id}`, detail: use(s.pick), title: s.pick,
        go: () => openStage('voice', id), clear: (e) => setItem(e, 'voice', id, { pick: undefined }) });
    for (const [id, s] of Object.entries(edits.cues)) {
      if (s.pick) out.push({ id: `cue:${id}`, what: `Cue ${id}`, detail: use(s.pick), title: s.pick,
        go: () => openStage('score', id), clear: (e) => setItem(e, 'cues', id, { pick: undefined }) });
      if (s.gain != null) {
        const was = view.cues.find((c) => c.id === id)?.gain;
        out.push({ id: `gain:${id}`, what: `Level of ${id}`, detail: `${s.gain} dB${was != null ? ` (was ${was} dB)` : ''}`, title: '',
          go: () => openStage('score', id), clear: (e) => setItem(e, 'cues', id, { gain: undefined }) });
      }
    }
    for (const [id, s] of Object.entries(edits.cast)) {
      if (s.pick) out.push({ id: `sheet:${id}`, what: `Sheet of ${id}`, detail: use(s.pick), title: s.pick,
        go: () => openStage('cast', id), clear: (e) => setItem(e, 'cast', id, { pick: undefined }) });
      if (s.shots) out.push({ id: `tag:${id}`, what: `Tag ${id}'s sheet on`, detail: s.shots.length ? s.shots.join(', ') : 'no shots', title: '',
        go: () => openStage('cast', id), clear: (e) => setItem(e, 'cast', id, { shots: undefined }) });
    }
    return out;
  }, [view, edits, takes.index, openShot, openStage]);
}

/** The prompt an ask's form starts from when it is changed here: the one sent for its target. */
function promptOf(view: FilmView, a: Ask): string | null {
  if (a.kind === 'image') {
    const st = view.shots.flatMap((s) => s.stills).find((x) => x.id === a.target) || view.shots.find((s) => s.id === a.target)?.stills[0];
    return st?.written || st?.prompt || null;
  }
  if (a.kind === 'video') {
    const c = view.shots.find((s) => s.id === a.target)?.clip;
    return c?.written || c?.prompt || null;
  }
  if (a.kind === 'music') return view.cues.find((c) => c.id === a.target)?.prompt || null;
  if (a.kind === 'sheet') {
    const c = view.cast.find((x) => x.id === a.target);
    return c?.sheet?.written || c?.sheet?.prompt || c?.description || null;
  }
  return null;
}

