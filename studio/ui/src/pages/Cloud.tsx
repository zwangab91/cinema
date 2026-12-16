// The storage side, as Paperwing has it. The rail's "Google Cloud" panel: the film's folder (Cloud Storage / Cinema /
// films / tianmu), Sync (the unsynced edits become the film's next version) and Browse (the Library of saved
// productions), the version on screen and when it was saved. The Library's cards: the folder, the title, a line of
// counts (shots · key frames · clips · cast · languages · saved), and Open in Google Cloud, History, the Golden Master
// lock, Load from Google Cloud. Edits are kept in the draft as they are made; nothing is uploaded by Sync (pictures,
// clips and recordings went to the bucket when they were made), and nothing is ever overwritten: every version stays.
import { Cloud, ExternalLink, History, LoaderCircle, Lock, LockOpen, LogOut, RefreshCw, X } from 'lucide-react';
import { useCallback, useEffect, useState, type ReactNode } from 'react';
import { api, media } from '../api';
import type { Ask } from '../ask';
import type { Area, Card, Cards, FilmView, Library, LibraryRow, Me, StoreInfo } from '../types';
import type { Route } from '../util';
import { clock, cx, stamp } from '../util';

export const storeName = (s?: StoreInfo | null) => s?.name || 'Cinema';
const cloudy = (me: Me) => !!me.bucket;
export const placeName = (me: Me) => (cloudy(me) ? 'Google Cloud' : 'Saved versions');
const rootName = (me: Me, s?: StoreInfo | null) => `${cloudy(me) ? 'Cloud Storage' : 'Store'} / ${storeName(s)}`;

/** The film's folder in the Google Cloud console, when the site names its bucket's page. */
export function folderUrl(s: StoreInfo | null | undefined, area: Area, film: string): string | null {
  if (!s?.url) return null;
  const [base, query] = s.url.split('?');
  return `${base}/${encodeURIComponent(area)}/${encodeURIComponent(film)}${query ? `?${query}` : ''}`;
}

/** The count line of a card: "62 shots · 62/62 key frames · 62/62 clips · 1/1 cast · ZH · EN · Dec 15, 03:37 PM". */
export function cardLine(c: Card | undefined, saved: string | null): string {
  const when = stamp(saved, true);
  if (!c || c.error || c.shots == null) return when;
  const n = c.shots;
  return [
    `${n} shots`, `${c.frames ?? 0}/${n} key frames`, `${c.clips ?? 0}/${n} clips`,
    c.cast ? `${c.sheets ?? 0}/${c.cast} cast` : '', ...(c.languages || []), when,
  ].filter(Boolean).join(' · ');
}

// ------------------------------------------------------------------------------------------------ the rail's panel
export interface PanelProps {
  me: Me;
  view: FilmView;
  dirty: boolean; // unsynced edits
  state: string; // the draft's state, said
  warn: boolean;
  busy: boolean;
  synced: number | null; // the version the last Sync made
  onSync: () => void;
  onBrowse: () => void;
  onDiscard: () => void;
  onHistory: () => void;
  bar?: boolean; // narrow screens: one row above the page
}

