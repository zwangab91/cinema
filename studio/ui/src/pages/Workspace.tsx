// A film at work: the rail of stages and shots, the stage, and the checkpoint bar (the draft's state, Save Version,
// Discard), with the banners that say what is on screen (an older version, a draft from one, a newer version saved
// since, a locked film).
import {
  CircleDot, Clapperboard, FileText, GitBranch, History, LayoutGrid, ListVideo, LoaderCircle, Lock, Save, TriangleAlert,
  Trash2, Undo2,
} from 'lucide-react';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { api, ApiError } from '../api';
import type { Area, FilmView, Me } from '../types';
import type { Route, Stage } from '../util';
import { cx, href, VERDICT_STYLE, when } from '../util';
import { Frames } from '../work/Frames';
import { Records } from '../work/Records';
import { Scenes } from '../work/Scenes';
import { Screening } from '../work/Screening';
import { ShotPage } from '../work/ShotPage';
import { useDraft } from '../work/useDraft';
import { useAsk } from '../ask';

interface Props {
  me: Me;
  area: Area;
  film: string;
  version: number | null;
  stage: Stage;
  shot: string | null;
  t: number | null;
  go: (r: Route, replace?: boolean) => void;
}

const STAGES: { id: Stage; label: string; icon: typeof Clapperboard }[] = [
  { id: 'screening', label: 'Screening Room', icon: Clapperboard },
  { id: 'scenes', label: 'Scenes', icon: ListVideo },
  { id: 'frames', label: 'Key frames', icon: LayoutGrid },
  { id: 'records', label: 'Records', icon: FileText },
];

