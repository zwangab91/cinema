// The takes of one slot from the takes index (every version of the film and its related films): each with where it
// was made, its model, and "Use this take".
import { LoaderCircle } from 'lucide-react';
import { media } from '../api';
import type { FilmView, TakeRef } from '../types';
import { baseName, cx } from '../util';
import { Chip, UseTake, useMore } from './kit';
import type { Takes } from './takes';
import { takeFrom } from './takes';

interface Props {
  view: FilmView;
  takes: Takes;
  slots: string[]; // "image:B11", ...
  as: 'image' | 'video' | 'audio';
  skip: Set<string>; // keys or links already shown (this version's own takes)
  inUse: (key: string) => boolean;
  picked?: string;
  editable: boolean;
  onPick: (key: string | undefined) => void;
  onZoom?: (url: string) => void;
  limit?: number;
  extra?: (r: TakeRef) => React.ReactNode; // e.g. "with picture" for a cue's take
}

export function TakeRefs({ view, takes, slots, as, skip, inUse, picked, editable, onPick, onZoom, limit = 12, extra }: Props) {
  const seen = new Set<string>();
  const refs: TakeRef[] = [];
  for (const s of slots)
    for (const r of takes.of(s)) {
      if (skip.has(r.key) || skip.has(r.url) || seen.has(r.url)) continue;
      seen.add(r.url);
      refs.push(r);
    }
  const [shown, more] = useMore(refs, limit);
  if (takes.state === 'idle' || takes.state === 'loading')
    return (
      <p className="flex items-center gap-1.5 text-[12px] text-ink-faint">
        <LoaderCircle size={12} className="animate-spin" /> Looking through every version…
      </p>
    );
  if (takes.state === 'error') return <p className="text-[12px] text-ink-faint">{takes.error}</p>;
  if (!refs.length) return <p className="text-[12px] text-ink-faint">No takes in other versions.</p>;
  const label = (r: TakeRef) => (
    <div className="flex flex-wrap items-center gap-1">
      <span className="font-mono text-[11px] font-semibold" title={`${r.key}${r.route ? ` · ${r.route}` : ''}`}>{r.take || baseName(r.file || r.key)}</span>
      <Chip>{takeFrom(view, r)}</Chip>
      {r.chosen && <Chip title="The take that version used">used there</Chip>}
    </div>
  );
  const use = (r: TakeRef) => (
    <UseTake inUse={inUse(r.key)} picked={picked === r.key} editable={editable} onUse={() => onPick(r.key)} onUndo={() => onPick(undefined)} />
  );
  return (
    <div className="space-y-2">
      {as === 'audio' ? (
        <ul className="divide-y divide-hairline rounded-md border border-hairline bg-surface">
          {shown.map((r) => (
            <li key={r.key} className={cx('flex flex-wrap items-center gap-2 px-2 py-1.5', picked === r.key && 'bg-leaf/5')}>
              <div className="min-w-[10rem] flex-1">{label(r)}</div>
              <audio controls preload="none" src={media(r.url)} className="h-8 w-full max-w-[260px]" aria-label={`Play ${r.take || r.key}`} />
              {extra?.(r)}
              {use(r)}
            </li>
          ))}
        </ul>
      ) : (
        <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fill, minmax(180px, 1fr))' }}>
          {shown.map((r) => (
            <div key={r.key} className={cx('overflow-hidden rounded-md border bg-surface', picked === r.key ? 'border-leaf' : 'border-hairline')}>
              {as === 'image' ? (
                <button type="button" className="block w-full bg-black" onClick={() => onZoom?.(media(r.url))} aria-label={`Look at ${r.key}`}>
                  <img src={media(r.url)} alt={r.key} loading="lazy" className="aspect-video w-full object-contain" />
                </button>
              ) : (
                <video controls preload="none" playsInline muted src={media(r.url)} className="aspect-video w-full bg-black" aria-label={`Play ${r.key}`} />
              )}
              <div className="space-y-1 p-1.5">
                {label(r)}
                {use(r)}
              </div>
            </div>
          ))}
        </div>
      )}
      {more}
    </div>
  );
}

/** One take of this version as a row: its name, a player, and "Use this take". */
export function AudioTake({ name, url, note, extra, use, picked }: {
  name: string; url: string; note?: React.ReactNode; extra?: React.ReactNode; use: React.ReactNode; picked?: boolean;
}) {
  return (
    <li className={cx('flex flex-wrap items-center gap-2 px-2 py-1.5', picked && 'bg-leaf/5')}>
      <div className="min-w-[8rem] flex-1">
        <span className="font-mono text-[11px] font-semibold">{name}</span>
        {note && <span className="ml-1.5 text-[11px] text-ink-faint">{note}</span>}
      </div>
      <audio controls preload="none" src={media(url)} className="h-8 w-full max-w-[260px]" aria-label={`Play ${name}`} />
      {extra}
      {use}
    </li>
  );
}