export function CloudPanel({ me, view, dirty, state, warn, busy, synced, onSync, onBrowse, onDiscard, onHistory, bar }: PanelProps) {
  const old = !view.editing;
  const url = folderUrl(me.store, view.area, view.film);
  const canSync = me.canEdit && !old && !view.locked && dirty && !busy;
  const why = !me.canEdit ? 'Signed in to view only'
    : old ? 'An older version is open: continue from it, or open the latest'
    : view.locked ? 'Locked as Golden Master: unlock it in the Library (Browse)'
    : !dirty ? 'No unsynced edits' : `Save the edits as version ${view.latest + 1}`;
  const status = old ? `Version ${view.version} of ${view.latest} · read-only` : `Version ${view.draft?.base ?? view.version} · ${stamp(view.meta.saved)}`;
  const buttons = (
    <div className={cx('flex gap-1.5', !bar && 'mt-2')}>
      <button type="button" onClick={onSync} disabled={!canSync} title={why}
        className={cx('inline-flex flex-1 items-center justify-center gap-1.5 rounded-md px-3 py-1.5 text-[12px] font-semibold disabled:opacity-40',
          dirty && !old ? 'bg-cinnabar text-white hover:bg-cinnabar-hover' : 'border border-hairline bg-surface hover:bg-muted')}>
        {busy ? <LoaderCircle size={13} className="animate-spin" /> : <Cloud size={13} />} Sync
      </button>
      <button type="button" onClick={onBrowse}
        className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-md border border-hairline bg-surface px-3 py-1.5 text-[12px] font-semibold hover:bg-muted">
        Browse
      </button>
    </div>
  );
  if (bar)
    return (
      <div className="flex flex-wrap items-center gap-2 rounded-lg border border-hairline bg-surface px-3 py-2 text-[12px] lg:hidden">
        <span className="font-semibold">{placeName(me)}</span>
        <span className="font-mono text-ink-muted">{view.area} / {view.film}</span>
        {dirty && !old && <span className="font-semibold text-cinnabar">Unsynced edits</span>}
        <span className="text-ink-faint">{status}</span>
        <span className="ml-auto">{buttons}</span>
      </div>
    );
  return (
    <section aria-label={placeName(me)} className="shrink-0 border-t border-hairline px-3 py-2.5 text-[12px]">
      <div className="flex items-center gap-1.5">
        <Cloud size={13} className="text-ink-muted" />
        <span className="text-[12px] font-semibold text-ink-muted">{placeName(me)}</span>
        <span className="ml-auto">
          {dirty && !old ? <span className="text-[11px] font-semibold text-cinnabar">Unsynced edits</span>
            : me.signIn && me.role && (
              <button type="button" onClick={() => api.logout().then(() => location.reload())}
                className="inline-flex items-center gap-1 text-[11px] text-ink-faint hover:text-ink">
                <LogOut size={11} /> Sign out
              </button>
            )}
        </span>
      </div>
      <a href={url || undefined} target="_blank" rel="noreferrer" title={url ? 'Open in Google Cloud' : undefined}
        className={cx('mt-1.5 block rounded-md border border-hairline bg-surface px-2 py-1.5', url && 'hover:border-ink-muted')}>
        <span className="block text-[10.5px] text-ink-faint">{rootName(me, me.store)} /</span>
        <span className="flex items-center gap-1 font-mono text-[12px] font-semibold">
          <span className="truncate">{view.area} / {view.film}</span>
          {url && <ExternalLink size={11} className="shrink-0 text-ink-faint" />}
        </span>
      </a>
      <div className="mt-1 text-[11px] text-ink-faint">
        {me.canEdit ? 'Signed in · can edit' : me.canRead ? 'Signed in · view only' : 'Signed out'}
      </div>
      {buttons}
      <div className="mt-2 flex items-center gap-2 text-[11px]">
        <button type="button" onClick={onHistory} title={`Version ${view.version} of ${view.area}/${view.film}, saved by ${view.meta.by || '?'}${view.meta.what ? `: ${view.meta.what}` : ''}. Open the history.`}
          className="inline-flex min-w-0 items-center gap-1 text-ink-muted hover:text-ink">
          <History size={11} className="shrink-0" /> <span className="truncate">{status}</span>
        </button>
        {view.locked && <span className="ml-auto inline-flex shrink-0 items-center gap-0.5 text-ink"><Lock size={10} /> Locked</span>}
      </div>
      {synced != null && (
        <div className="mt-1 text-[11px] text-leaf">
          Synced as version {synced}{url && <> · <a href={url} target="_blank" rel="noreferrer" className="underline">Open</a></>}
        </div>
      )}
      {!old && me.canEdit && (
        <div className={cx('mt-1 text-[11px]', warn ? 'text-cinnabar' : 'text-ink-faint')}>{state}</div>
      )}
      {dirty && !old && me.canEdit && (
        <button type="button" onClick={onDiscard} disabled={busy} className="mt-1 text-[11px] text-ink-muted underline hover:text-cinnabar disabled:opacity-50">
          Discard unsynced edits
        </button>
      )}
    </section>
  );
}

