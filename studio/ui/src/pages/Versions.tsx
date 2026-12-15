// A film's versions as a line, newest first: the draft on top, each version with where its content came from
// (the one before, an older version it continued from or restored, an experiment promoted into it), and the
// experiments that branch from it. Open any version, continue from it, restore it, promote an experiment, lock.
import { ArrowUpRight, CircleDot, Eye, GitBranch, GitMerge, LoaderCircle, Lock, LockOpen, RotateCcw } from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import { api, ApiError } from '../api';
import type { Area, ExperimentBranch, Me, VersionRow, Versions as V } from '../types';
import type { Route } from '../util';
import { bytes, clock, cx, when } from '../util';
import { useAsk } from '../ask';

export function Versions({ me, area, film, go }: { me: Me; area: Area; film: string; go: (r: Route) => void }) {
  const [v, setV] = useState<V | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [ask, asking] = useAsk();
  const load = useCallback(() => {
    api.versions(area, film).then(setV).catch((e) => setErr(e.message));
  }, [area, film]);
  useEffect(load, [load]);

  const run = async (fn: () => Promise<string | void>) => {
    setBusy(true);
    setNotice(null);
    try {
      const msg = await fn();
      if (msg) setNotice(msg);
      load();
    } catch (e) {
      setNotice((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  const open = (version: number | null, a: Area = area, f: string = film) =>
    go({ page: 'film', area: a, film: f, version, stage: 'screening', shot: null, t: null });
  const continueFrom = (n: number) =>
    run(async () => {
      try {
        await api.continueFrom(area, film, n);
      } catch (e) {
        const er = e as ApiError;
        if (er.status === 409 && er.body?.draftOpen) {
          if ((await ask(`${er.message}\n\nReplace them?`, { ok: 'Replace' })) === null) return;
          await api.continueFrom(area, film, n, true);
        } else throw e;
      }
      open(null);
    });
  const restore = (n: number) =>
    run(async () => {
      if ((await ask(`Save version ${n} again, as version ${(v?.latest || 0) + 1}? Nothing is deleted.`, { ok: 'Restore' })) === null) return;
      const r = await api.restore(area, film, n);
      return `Version ${n} is now version ${r.version}.`;
    });
  const promote = (e: ExperimentBranch, n?: number) =>
    run(async () => {
      if ((await ask(`Make ${e.film}${n ? ` version ${n}` : ''} the next version of ${film}? Its files are used as they are, nothing is copied.`, { ok: 'Promote' })) === null) return;
      const r = await api.promote(e.film, { version: n, target: film });
      return `${e.film} is now ${r.area}/${r.film} version ${r.version}.`;
    });
  const promoteSelf = (n?: number) =>
    run(async () => {
      const target = v?.origin?.area === 'films' ? v.origin.film
        : await ask('The film this experiment becomes the next version of (its id in films/):', { ok: 'Next', input: '' });
      if (!target || (await ask(`Make ${film}${n ? ` version ${n}` : ''} the next version of films/${target}?`, { ok: 'Promote' })) === null) return;
      const r = await api.promote(film, { version: n, target });
      return `Now films/${r.film} version ${r.version}.`;
    });

  if (err) return <p className="p-10 text-center text-cinnabar">{err}</p>;
  if (!v)
    return (
      <div className="flex justify-center p-16 text-ink-faint">
        <LoaderCircle className="animate-spin" />
      </div>
    );
  return (
    <div className="mx-auto max-w-[1100px] px-6 py-8">
      {asking}
      <div className="flex flex-wrap items-end gap-3">
        <div>
          <div className="text-[12px] text-ink-faint">{area}</div>
          <h1 className="font-mono text-2xl font-semibold">{film}</h1>
          {v.origin && (
            <p className="mt-1 inline-flex items-center gap-1 text-[12px] text-ink-muted">
              <GitBranch size={12} /> started from{' '}
              <button type="button" className="font-mono underline" onClick={() => go({ page: 'versions', area: v.origin!.area, film: v.origin!.film })}>
                {v.origin.area}/{v.origin.film}@{v.origin.version}
              </button>
              {v.promotedAs.length > 0 && ` · promoted as ${v.promotedAs.map((p) => `v${p.version}`).join(', ')}`}
            </p>
          )}
        </div>
        <div className="ml-auto flex gap-2">
          {me.canEdit && (
            <button type="button" disabled={busy} onClick={() => run(async () => {
              await api.lock(area, film, !v.locked);
              return v.locked ? 'Unlocked.' : `Locked as Golden Master at version ${v.latest}.`;
            })}
              className="inline-flex items-center gap-1.5 rounded-md border border-hairline bg-surface px-3 py-1.5 text-[12px] font-semibold hover:bg-muted disabled:opacity-50">
              {v.locked ? <LockOpen size={14} /> : <Lock size={14} />} {v.locked ? 'Unlock' : 'Lock as Golden Master'}
            </button>
          )}
          {me.canEdit && area === 'experiments' && !me.demo && (
            <button type="button" disabled={busy} onClick={() => promoteSelf()}
              className="inline-flex items-center gap-1.5 rounded-md bg-ink px-3 py-1.5 text-[12px] font-semibold text-white disabled:opacity-50">
              <GitMerge size={14} /> Promote into its film
            </button>
          )}
          <button type="button" onClick={() => open(null)}
            className="rounded-md bg-cinnabar px-3 py-1.5 text-[12px] font-semibold text-white hover:bg-cinnabar-hover">
            Open {v.draft ? 'the draft' : 'the latest'}
          </button>
        </div>
      </div>
      {v.locked && (
        <p className="mt-3 inline-flex items-center gap-1.5 rounded-md bg-ink px-2.5 py-1 text-[12px] text-white">
          <Lock size={12} /> Locked as Golden Master: no new version from the site until it is unlocked.
        </p>
      )}
      {notice && <p className="mt-3 rounded-md border border-hairline bg-surface px-3 py-2 text-[13px] text-ink-muted">{notice}</p>}

      <ol className="relative mt-6 border-l-2 border-hairline pl-6">
        {v.draft && (
          <li className="relative mb-4">
            <span className="absolute -left-[33px] top-3 h-4 w-4 rounded-full border-2 border-dashed border-amber bg-canvas" />
            <div className="rounded-lg border border-dashed border-amber/60 bg-amber/5 p-3">
              <div className="flex flex-wrap items-center gap-2">
                <CircleDot size={14} className="text-amber" />
                <span className="font-semibold">Unsaved notes</span>
                <span className="text-[12px] text-ink-muted">on version {v.draft.base}{v.draft.from ? `, from version ${v.draft.from}` : ''} · {when(v.draft.saved)}</span>
                {v.draft.stale && <span className="rounded-full bg-amber/20 px-2 py-0.5 text-[11px] text-amber">a newer version was saved since</span>}
                <button type="button" onClick={() => open(null)} className="ml-auto text-[12px] font-semibold underline">Open</button>
              </div>
              {v.draft.what && <p className="mt-1 text-[13px] text-ink-muted">{v.draft.what}</p>}
            </div>
          </li>
        )}
        {v.versions.map((r) => (
          <Row key={r.version} r={r} here={`${v.area}/${v.film}`} latest={v.latest} me={me} busy={busy} onOpen={() => open(r.version === v.latest ? null : r.version)}
            onContinue={() => continueFrom(r.version)} onRestore={() => restore(r.version)}
            onParent={(ref) => go({ page: 'versions', area: ref.area as Area, film: ref.film })} />
        ))}
      </ol>

      {v.experiments.length > 0 && (
        <section className="mt-10">
          <h2 className="mb-3 font-display text-xl font-semibold">Experiments from this film</h2>
          <div className="space-y-3">
            {v.experiments.map((e) => (
              <details key={e.film} className="rounded-lg border border-hairline bg-surface">
                <summary className="flex cursor-pointer flex-wrap items-center gap-2 px-3 py-2.5">
                  <GitBranch size={14} className="text-cinnabar" />
                  <span className="font-mono text-[13px] font-semibold">{e.film}</span>
                  <span className="text-[12px] text-ink-faint">
                    from v{e.from?.version} · {e.versions} version{e.versions > 1 ? 's' : ''} · {when(e.latest.saved)}
                  </span>
                  {e.promotedAs.length > 0 && (
                    <span className="rounded-full bg-leaf/10 px-2 py-0.5 text-[11px] text-leaf">
                      promoted as {e.promotedAs.map((p) => `v${p.version}`).join(', ')}
                    </span>
                  )}
                  <span className="ml-auto flex gap-2">
                    <button type="button" onClick={(ev) => { ev.preventDefault(); open(null, 'experiments', e.film); }}
                      className="rounded-md border border-hairline px-2.5 py-1 text-[12px] font-semibold hover:bg-muted">Open</button>
                    {me.canEdit && !e.promoted && (
                      <button type="button" disabled={busy || v.locked} onClick={(ev) => { ev.preventDefault(); promote(e); }}
                        className="inline-flex items-center gap-1 rounded-md bg-ink px-2.5 py-1 text-[12px] font-semibold text-white disabled:opacity-40">
                        <GitMerge size={12} /> Promote
                      </button>
                    )}
                  </span>
                </summary>
                <ol className="border-t border-hairline">
                  {e.history.map((h) => (
                    <li key={h.version} className="flex flex-wrap items-center gap-3 px-3 py-1.5 text-[12px] odd:bg-canvas">
                      <span className="w-10 font-mono font-semibold">v{h.version}</span>
                      <span className="min-w-0 flex-1 truncate text-ink-muted">{h.label ? `«${h.label}» ` : ''}{h.what}</span>
                      <span className="font-mono text-[11px] text-ink-faint">{when(h.saved)}</span>
                      <button type="button" className="text-ink-muted hover:text-ink" title="Open this version"
                        onClick={() => open(h.version === e.latest.version ? null : h.version, 'experiments', e.film)}>
                        <Eye size={14} />
                      </button>
                    </li>
                  ))}
                </ol>
              </details>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}

function Row({ r, here, latest, me, busy, onOpen, onContinue, onRestore, onParent }: {
  r: VersionRow; here: string; latest: number; me: Me; busy: boolean; onOpen: () => void; onContinue: () => void; onRestore: () => void;
  onParent: (ref: { area: string; film: string }) => void;
}) {
  const parent = r.parent ? /^(films|experiments)\/([^@]+)@(\d+)$/.exec(r.parent) : null;
  // promoted: the version's parent is another film's (an experiment's) version, not this film's own
  const promoted = !!parent && `${parent[1]}/${parent[2]}` !== here;
  return (
    <li className="relative mb-3">
      <span className={cx('absolute -left-[33px] top-3.5 h-4 w-4 rounded-full border-2 bg-canvas',
        r.version === latest ? 'border-cinnabar bg-cinnabar' : 'border-ink-faint')} />
      <div className="rounded-lg border border-hairline bg-surface p-3">
        <div className="flex flex-wrap items-center gap-2">
          <span className="font-display text-lg font-semibold">Version {r.version}</span>
          {r.version === latest && <span className="rounded-full bg-cinnabar/10 px-2 py-0.5 text-[11px] font-semibold text-cinnabar">latest</span>}
          {r.label && <span className="rounded-full bg-muted px-2 py-0.5 text-[12px] font-semibold">«{r.label}»</span>}
          {promoted && (
            <button type="button" onClick={() => onParent({ area: parent![1], film: parent![2] })}
              className="inline-flex items-center gap-1 rounded-full bg-leaf/10 px-2 py-0.5 text-[11px] text-leaf">
              <GitMerge size={11} /> promoted from {parent![2]}@{parent![3]}
            </button>
          )}
          {r.restoredFrom && <span className="inline-flex items-center gap-1 rounded-full bg-amber/10 px-2 py-0.5 text-[11px] text-amber"><RotateCcw size={11} /> from version {r.restoredFrom}</span>}
          {r.basedOn && <span className="rounded-full bg-amber/10 px-2 py-0.5 text-[11px] text-amber">on version {r.basedOn}</span>}
          <span className="ml-auto font-mono text-[11px] text-ink-faint">{when(r.saved)} · {r.by}</span>
        </div>
        <p className="mt-1 text-[13px] text-ink-muted">{r.what}</p>
        {r.note && <p className="mt-1 text-[12px] italic text-ink-faint">{r.note}</p>}
        <div className="mt-2 flex flex-wrap items-center gap-2">
          <span className="font-mono text-[11px] text-ink-faint">
            {r.shots ? `${r.shots} shots · ` : ''}{r.seconds ? `${clock(r.seconds)} · ` : ''}{r.files} files · {r.renders} renders · {bytes(r.bytes)}
            {r.commit ? ` · code ${r.commit.slice(0, 7)}` : ''}
          </span>
          <span className="ml-auto flex gap-1.5">
            <button type="button" onClick={onOpen}
              className="inline-flex items-center gap-1 rounded-md border border-hairline px-2.5 py-1 text-[12px] font-semibold hover:bg-muted">
              <ArrowUpRight size={12} /> Open
            </button>
            {me.canEdit && r.version !== latest && (
              <>
                <button type="button" disabled={busy} onClick={onContinue} title="A draft holding this version: change notes, then Save Version"
                  className="inline-flex items-center gap-1 rounded-md border border-hairline px-2.5 py-1 text-[12px] font-semibold hover:bg-muted disabled:opacity-50">
                  <GitBranch size={12} /> Continue from
                </button>
                <button type="button" disabled={busy} onClick={onRestore} title="Save this version again as the newest, at once"
                  className="inline-flex items-center gap-1 rounded-md border border-hairline px-2.5 py-1 text-[12px] font-semibold hover:bg-muted disabled:opacity-50">
                  <RotateCcw size={12} /> Restore
                </button>
              </>
            )}
          </span>
        </div>
      </div>
    </li>
  );
}
