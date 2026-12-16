// A film at work: the rail (the pipeline's numbered steps, then Queue and Files, then the shots, then the Google Cloud
// panel with Sync and Browse), the page, and the banners that say what is on screen (an older version, a draft from
// one, a newer version saved since, a locked film). On narrow screens the rail is a row of tabs above the page and the
// panel is one row.
import { Check, GitBranch, LoaderCircle, Lock, TriangleAlert, Undo2 } from 'lucide-react';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { api, ApiError } from '../api';
import type { Area, FilmView, Me } from '../types';
import type { Route, Stage } from '../util';
import { cx, href, VERDICT_STYLE, when } from '../util';
import { ShotPage } from '../work/ShotPage';
import type { StageProps } from '../work/stage';
import { placeOf, PLACES } from '../work/stages';
import { useTakes } from '../work/takes';
import { useDraft } from '../work/useDraft';
import { useAsk } from '../ask';
import { CloudPanel, LibraryModal, SyncDialog } from './Cloud';

interface Props {
  me: Me;
  area: Area;
  film: string;
  version: number | null;
  stage: Stage;
  shot: string | null;
  t: number | null;
  item?: string | null;
  go: (r: Route, replace?: boolean) => void;
}

const RAIL = PLACES.filter((x) => !x.minor);
const MINOR = PLACES.filter((x) => x.minor);