// ------------------------------------------------------------------------------------------------ Sync's confirmation
export function SyncDialog({ me, view, what, busy, stale, onClose, onSync }: {
  me: Me; view: FilmView; what: string; busy: boolean; stale: { base: number; latest: number } | null;
  onClose: () => void; onSync: (label: string, opts?: { force?: boolean; rebase?: boolean }) => void;
}) {
  const [label, setLabel] = useState('');
  const n = view.latest + 1;
  return (
    <Modal onClose={onClose} label={`Sync to ${placeName(me)}`}>
      <form onSubmit={(e) => {
        e.preventDefault();
        onSync(label.trim());
      }}>
        <h2 className="font-display text-xl font-semibold">Sync to {placeName(me)}</h2>
        <p className="mt-1 text-[13px] text-ink-muted">
          Saves your unsynced edits as version {n} of {view.area}/{view.film}. Every earlier version stays as it is.
        </p>
        <dl className="mt-3 space-y-1.5 rounded-md bg-muted/70 p-3 text-[12px]">
          {what && <Line k="Edits" v={what} />}
          <Line k="New version" v={<span className="font-mono">{view.area}/{view.film}/versions/{String(n).padStart(6, '0')}.json</span>} />
          <Line k="File updated" v={<span><span className="font-mono">site/edits.json</span> (the notes, verdicts and requests)</span>} />
          <Line k="Unchanged" v={`${view.meta.files} pictures, clips and recordings: kept as they are, nothing uploaded`} />
        </dl>
        <label className="mt-3 block text-[12px] font-semibold">
          Version name (optional)
          <input autoFocus maxLength={120} value={label} onChange={(e) => setLabel(e.target.value)} placeholder="e.g. first pass on act II"
            className="mt-1 w-full rounded-md border border-hairline px-2.5 py-2 text-[13px] font-normal outline-none focus:border-ink-muted" />
        </label>
        {stale && (
          <div className="mt-3 rounded-md border border-amber/30 bg-amber/10 p-2.5 text-[12px] text-amber">
            These edits started on version {stale.base}, and version {stale.latest} was saved since.
            <div className="mt-2 flex flex-wrap gap-2">
              <button type="button" disabled={busy} onClick={() => onSync(label.trim(), { rebase: true })}
                className="rounded-md bg-ink px-2.5 py-1 font-semibold text-canvas disabled:opacity-50">
                Sync onto version {stale.latest}
              </button>
              <button type="button" disabled={busy} onClick={() => onSync(label.trim(), { force: true })}
                className="rounded-md border border-amber/50 px-2.5 py-1 font-semibold disabled:opacity-50">
                Sync on version {stale.base} as it was
              </button>
            </div>
          </div>
        )}
        <div className="mt-4 flex justify-end gap-2">
          <button type="button" onClick={onClose} className="rounded-md px-3 py-1.5 text-[13px] text-ink-muted hover:bg-muted">Cancel</button>
          {!stale && (
            <button type="submit" disabled={busy}
              className="inline-flex items-center gap-1.5 rounded-md bg-cinnabar px-3.5 py-1.5 text-[13px] font-semibold text-white hover:bg-cinnabar-hover disabled:opacity-50">
              {busy ? <LoaderCircle size={14} className="animate-spin" /> : <Cloud size={14} />} Confirm & Sync to {placeName(me)}
            </button>
          )}
        </div>
      </form>
    </Modal>
  );
}

