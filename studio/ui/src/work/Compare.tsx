// Watch › Compare: a second picture with the one playing, at the same frame on the same transport: another render of
// this version, or the same render of another version of the film (its view loaded as the Versions page loads one).
// Side by side, or a wipe with one slider.
import { Columns2 } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import type { ReactNode, RefObject } from 'react';
import { api, media } from '../api';
import type { FilmView, Render, VersionRow } from '../types';
import { cx } from '../util';
import { Tabs } from './kit';
import type { Playable } from './transport';
import { useFollow } from './transport';

const LAYOUTS = [
  { id: 'side', label: 'Side by side' },
  { id: 'wipe', label: 'Wipe' },
] as const;
type Layout = (typeof LAYOUTS)[number]['id'];
type Other = { url: string; tag: string; title: string } | { error: string } | null;

/** The Compare toggle, its bar (what with, how), and the picture laid out with the other one (none while off). */
export function useCompare(view: FilmView, render: Render | undefined, master: RefObject<Playable | null>) {
  const video = useRef<HTMLVideoElement>(null);
  const film = `${view.area}/${view.film}`;
  const [on, setOn] = useState(false);
  const [layout, setLayout] = useState<Layout>('side');
  const [split, setSplit] = useState(50);
  const [pick, setPick] = useState<string | null>(null);
  const [rows, setRows] = useState<{ film: string; rows: VersionRow[] } | null>(null);
  const [views, setViews] = useState<Record<string, FilmView | string>>({}); // "<film>@<n>": its view, or why it did not load
  const videos = view.renders.filter((r) => r.kind === 'video');
  const mine = videos.filter((r) => r.key !== render?.key);
  const listed = rows?.film === film ? rows.rows : null;

  useEffect(() => {
    if (!on || listed) return;
    let alive = true;
    api.versions(view.area, view.film)
      .then((v) => alive && setRows({ film, rows: v.versions }))
      .catch(() => alive && setRows({ film, rows: [] }));
    return () => {
      alive = false;
    };
  }, [on, listed, film, view.area, view.film]);

  const others = (listed || []).filter((r) => r.version !== view.version && r.renders > 0).sort((a, b) => b.version - a.version);
  const fallback = mine[0] ? `r:${mine[0].key}` : others.length ? `v:${(others.find((r) => r.version < view.version) || others[0]).version}` : null;
  const valid = (c: string | null) => !!c && (c.startsWith('r:') ? mine.some((r) => `r:${r.key}` === c) : others.some((r) => `v:${r.version}` === c));
  const choice = valid(pick) ? pick : fallback;
  const n = choice?.startsWith('v:') ? Number(choice.slice(2)) : null;
  const vk = n != null ? `${film}@${n}` : '';

  useEffect(() => {
    if (!on || n == null || views[vk]) return;
    let alive = true;
    api.film(view.area, view.film, n)
      .then((v) => alive && setViews((x) => ({ ...x, [vk]: v })))
      .catch((e) => alive && setViews((x) => ({ ...x, [vk]: (e as Error).message })));
    return () => {
      alive = false;
    };
  }, [on, n, vk, views, view.area, view.film]);

  let other: Other = null;
  if (choice?.startsWith('r:')) {
    const r = mine.find((x) => `r:${x.key}` === choice);
    if (r) other = { url: media(r.url), tag: `B · ${r.name}`, title: r.name };
  } else if (n != null && views[vk]) {
    const v = views[vk];
    if (typeof v === 'string') other = { error: `Version ${n} did not load: ${v}` };
    else {
      const vids = v.renders.filter((r) => r.kind === 'video');
      const same = vids.find((r) => r.name === render?.name) || vids[videos.findIndex((r) => r.key === render?.key)] || vids[0];
      other = same ? { url: media(same.url), tag: `B · v${n}`, title: `Version ${n} · ${same.name}` } : { error: `Version ${n} has no render of the film.` };
    }
  }
  const b = on && other && 'url' in other ? other : null;
  useFollow(master, () => [{ el: video.current, at: 0, from: 0, to: Infinity, vol: 0 }], b ? `${b.url}|${layout}` : null);

  const toggle = (
    <button type="button" aria-pressed={on} onClick={() => setOn(!on)}
      title="Watch another render, or this render in another version, at the same frame"
      className={cx('inline-flex items-center gap-1 rounded-full border px-2.5 py-1 text-[11px] font-semibold',
        on ? 'border-cinnabar bg-cinnabar text-white' : 'border-hairline bg-surface text-ink-muted hover:bg-muted')}>
      <Columns2 size={12} /> Compare
    </button>
  );
  const bar = on ? (
    <div className="flex flex-wrap items-center gap-2 text-[12px]">
      <span className="text-ink-faint">With</span>
      <select value={choice ?? ''} onChange={(e) => setPick(e.target.value)} aria-label="Compare with"
        className="h-7 max-w-[22rem] rounded-md border border-hairline bg-surface px-1.5 text-[12px] outline-none focus:border-ink-muted">
        {!choice && <option value="">{listed ? 'nothing to compare with' : 'loading the versions…'}</option>}
        {mine.length > 0 && (
          <optgroup label="This version">
            {mine.map((r) => <option key={r.key} value={`r:${r.key}`}>{r.name}</option>)}
          </optgroup>
        )}
        {others.length > 0 && (
          <optgroup label="The same render in">
            {others.map((r) => <option key={r.version} value={`v:${r.version}`}>Version {r.version}{r.label ? ` · ${r.label}` : ''}</option>)}
          </optgroup>
        )}
      </select>
      <Tabs label="Compare as" items={LAYOUTS} on={layout} onPick={setLayout} />
      {n != null && !views[vk] && <span className="text-ink-faint">loading version {n}…</span>}
      {other && 'error' in other && <span className="text-cinnabar">{other.error}</span>}
      {listed && !choice && <span className="text-ink-faint">This film has no other render to compare with.</span>}
      {b && <span className="truncate text-ink-faint" title={b.title}>{b.title}</span>}
    </div>
  ) : null;

  const tagA = `A · ${view.draft && view.editing ? 'this draft' : `v${view.version}`}`;
  const tag = (text: string, right = false) => (
    <span className={cx('pointer-events-none absolute bottom-2 rounded bg-black/60 px-1.5 py-0.5 font-mono text-[10px] text-white/90', right ? 'right-2' : 'left-2')}>
      {text}
    </span>
  );
  const picture = b
    ? (a: ReactNode) => layout === 'side' ? (
      <div className="grid grid-cols-2 gap-0.5 bg-black">
        <div className="relative min-w-0">{a}{tag(tagA)}</div>
        <div className="relative min-w-0">
          <video ref={video} src={b.url} muted playsInline preload="auto" aria-label={`B: ${b.title}`}
            className="mx-auto block max-h-[62vh] w-full bg-black object-contain" />
          {tag(b.tag)}
        </div>
      </div>
    ) : (
      <div className="relative">
        {a}
        <div className="pointer-events-none absolute inset-0" style={{ clipPath: `inset(0 0 0 ${split}%)` }}>
          <video ref={video} src={b.url} muted playsInline preload="auto" aria-label={`B: ${b.title}`} className="h-full w-full bg-black object-contain" />
        </div>
        <div className="pointer-events-none absolute inset-y-0 -ml-px w-0.5 bg-white/80" style={{ left: `${split}%` }} />
        {tag(tagA)}
        {tag(b.tag, true)}
        <input type="range" min={0} max={100} step={0.5} value={split} onChange={(e) => setSplit(Number(e.target.value))}
          aria-label="Wipe: A on the left, B on the right" className="absolute inset-x-0 bottom-9 w-full cursor-ew-resize accent-cinnabar opacity-70 hover:opacity-100" />
      </div>
    )
    : undefined;
  return { on, toggle, bar, picture };
}
