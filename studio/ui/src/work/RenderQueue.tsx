// Render Queue: the draft's retake requests as jobs (each with the page's estimate), the picks (takes to use, levels,
// shots tagged with a sheet), the total, a budget, and how to run them: Dry run / Run on a local studio started with a
// work folder (python -m studio.webapp --edit --work DIR), else the command to run there. While a run is going its state
// and the end of its log are read every 5 seconds.
import { Check, ClipboardCopy, LoaderCircle, Play, RefreshCw, Terminal, TriangleAlert, X } from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import { api, notHere } from '../api';
import type { Ask, Edits, FilmView, RunState } from '../types';
import { askEstimate, baseName, countPicks, cx, setItem, setShot, usd, when } from '../util';
import { Chip, Empty, PageHead, SectionTitle } from './kit';
import { AskRow } from './Retake';
import type { StageProps } from './stage';
import type { Takes } from './takes';
import { takeFrom } from './takes';

const running = (s: RunState | null) => !!s && (s.running || ['running', 'starting', 'queued'].includes(String(s.state || '')));

export function RenderQueue(p: StageProps) {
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
  const local = !!view.runs?.local && !remote;
  const base = remote || view.runs?.command || `python -m studio.webapp apply ${view.area}/${view.film} --draft --work <folder>`;
  const command = withBudget(base, budgetNum);

  useEffect(() => {
    if (nPicks && takes.state === 'idle') takes.load();
  }, [nPicks, takes]);

  // the run's state, and every 5 s while it runs
  useEffect(() => {
    if (!view.runs?.local) return;
    let alive = true;
    let timer = 0;
    const get = async () => {
      try {
        const s = await api.runStatus(view.area, view.film);
        if (!alive) return;
        setRun(s);
        if (running(s)) timer = window.setTimeout(get, 5000);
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
  }, [view.area, view.film, view.runs?.local, poll]);

  const start = async (dryRun: boolean) => {
    if (!dryRun) {
      const ok = await dialog(
        `Run ${queued.length} retake request${queued.length === 1 ? '' : 's'} and ${nPicks} pick${nPicks === 1 ? '' : 's'}?\n\n` +
          `The page's estimate is ${usd(total)}${unknown ? ` (and ${unknown} without one)` : ''}; the runner re-checks it and stops at ` +
          `${budgetNum != null ? `the budget of ${usd(budgetNum)}` : 'its own budget'}. The result is saved as the next version.`,
        { ok: 'Run' },
      );
      if (ok === null) return;
    }
    setBusy(true);
    setErr(null);
    try {
      await flush();
      const s = await api.runStart(view.area, view.film, { budget: budgetNum, dryRun });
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

  const shotOf = (t: string) => view.shots.find((s) => s.id === t || s.stills.some((x) => x.id === t))?.id;
  const goTo = (a: Ask) => () => {
    if (a.kind === 'image' || a.kind === 'video') {
      const s = shotOf(a.target);
      if (s) p.openShot(s);
    } else p.openStage(a.kind === 'speech' ? 'voice' : a.kind === 'music' ? 'score' : 'cast', a.target);
  };

  return (
    <div className="space-y-5">
      <PageHead title="Render Queue"
        hint="The retake requests and picks of this draft, as jobs. Run them on a local studio, or copy the command; each run is saved as the next version.">
        <span className="text-[12px] text-ink-muted">{queued.length} job{queued.length === 1 ? '' : 's'} · {nPicks} pick{nPicks === 1 ? '' : 's'}</span>
      </PageHead>
      {!editable && (
        <p className="rounded-md border border-hairline bg-surface px-3 py-2 text-[12px] text-ink-muted">
          Read-only: this is {view.editing ? 'a view without editing' : `version ${view.version}`}. Requests and picks are added and run on the film's latest version.
        </p>
      )}

      <section>
        <SectionTitle right={queued.length ? (
          <span className="font-mono text-[12px]">
            est. <b>{usd(total)}</b>{unknown ? ` + ${unknown} without an estimate` : ''}
          </span>
        ) : null}>Jobs: retake requests ({queued.length})</SectionTitle>
        {!queued.length && (
          <Empty>
            No retake requests. Add them on a shot's page (key frame, clip), in Dialogue & ADR (a line), Music & Mix (a cue) or
            Assets (a cast sheet).
          </Empty>
        )}
        <div className="space-y-1.5">
          {queued.map((a) => (
            <AskRow key={a.id} view={view} a={a} editable={editable} update={update} showTarget onTarget={goTo(a)}
              prompt={promptOf(view, a)} route={a.route} />
          ))}
        </div>
        {queued.length > 0 && (
          <p className="mt-1.5 text-[11px] text-ink-faint">
            Estimates are the page's: base + per second × length + per reference × references, times the takes, from the routes
            this view lists. The runner works them out again from studio/models.toml before it spends.
          </p>
        )}
      </section>

      <section>
        <SectionTitle>Picks: takes to use, levels, tags ({nPicks})</SectionTitle>
        {!picks.length && <p className="text-[13px] text-ink-faint">No picks. "Use this take" on a key frame, clip, line, cue or sheet adds one.</p>}
        {picks.length > 0 && (
          <ul className="divide-y divide-hairline rounded-lg border border-hairline bg-surface">
            {picks.map((x) => (
              <li key={x.id} className="flex flex-wrap items-center gap-2 px-3 py-1.5 text-[12px]">
                <button type="button" onClick={x.go} className="font-semibold hover:text-cinnabar">{x.what}</button>
                <span className="min-w-0 flex-1 truncate font-mono text-[11px] text-ink-muted" title={x.title}>{x.detail}</span>
                {editable && (
                  <button type="button" onClick={() => update(x.clear)} aria-label={`Clear: ${x.what}`} title="Clear"
                    className="rounded p-1 text-ink-faint hover:bg-muted hover:text-cinnabar">
                    <X size={13} />
                  </button>
                )}
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="space-y-3 rounded-lg border border-hairline bg-surface p-4">
        <div className="flex flex-wrap items-end gap-3">
          <label className="text-[12px]">
            <span className="mb-1 block font-semibold">Budget (USD)</span>
            <input type="number" min={0} step={0.5} value={budget} onChange={(e) => setBudget(e.target.value)}
              placeholder={total ? (Math.ceil(total * 1.25 * 100) / 100).toFixed(2) : '5.00'} aria-label="Budget in US dollars"
              className="w-32 rounded-md border border-hairline px-2.5 py-1.5 font-mono text-[13px] outline-none focus:border-ink-muted" />
          </label>
          <p className="max-w-md text-[11px] text-ink-faint">
            The most this run may spend on top of what the film has spent. The runner stops a request that would go past it.
          </p>
          {local && editable && (
            <div className="ml-auto flex gap-2">
              <button type="button" disabled={busy || running(run)} onClick={() => start(true)}
                className="inline-flex items-center gap-1.5 rounded-md border border-hairline bg-surface px-3 py-1.5 text-[12px] font-semibold hover:bg-muted disabled:opacity-40">
                <RefreshCw size={13} /> Dry run
              </button>
              <button type="button" disabled={busy || running(run) || (!queued.length && !nPicks)} onClick={() => start(false)}
                className="inline-flex items-center gap-1.5 rounded-md bg-cinnabar px-3.5 py-1.5 text-[12px] font-semibold text-white hover:bg-cinnabar-hover disabled:opacity-40">
                {busy ? <LoaderCircle size={13} className="animate-spin" /> : <Play size={13} />} Run
              </button>
            </div>
          )}
        </div>
        {!local && <Command command={command} remote={!!remote} />}
        {err && (
          <p className="flex items-center gap-1.5 text-[12px] text-cinnabar"><TriangleAlert size={13} /> {err}</p>
        )}
        {run && <RunPanel run={run} onOpen={reload} />}
      </section>

      {done.length > 0 && (
        <details>
          <summary className="cursor-pointer text-[12px] text-ink-muted">Done: {done.length} request{done.length === 1 ? '' : 's'} already run</summary>
          <div className="mt-2 space-y-1.5">
            {done.map((a) => <AskRow key={a.id} view={view} a={a} editable={editable} update={update} showTarget onTarget={goTo(a)} />)}
          </div>
        </details>
      )}
    </div>
  );
}

function withBudget(cmd: string, budget: number | null): string {
  if (budget == null) return cmd;
  const b = budget.toFixed(2);
  return /--budget\s+\S+/.test(cmd) ? cmd.replace(/--budget\s+\S+/, `--budget ${b}`) : `${cmd} --budget ${b}`;
}

function Command({ command, remote }: { command: string; remote: boolean }) {
  const [copied, setCopied] = useState(false);
  return (
    <div className="space-y-1.5">
      <p className="text-[12px] text-ink-muted">
        {remote ? 'This studio does not run jobs (runs need a local studio with a work folder). ' : 'Runs are made on a local studio. '}
        Run this in the repository on a machine with the model keys:
      </p>
      <div className="flex items-start gap-2 rounded-md bg-ink p-2.5">
        <Terminal size={14} className="mt-0.5 shrink-0 text-white/60" />
        <code className="min-w-0 flex-1 select-all whitespace-pre-wrap break-all font-mono text-[12px] text-white">{command}</code>
        <button type="button" aria-label="Copy the command"
          onClick={() => navigator.clipboard?.writeText(command).then(() => {
            setCopied(true);
            setTimeout(() => setCopied(false), 1500);
          }).catch(() => undefined)}
          className="inline-flex shrink-0 items-center gap-1 rounded bg-white/10 px-2 py-1 text-[11px] text-white hover:bg-white/20">
          {copied ? <Check size={12} /> : <ClipboardCopy size={12} />} {copied ? 'Copied' : 'Copy'}
        </button>
      </div>
      {!/--yes\b/.test(command) && (
        <p className="text-[11px] text-ink-faint">Without --yes it is a dry run: it prints the requests, routes and estimates and spends nothing. Add --yes to run them.</p>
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
        {!running(run) && run.version != null && !run.dryRun && (
          <button type="button" onClick={onOpen} className="ml-auto rounded-md bg-ink px-2.5 py-1 font-semibold text-white hover:bg-black">
            Open version {run.version}
          </button>
        )}
      </div>
      {log && (
        <pre className={cx('max-h-80 overflow-auto whitespace-pre-wrap break-words rounded-md bg-[#141416] p-2.5 font-mono text-[11px] leading-relaxed text-white/85')}
          aria-label="The end of the run's log" aria-live="polite">
          {log}
        </pre>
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
      if (s.shots?.length) out.push({ id: `tag:${id}`, what: `Tag ${id}'s sheet on`, detail: s.shots.join(', '), title: '',
        go: () => openStage('cast', id), clear: (e) => setItem(e, 'cast', id, { shots: undefined }) });
    }
    return out;
  }, [view, edits, takes.index, openShot, openStage]);
}

/** The prompt an ask's form starts from when it is changed here: the one sent for its target. */
function promptOf(view: FilmView, a: Ask): string | null {
  if (a.kind === 'image') {
    const st = view.shots.flatMap((s) => s.stills).find((x) => x.id === a.target) || view.shots.find((s) => s.id === a.target)?.stills[0];
    return st?.prompt || st?.written || null;
  }
  if (a.kind === 'video') {
    const c = view.shots.find((s) => s.id === a.target)?.clip;
    return c?.prompt || c?.written || null;
  }
  if (a.kind === 'music') return view.cues.find((c) => c.id === a.target)?.prompt || null;
  if (a.kind === 'sheet') {
    const c = view.cast.find((x) => x.id === a.target);
    return c?.sheet?.prompt || c?.description || null;
  }
  return null;
}