function Line({ k, v }: { k: string; v: ReactNode }) {
  return (
    <div className="grid grid-cols-[96px_minmax(0,1fr)] gap-2">
      <dt className="text-ink-faint">{k}</dt>
      <dd className="min-w-0 break-words">{v}</dd>
    </div>
  );
}

export function Modal({ children, onClose, label, wide }: { children: ReactNode; onClose: () => void; label: string; wide?: boolean }) {
  useEffect(() => {
    const on = (e: KeyboardEvent) => e.key === 'Escape' && onClose();
    window.addEventListener('keydown', on);
    return () => window.removeEventListener('keydown', on);
  }, [onClose]);
  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center overflow-y-auto bg-black/30 p-4 sm:items-center" onClick={onClose}>
      <div role="dialog" aria-modal="true" aria-label={label} onClick={(e) => e.stopPropagation()}
        className={cx('relative w-full rounded-xl border border-hairline bg-surface p-5 shadow-xl', wide ? 'max-w-4xl' : 'max-w-md')}>
        <button type="button" aria-label="Close" onClick={onClose} className="absolute right-3 top-3 rounded p-1 text-ink-faint hover:bg-muted hover:text-ink">
          <X size={16} />
        </button>
        {children}
      </div>
    </div>
  );
}

// ------------------------------------------------------------------------------------------------ the Library
/** The library and its cards' counts (the counts come after: each needs its version read once on the server). */
export function useLibrary(): { lib: Library | null; cards: Cards | null; err: string | null; refresh: () => void } {
  const [lib, setLib] = useState<Library | null>(null);
  const [cards, setCards] = useState<Cards | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [tick, setTick] = useState(0);
  useEffect(() => {
    let alive = true;
    setErr(null);
    api.library().then((l) => alive && setLib(l)).catch((e) => alive && setErr(e.message));
    api.cards().then((c) => alive && setCards(c)).catch(() => alive && setCards({ films: {}, experiments: {} }));
    return () => {
      alive = false;
    };
  }, [tick]);
  return { lib, cards, err, refresh: useCallback(() => setTick((x) => x + 1), []) };
}