export function Workspace({ me, area, film, version, stage, shot, t, item = null, go }: Props) {
  const [view, setView] = useState<FilmView | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [ask, asking] = useAsk();
  const [tick, setTick] = useState(0);
  const reload = useCallback(() => setTick((x) => x + 1), []);
  useEffect(() => {
    let alive = true;
    setErr(null);
    api.film(area, film, version)
      .then((v) => alive && setView(v))
      .catch((e) => alive && setErr(e.message));
    return () => {
      alive = false;
    };
  }, [area, film, version, tick]);

  const editable = !!view && view.editing && me.canEdit;
  const d = useDraft(view, editable);
  const takes = useTakes(area, film, view?.latest ?? 0, view?.version ?? null);
  const [saveOpen, setSaveOpen] = useState(false);
  const [browse, setBrowse] = useState(false);
  const [synced, setSynced] = useState<number | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [stale, setStale] = useState<{ base: number; latest: number } | null>(null);
  const nav = (patch: Partial<Extract<Route, { page: 'film' }>>, replace = false) =>
    go({ page: 'film', area, film, version, stage, shot, t, ...patch }, replace);
  const openShot = (id: string) => nav({ stage: 'shot', shot: id, t: null });
  const filmAt = (x: number) => nav({ stage: 'screening', t: x, shot: null });
  const openStage = (s: Stage, it: string | null = null) => nav({ stage: s, shot: null, item: it });
  const setItem = (it: string | null) => nav({ item: it }, true);
  // the frame on screen stays in the address (a link to it, and a reload, open the same frame)
  const onTime = useCallback(
    (x: number) => history.replaceState(null, '', href({ page: 'film', area, film, version, stage: 'screening', shot: null, t: x })),
    [area, film, version],
  );

  const act = async (what: string, fn: () => Promise<void>) => {
    setBusy(what);
    setNotice(null);
    try {
      await fn();
    } catch (e) {
      setNotice((e as Error).message);
    } finally {
      setBusy(null);
    }
  };
  const commit = (label: string, opts: { force?: boolean; rebase?: boolean } = {}) =>
    act('commit', async () => {
      const gen = await d.flush();
      try {
        const r = await api.commit(area, film, { label, draftGen: gen, ...opts });
        setSaveOpen(false);
        setStale(null);
        if (r.changed) setSynced(r.version);
        else setNotice('Nothing to sync: no unsynced edits.');
        reload();
      } catch (e) {
        const er = e as ApiError;
        if (er.status === 409 && er.body?.stale) {
          setStale({ base: Number(er.body.base), latest: Number(er.body.latest) });
          return;
        }
        throw e;
      }
    });
  const discard = () =>
    act('discard', async () => {
      if ((await ask('Discard the unsynced edits? The film goes back to its latest version.', { ok: 'Discard' })) === null) return;
      const gen = await d.flush().catch(() => d.draftGen());
      await api.discard(area, film, gen);
      reload();
    });
  const continueFrom = (v: number) =>
    act('continue', async () => {
      try {
        await api.continueFrom(area, film, v);
      } catch (e) {
        const er = e as ApiError;
        if (er.status === 409 && er.body?.draftOpen) {
          if ((await ask(`${er.message}\n\nReplace them?`, { ok: 'Replace' })) === null) return;
          await api.continueFrom(area, film, v, true);
        } else throw e;
      }
      go({ page: 'film', area, film, version: null, stage, shot, t: null });
    });

  const current = useMemo(() => (view && shot ? view.shots.find((s) => s.id === shot) || null : null), [view, shot]);
  const place = placeOf(stage);
  const Page = stage === 'shot' ? null : place?.page ?? null;

  if (err)
    return (
      <div className="mx-auto max-w-xl p-10 text-center">
        <TriangleAlert className="mx-auto mb-2 text-cinnabar" />
        <p>{err}</p>
      </div>
    );
  if (!view)
    return (
      <div className="flex justify-center p-16 text-ink-faint">
        <LoaderCircle className="animate-spin" />
      </div>
    );

  const old = !view.editing;
  const draft = d.draft;
  const stateText = {
    clean: draft ? `Edits kept in the draft · ${when(draft.saved)}` : 'No unsynced edits',
    pending: 'Writing…',
    saving: 'Keeping in the draft…',
    saved: 'Kept in the draft',
    error: `Not kept: ${d.error}`,
    conflict: d.error || 'Changed in another window',
  }[d.state];
  const panel = {
    me, view, dirty: !!draft || d.state === 'pending' || d.state === 'saving' || d.state === 'saved', busy: !!busy,
    state: stateText, warn: d.state === 'error' || d.state === 'conflict', synced,
    onSync: () => setSaveOpen(true), onBrowse: () => setBrowse(true), onDiscard: discard,
    onHistory: () => go({ page: 'versions', area, film }),
  };
  const goPlace = (id: Stage) => {
    nav({ stage: id, shot: null, item: null });
    window.scrollTo(0, 0);
  };

  return (
    <div className="mx-auto flex max-w-[1600px] gap-6 px-4 py-5 lg:px-6">
      {asking}
      {/* rail: the pipeline's steps, Queue and Files, the shots, then Google Cloud */}
      <aside className="sticky top-[76px] hidden h-[calc(100vh-92px)] w-[256px] shrink-0 flex-col overflow-y-auto rounded-lg bg-muted/60 lg:flex">
        <nav aria-label="Pipeline" className="shrink-0 p-2">
          <div className="px-1.5 pb-1 text-[10px] font-semibold uppercase tracking-wide text-ink-faint">Pipeline</div>
          <ol className="space-y-0.5">
            {RAIL.map((x) => {
              const on = place?.id === x.id;
              const m = x.metric(view, d.edits);
              return (
                <li key={x.id}>
                  <button type="button" aria-current={on ? 'page' : undefined} onClick={() => goPlace(x.id)}
                    className={cx('flex w-full items-center gap-2 rounded-md border px-2 py-1.5 text-left focus-visible:outline-2 focus-visible:outline-cinnabar',
                      on ? 'border-hairline bg-surface text-ink shadow-sm' : 'border-transparent text-ink-muted hover:bg-surface/60 hover:text-ink')}>
                    <span className={cx('flex h-6 w-6 shrink-0 items-center justify-center rounded-full font-mono text-[10.5px] font-semibold',
                      m?.done ? 'bg-leaf/15 text-leaf' : on ? 'bg-cinnabar text-white' : 'bg-surface text-ink-muted')}>
                      {m?.done && !on ? <Check size={12} /> : x.step?.n}
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="flex items-baseline justify-between gap-2">
                        <span className="truncate text-[13px] font-medium">{x.label}</span>
                        {m && <span className={cx('shrink-0 text-[10.5px] tabular-nums', m.done ? 'text-leaf' : 'text-ink-faint')}>{m.text}</span>}
                      </span>
                      <span className="block truncate text-[10.5px] text-ink-faint">{x.sub}</span>
                    </span>
                  </button>
                </li>
              );
            })}
          </ol>
          <div className="mt-1.5 flex gap-1 border-t border-hairline px-0.5 pt-1.5">
            {MINOR.map((x) => {
              const m = x.metric(view, d.edits);
              return (
                <button key={x.id} type="button" onClick={() => goPlace(x.id)} title={x.sub} aria-current={place?.id === x.id ? 'page' : undefined}
                  className={cx('inline-flex flex-1 items-center justify-center gap-1.5 rounded-md px-2 py-1 text-[12px]',
                    place?.id === x.id ? 'bg-surface font-semibold text-ink shadow-sm' : 'text-ink-muted hover:bg-surface/60 hover:text-ink')}>
                  <x.icon size={12} /> {x.label}
                  {m && x.id === 'queue' && <span className="rounded-full bg-amber/15 px-1.5 text-[10px] text-amber">{m.text.split(' ')[0]}</span>}
                </button>
              );
            })}
          </div>
        </nav>
        <div className="border-t border-hairline px-3 pb-1 pt-2 text-[10px] font-semibold uppercase tracking-wide text-ink-faint">
          Shots
        </div>
        {/* the shots scroll on their own; when the window is too short for them all, the rail scrolls instead, so the
            Google Cloud panel is never cut off */}
        <div className="min-h-[88px] flex-1 overflow-y-auto px-2 pb-3">
          {view.acts.map((a) => (
            <div key={a.id} className="mb-1.5">
              <div className="truncate px-1.5 py-1 text-[11px] text-ink-faint">{a.zh || a.en}</div>
              <div className="flex flex-wrap gap-1 px-1">
                {a.shots.map((id) => {
                  const e = d.edits.shots[id];
                  return (
                    <button key={id} type="button" onClick={() => openShot(id)} title={e?.note || id}
                      className={cx('relative rounded px-1.5 py-0.5 font-mono text-[10.5px]',
                        shot === id && stage === 'shot' ? 'bg-ink text-white' : 'bg-surface text-ink-muted hover:text-ink')}>
                      {id}
                      {e?.verdict && <span className={cx('absolute -right-0.5 -top-0.5 h-1.5 w-1.5 rounded-full', VERDICT_STYLE[e.verdict].dot)} />}
                      {!e?.verdict && e?.note && <span className="absolute -right-0.5 -top-0.5 h-1.5 w-1.5 rounded-full bg-amber/70" />}
                    </button>
                  );
                })}
              </div>
            </div>
          ))}
        </div>
        <CloudPanel {...panel} />
      </aside>

      <main className="min-w-0 flex-1 space-y-4">
        {/* narrow screens: the steps as a row of tabs, and the Google Cloud panel as one row */}
        <nav aria-label="Pipeline" className="-mx-4 flex gap-1 overflow-x-auto border-b border-hairline px-4 pb-2 lg:hidden">
          {[...RAIL, ...MINOR].map((x) => (
            <button key={x.id} type="button" aria-current={place?.id === x.id ? 'page' : undefined} onClick={() => goPlace(x.id)}
              className={cx('inline-flex shrink-0 items-center gap-1.5 rounded-full border px-2.5 py-1 text-[12px] font-medium',
                place?.id === x.id ? 'border-ink bg-ink text-white' : 'border-hairline bg-surface text-ink-muted hover:bg-muted',
                x.minor && x.id === 'queue' && 'ml-auto')}>
              {x.step ? <span className="font-mono text-[10.5px] opacity-70">{x.step.n}</span> : <x.icon size={12} />} {x.label}
            </button>
          ))}
        </nav>
        <CloudPanel {...panel} bar />

        {/* the film on screen */}
        <div className="flex flex-wrap items-center gap-3">
          <div className="min-w-0">
            <div className="flex flex-wrap items-baseline gap-x-3">
              <h1 className="font-display text-2xl font-semibold tracking-tight">{view.title.zh || view.film}</h1>
              {view.title.en && <span className="text-ink-muted">{view.title.en}</span>}
            </div>
            <div className="mt-0.5 flex flex-wrap items-center gap-2 font-mono text-[11px] text-ink-muted">
              <span>{area}/{film}</span>
              <span className={cx('rounded-full px-2 py-0.5', old ? 'bg-amber/15 text-amber' : 'bg-muted')}>
                {draft ? `unsynced edits on v${draft.base}${draft.from ? ` · from v${draft.from}` : ''}` : `version ${view.version} of ${view.latest}`}
              </span>
              {view.meta.label && <span className="rounded-full bg-muted px-2 py-0.5">«{view.meta.label}»</span>}
              {view.locked && (
                <span className="inline-flex items-center gap-1 rounded-full bg-ink px-2 py-0.5 text-white"><Lock size={10} /> Golden Master</span>
              )}
            </div>
          </div>
          {!old && me.canEdit && d.warnings.length > 0 && (
            <span className="ml-auto text-[12px] text-amber" title={d.warnings.join('\n')}>
              {d.warnings.length} request{d.warnings.length === 1 ? '' : 's'} the runner will leave out
            </span>
          )}
        </div>

        {/* banners */}
        {old && (
          <Banner tone="amber">
            <span>
              Version {view.version} of {view.latest}, read-only{view.meta.saved ? `, saved ${when(view.meta.saved)}` : ''}.
              {view.draftElsewhere ? ' The film also has unsynced edits on its latest version.' : ''}
            </span>
            <span className="ml-auto flex gap-2">
              <button type="button" className="font-semibold underline" onClick={() => go({ page: 'film', area, film, version: null, stage, shot, t: null })}>
                Open the latest
              </button>
              {me.canEdit && (
                <button type="button" disabled={!!busy} onClick={() => continueFrom(view.version)}
                  className="inline-flex items-center gap-1 rounded-md bg-ink px-2.5 py-1 font-semibold text-white disabled:opacity-50">
                  <GitBranch size={13} /> Continue from this version
                </button>
              )}
            </span>
          </Banner>
        )}
        {!old && draft?.from && (
          <Banner tone="ink">
            Working from version {draft.from}: Sync makes it, with your edits, the newest version. Version {view.latest} stays in the history.
          </Banner>
        )}
        {!old && draft?.stale && (
          <Banner tone="amber">
            <span>These edits started on version {draft.base}; version {view.latest} was saved since.</span>
            {me.canEdit && (
              <button type="button" className="ml-auto inline-flex items-center gap-1 font-semibold underline"
                onClick={() => act('rebase', async () => {
                  const gen = await d.flush();
                  await api.rebase(area, film, gen);
                  reload();
                })}>
                <Undo2 size={13} /> Move them onto version {view.latest}
              </button>
            )}
          </Banner>
        )}
        {!me.canEdit && me.readOnly && <Banner tone="ink">{me.readOnly}</Banner>}
        {d.state === 'conflict' && (
          <Banner tone="red">
            <span>{d.error}</span>
            <button type="button" className="ml-auto font-semibold underline" onClick={reload}>Reload</button>
          </Banner>
        )}
        {notice && (
          <Banner tone="ink">
            <span>{notice}</span>
            <button type="button" className="ml-auto text-ink-muted" onClick={() => setNotice(null)}>×</button>
          </Banner>
        )}

        {/* the page */}
        {stage === 'shot' && current && (
          <ShotPage key={current.id} view={view} shot={current} edits={d.edits} editable={editable} update={d.update}
            onShot={openShot} onFilmAt={filmAt} takes={takes} />
        )}
        {stage === 'shot' && !current && <p className="text-ink-faint">No shot {shot} in this version.</p>}
        {Page && <Page {...({
          view, edits: d.edits, editable, update: d.update, takes, stage, t, item, openShot, filmAt, onTime, openStage, setItem,
          flush: d.flush, reload, dialog: ask,
        } satisfies StageProps)} />}
      </main>

      {saveOpen && (
        <SyncDialog me={me} view={view} what={draft?.what || ''} busy={busy === 'commit'} stale={stale}
          onClose={() => {
            setSaveOpen(false);
            setStale(null);
          }}
          onSync={(label, opts) => commit(label, opts)} />
      )}
      {browse && <LibraryModal me={me} go={go} ask={ask} onClose={() => setBrowse(false)} current={{ area, film }} />}
    </div>
  );
}

function Banner({ tone, children }: { tone: 'amber' | 'ink' | 'red'; children: React.ReactNode }) {
  return (
    <div className={cx('flex flex-wrap items-center gap-2 rounded-lg border px-3 py-2 text-[13px]',
      tone === 'amber' && 'border-amber/30 bg-amber/10 text-[#7a5212]',
      tone === 'ink' && 'border-hairline bg-surface text-ink-muted',
      tone === 'red' && 'border-cinnabar/30 bg-cinnabar/10 text-cinnabar')}>
      {children}
    </div>
  );
}