export function Workspace({ me, area, film, version, stage, shot, t, go }: Props) {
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
  const [saveOpen, setSaveOpen] = useState(false);
  const [busy, setBusy] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [stale, setStale] = useState<{ base: number; latest: number } | null>(null);
  const nav = (patch: Partial<Extract<Route, { page: 'film' }>>, replace = false) =>
    go({ page: 'film', area, film, version, stage, shot, t, ...patch }, replace);
  const openShot = (id: string) => nav({ stage: 'shot', shot: id, t: null });
  const filmAt = (x: number) => nav({ stage: 'screening', t: x, shot: null });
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
        setNotice(r.changed ? `Saved as version ${r.version}.` : 'Nothing to save: no unsaved notes.');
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
      if ((await ask('Drop the unsaved notes? The film goes back to its latest version.', { ok: 'Discard' })) === null) return;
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
    clean: draft ? `Unsaved notes · kept ${when(draft.saved)}` : 'No unsaved notes',
    pending: 'Writing…',
    saving: 'Keeping in the draft…',
    saved: 'Kept in the draft',
    error: `Not kept: ${d.error}`,
    conflict: d.error || 'Changed in another window',
  }[d.state];

  return (
    <div className="mx-auto flex max-w-[1600px] gap-6 px-4 py-5 lg:px-6">
      {asking}
      {/* rail */}
      <aside className="sticky top-[76px] hidden h-[calc(100vh-92px)] w-[240px] shrink-0 flex-col overflow-hidden rounded-lg bg-muted/60 lg:flex">
        <div className="space-y-0.5 p-2">
          {STAGES.map((s) => (
            <button key={s.id} type="button" onClick={() => nav({ stage: s.id, shot: null })}
              className={cx('flex w-full items-center gap-2 rounded-md px-2.5 py-2 text-[13px] font-medium',
                stage === s.id ? 'bg-surface text-ink shadow-sm' : 'text-ink-muted hover:bg-surface/60')}>
              <s.icon size={15} /> {s.label}
            </button>
          ))}
        </div>
        <div className="border-t border-hairline px-3 pb-1 pt-2 text-[10px] font-semibold uppercase tracking-wide text-ink-faint">
          Shots
        </div>
        <div className="min-h-0 flex-1 overflow-y-auto px-2 pb-3">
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
      </aside>

      <main className="min-w-0 flex-1 space-y-4">
        {/* the checkpoint bar */}
        <div className="flex flex-wrap items-center gap-3">
          <div className="min-w-0">
            <div className="flex flex-wrap items-baseline gap-x-3">
              <h1 className="font-display text-2xl font-semibold tracking-tight">{view.title.zh || view.film}</h1>
              {view.title.en && <span className="text-ink-muted">{view.title.en}</span>}
            </div>
            <div className="mt-0.5 flex flex-wrap items-center gap-2 font-mono text-[11px] text-ink-muted">
              <span>{area}/{film}</span>
              <span className={cx('rounded-full px-2 py-0.5', old ? 'bg-amber/15 text-amber' : 'bg-muted')}>
                {draft ? `draft on v${draft.base}${draft.from ? ` · from v${draft.from}` : ''}` : `version ${view.version} of ${view.latest}`}
              </span>
              {view.meta.label && <span className="rounded-full bg-muted px-2 py-0.5">«{view.meta.label}»</span>}
              {view.locked && (
                <span className="inline-flex items-center gap-1 rounded-full bg-ink px-2 py-0.5 text-white"><Lock size={10} /> Golden Master</span>
              )}
            </div>
          </div>
          <div className="ml-auto flex flex-wrap items-center gap-2">
            {!old && me.canEdit && (
              <span className={cx('inline-flex items-center gap-1.5 text-[12px]',
                d.state === 'error' || d.state === 'conflict' ? 'text-cinnabar' : 'text-ink-faint')}>
                {(d.state === 'saving' || d.state === 'pending') && <LoaderCircle size={12} className="animate-spin" />}
                {d.state === 'clean' && draft && <CircleDot size={12} className="text-amber" />}
                {stateText}
              </span>
            )}
            <button type="button" onClick={() => go({ page: 'versions', area, film })}
              className="inline-flex items-center gap-1.5 rounded-md border border-hairline bg-surface px-3 py-1.5 text-[12px] font-semibold hover:bg-muted">
              <History size={14} /> Versions
            </button>
            {!old && me.canEdit && draft && (
              <button type="button" disabled={!!busy} onClick={discard}
                className="inline-flex items-center gap-1.5 rounded-md border border-hairline bg-surface px-3 py-1.5 text-[12px] font-semibold hover:bg-muted disabled:opacity-50">
                <Trash2 size={14} /> Discard
              </button>
            )}
            {!old && me.canEdit && (
              <button type="button" disabled={!!busy || (!draft && d.state === 'clean') || view.locked}
                title={view.locked ? 'Locked as Golden Master: unlock it on the Versions page' : 'Make the notes the next version'}
                onClick={() => setSaveOpen(true)}
                className="inline-flex items-center gap-1.5 rounded-md bg-cinnabar px-3.5 py-1.5 text-[12px] font-semibold text-white hover:bg-cinnabar-hover disabled:opacity-40">
                <Save size={14} /> Save Version
              </button>
            )}
          </div>
        </div>

        {/* banners */}
        {old && (
          <Banner tone="amber">
            <span>
              Version {view.version} of {view.latest}, read-only{view.meta.saved ? `, saved ${when(view.meta.saved)}` : ''}.
              {view.draftElsewhere ? ' The film also has unsaved notes on its latest version.' : ''}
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
            Working from version {draft.from}: Save Version makes it, with your notes, the newest version. Version {view.latest} stays in the history.
          </Banner>
        )}
        {!old && draft?.stale && (
          <Banner tone="amber">
            <span>These notes started on version {draft.base}; version {view.latest} was saved since.</span>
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

        {/* the stage */}
        {stage === 'screening' && (
          <Screening view={view} edits={d.edits} editable={editable} update={d.update} startAt={t} onOpenShot={openShot}
            onTime={onTime} />
        )}
        {stage === 'scenes' && (
          <Scenes view={view} edits={d.edits} editable={editable} update={d.update} onOpenShot={openShot} onFilmAt={filmAt} />
        )}
        {stage === 'shot' && current && (
          <ShotPage key={current.id} view={view} shot={current} edits={d.edits} editable={editable} update={d.update}
            onShot={openShot} onFilmAt={filmAt} />
        )}
        {stage === 'shot' && !current && <p className="text-ink-faint">No shot {shot} in this version.</p>}
        {stage === 'frames' && <Frames view={view} edits={d.edits} onOpenShot={openShot} />}
        {stage === 'records' && <Records view={view} />}
      </main>

      {saveOpen && (
        <SaveDialog what={draft?.what || ''} busy={busy === 'commit'} stale={stale} latest={view.latest}
          onClose={() => {
            setSaveOpen(false);
            setStale(null);
          }}
          onSave={(label, opts) => commit(label, opts)} />
      )}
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

function SaveDialog({ what, busy, stale, latest, onClose, onSave }: {
  what: string; busy: boolean; stale: { base: number; latest: number } | null; latest: number;
  onClose: () => void; onSave: (label: string, opts?: { force?: boolean; rebase?: boolean }) => void;
}) {
  const [label, setLabel] = useState('');
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/30 p-4" onClick={onClose}>
      <form className="w-full max-w-md rounded-xl border border-hairline bg-surface p-5 shadow-xl" onClick={(e) => e.stopPropagation()}
        onSubmit={(e) => {
          e.preventDefault();
          onSave(label.trim());
        }}>
        <h2 className="font-display text-xl font-semibold">Save Version</h2>
        <p className="mt-1 text-[13px] text-ink-muted">
          The notes become version {latest + 1}: the same key frames, clips and renders, with your notes. Nothing is copied or
          deleted; every earlier version stays.
        </p>
        {what && <p className="mt-2 rounded-md bg-muted px-2.5 py-1.5 text-[12px] text-ink-muted">{what}</p>}
        <label className="mt-3 block text-[12px] font-semibold">
          Name (optional)
          <input autoFocus maxLength={120} value={label} onChange={(e) => setLabel(e.target.value)}
            placeholder="e.g. first pass on act II"
            className="mt-1 w-full rounded-md border border-hairline px-2.5 py-2 text-[13px] font-normal outline-none focus:border-ink-muted" />
        </label>
        {stale && (
          <div className="mt-3 rounded-md border border-amber/30 bg-amber/10 p-2.5 text-[12px] text-[#7a5212]">
            These notes started on version {stale.base}, and version {stale.latest} was saved since.
            <div className="mt-2 flex flex-wrap gap-2">
              <button type="button" disabled={busy} onClick={() => onSave(label.trim(), { rebase: true })}
                className="rounded-md bg-ink px-2.5 py-1 font-semibold text-white disabled:opacity-50">
                Save on version {stale.latest}
              </button>
              <button type="button" disabled={busy} onClick={() => onSave(label.trim(), { force: true })}
                className="rounded-md border border-amber/50 px-2.5 py-1 font-semibold disabled:opacity-50">
                Save on version {stale.base} as it was
              </button>
            </div>
          </div>
        )}
        <div className="mt-4 flex justify-end gap-2">
          <button type="button" onClick={onClose} className="rounded-md px-3 py-1.5 text-[13px] text-ink-muted hover:bg-muted">Cancel</button>
          {!stale && (
            <button type="submit" disabled={busy}
              className="inline-flex items-center gap-1.5 rounded-md bg-cinnabar px-3.5 py-1.5 text-[13px] font-semibold text-white hover:bg-cinnabar-hover disabled:opacity-50">
              {busy ? <LoaderCircle size={14} className="animate-spin" /> : <Save size={14} />} Save
            </button>
          )}
        </div>
      </form>
    </div>
  );
}