export function ProductionCard({ me, row, card, store, go, ask, onChanged, current }: {
  me: Me; row: LibraryRow; card?: Card; store?: StoreInfo | null; go: (r: Route) => void; ask: Ask; onChanged: () => void; current?: boolean;
}) {
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const url = folderUrl(store, row.area, row.film);
  const t = card?.title;
  const lock = async () => {
    const lockFile = `renders/locks/${row.area}/${row.film}.json`;
    const q = row.locked
      ? `Unlock ${row.area}/${row.film}? Edits can then be synced to it again.`
      : `Lock ${row.area}/${row.film} as Golden Master? While it is locked, nobody can sync edits to it, restore an older version or promote into it.\n\nLock kept in: ${lockFile}`;
    if ((await ask(q, { ok: row.locked ? 'Unlock' : 'Lock as Golden Master' })) === null) return;
    setBusy(true);
    setErr(null);
    try {
      await api.lock(row.area, row.film, !row.locked);
      onChanged();
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  const load = () => go({ page: 'film', area: row.area, film: row.film, version: null, stage: 'screening', shot: null, t: null });
  return (
    <article className={cx('flex flex-col overflow-hidden rounded-lg border bg-surface', current ? 'border-ink-muted' : row.draft ? 'border-amber/40' : 'border-hairline')}>
      <button type="button" onClick={load} aria-label={`${current ? 'Open' : 'Load'} ${row.area}/${row.film}`}
        className="group relative block aspect-video w-full overflow-hidden bg-black">
        {card?.poster
          ? <img src={media(card.poster)} alt="" loading="lazy" className="h-full w-full object-cover opacity-90 transition-opacity group-hover:opacity-100" />
          : <span className="flex h-full items-center justify-center text-[12px] text-ink-faint">{card ? 'No key frames yet' : ''}</span>}
        <span className="absolute left-2 top-2 flex items-center gap-1">
          <span className="rounded-[4px] bg-black/70 px-1.5 py-0.5 font-mono text-[11px] text-white">v{row.latest.version}</span>
          {row.locked && <span className="inline-flex items-center gap-1 rounded-[4px] bg-black/70 px-1.5 py-0.5 text-[11px] text-white"><Lock size={10} /> Golden Master</span>}
        </span>
        {row.draft && (
          <span className="absolute right-2 top-2 inline-flex items-center gap-1.5 rounded-[4px] bg-black/70 px-1.5 py-0.5 text-[11px] text-white">
            <span className="h-2 w-2 rounded-full bg-cinnabar" aria-hidden /> Unsynced edits
          </span>
        )}
        {card?.seconds ? (
          <span className="absolute bottom-2 right-2 rounded-[4px] bg-black/70 px-1.5 py-0.5 font-mono text-[11px] text-white">{clock(card.seconds).replace(/\.\d$/, '')}</span>
        ) : null}
      </button>
      <div className="flex flex-1 flex-col p-3.5">
      <h3 className="font-poem text-[17px] font-semibold leading-snug">{t?.zh || t?.en || row.film}</h3>
      {t?.zh && t?.en && <p className="text-[13px] text-ink-muted">{t.en}</p>}
      <p className="mt-1.5 truncate font-mono text-[11px] text-ink-faint" title={`${row.area}/${row.film}`}>
        {rootName(me, store)} / {row.area} / <span className="text-ink-muted">{row.film}</span>
      </p>
      <p className="mt-1 text-[12px] tabular-nums text-ink-muted">
        {card ? cardLine(card, row.latest.saved) || '' : <span className="inline-flex items-center gap-1"><LoaderCircle size={11} className="animate-spin" /> Counting… · {stamp(row.latest.saved, true)}</span>}
      </p>
      {card?.error && <p className="mt-0.5 text-[11px] text-ink-faint" title={card.error}>The counts could not be read.</p>}
      {(row.latest.label || row.latest.what) && (
        <p className="mt-1.5 line-clamp-2 text-[12.5px] text-ink-muted">{row.latest.label ? `«${row.latest.label}» ` : ''}{row.latest.what}</p>
      )}
      {row.origin && <p className="mt-1 font-mono text-[11px] text-ink-faint">from {row.origin.area}/{row.origin.film}@{row.origin.version}</p>}
      {row.draft && (
        <p className="mt-1 text-[12px] text-amber">Unsynced edits{row.draft.stale ? ' (a newer version was saved since)' : ''}: {row.draft.what}</p>
      )}
      {err && <p className="mt-1 text-[12px] text-cinnabar">{err}</p>}
      <div className="mt-auto flex flex-wrap items-center gap-1.5 pt-3">
        {url && (
          <a href={url} target="_blank" rel="noreferrer"
            className="inline-flex items-center gap-1 rounded-md border border-hairline px-2.5 py-1.5 text-[12px] font-semibold hover:bg-muted">
            <ExternalLink size={12} /> Open in Google Cloud
          </a>
        )}
        <button type="button" onClick={() => go({ page: 'versions', area: row.area, film: row.film })}
          className="inline-flex items-center gap-1 rounded-md border border-hairline px-2.5 py-1.5 text-[12px] font-semibold hover:bg-muted">
          <History size={12} /> History
        </button>
        {me.canEdit && (
          <button type="button" onClick={lock} disabled={busy} aria-label={row.locked ? 'Unlock' : 'Lock as Golden Master'}
            title={row.locked ? 'Locked as Golden Master: unlock' : 'Lock as Golden Master'}
            className={cx('rounded-md border px-2 py-1.5 disabled:opacity-50', row.locked ? 'border-ink bg-ink text-canvas' : 'border-hairline hover:bg-muted')}>
            {row.locked ? <Lock size={13} /> : <LockOpen size={13} />}
          </button>
        )}
        <button type="button" onClick={load}
          className="ml-auto inline-flex items-center gap-1 rounded-md bg-ink px-3 py-1.5 text-[12px] font-semibold text-canvas hover:bg-white">
          {current ? 'Open now' : cloudy(me) ? 'Load from Google Cloud' : 'Load'}
        </button>
      </div>
      </div>
    </article>
  );
}

/** The productions: the films, then the experiments, each newest first, as cards. */
export function Productions({ me, lib, cards, go, ask, refresh, current }: {
  me: Me; lib: Library; cards: Cards | null; go: (r: Route) => void; ask: Ask; refresh: () => void; current?: { area: Area; film: string };
}) {
  return (
    <div className="space-y-6">
      {(['films', 'experiments'] as const).map((area) => (
        <section key={area}>
          <h3 className="mb-2 text-[12px] font-semibold text-ink-muted">
            {area === 'films' ? 'Films' : 'Experiments'} ({lib[area].length})
          </h3>
          {!lib[area].length && <p className="text-[13px] text-ink-faint">None yet.</p>}
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 2xl:grid-cols-4">
            {lib[area].map((r) => (
              <ProductionCard key={`${r.area}/${r.film}`} me={me} row={r} card={cards ? cards[area][r.film] || { error: 'not counted' } : undefined}
                store={lib.store} go={go} ask={ask} onChanged={refresh}
                current={current?.area === r.area && current.film === r.film} />
            ))}
          </div>
        </section>
      ))}
    </div>
  );
}

export function LibraryHead({ me, lib, onRefresh, busy }: { me: Me; lib: Library | null; onRefresh: () => void; busy: boolean }) {
  const n = lib ? lib.films.length + lib.experiments.length : 0;
  return (
    <div className="flex flex-wrap items-center gap-3 border-b border-hairline pb-3">
      <div>
        <h3 className="text-[15px] font-semibold">Saved Productions{lib ? ` (${n})` : ''}</h3>
      </div>
      <div className="ml-auto flex items-center gap-1.5">
        <button type="button" onClick={onRefresh} disabled={busy}
          className="inline-flex items-center gap-1 rounded-md border border-hairline px-2.5 py-1.5 text-[12px] font-semibold hover:bg-muted disabled:opacity-50">
          <RefreshCw size={12} className={cx(busy && 'animate-spin')} /> Refresh
        </button>
        {me.signIn && me.role && (
          <button type="button" onClick={() => api.logout().then(() => location.reload())}
            className="inline-flex items-center gap-1 rounded-md border border-hairline px-2.5 py-1.5 text-[12px] font-semibold hover:bg-muted">
            <LogOut size={12} /> Sign out
          </button>
        )}
      </div>
    </div>
  );
}

/** Browse: the Library over the film at work. */
export function LibraryModal({ me, go, ask, onClose, current }: {
  me: Me; go: (r: Route) => void; ask: Ask; onClose: () => void; current: { area: Area; film: string };
}) {
  const { lib, cards, err, refresh } = useLibrary();
  return (
    <Modal onClose={onClose} label={`${placeName(me)} Library`} wide>
      <h2 className="font-display text-2xl font-semibold">{placeName(me)} Library</h2>
      <p className="mb-4 font-mono text-[12px] text-ink-faint">{rootName(me, lib?.store)}</p>
      <LibraryHead me={me} lib={lib} onRefresh={refresh} busy={!lib && !err} />
      <div className="mt-4 max-h-[65vh] overflow-y-auto pr-1">
        {err && <p className="text-[13px] text-cinnabar">{err}</p>}
        {!lib && !err && <div className="flex justify-center p-10 text-ink-faint"><LoaderCircle className="animate-spin" /></div>}
        {lib && <Productions me={me} lib={lib} cards={cards} go={(r) => { onClose(); go(r); }} ask={ask} refresh={refresh} current={current} />}
      </div>
    </Modal>
  );
}
