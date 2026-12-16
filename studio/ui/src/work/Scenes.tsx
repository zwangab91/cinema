// The film scene by scene: its acts, each shot with its key frame, time, line and notes; and the note on the film.
import { MapPin, StickyNote } from 'lucide-react';
import { media } from '../api';
import type { Edits, FilmView } from '../types';
import { clock, cx, VERDICT_STYLE } from '../util';

interface Props {
  view: FilmView;
  edits: Edits;
  editable: boolean;
  update: (fn: (e: Edits) => Edits) => void;
  onOpenShot: (id: string) => void;
  onFilmAt: (t: number) => void;
  /** only these shots (a version that holds some of the film's shots); null: every shot */
  only?: Set<string> | null;
}

export function Scenes({ view, edits, editable, update, onOpenShot, onFilmAt, only = null }: Props) {
  const byId = new Map(view.shots.map((s) => [s.id, s]));
  return (
    <div className="space-y-6">
      <section className="rounded-lg border border-hairline bg-surface p-4">
        <div className="mb-1.5 text-[11px] font-semibold uppercase tracking-wide text-ink-faint">Notes on the whole film</div>
        <textarea rows={3} disabled={!editable} value={edits.film.note || ''}
          placeholder={editable ? 'Pacing, the score, the look across shots…' : 'No note'}
          onChange={(e) => update((x) => ({ ...x, film: e.target.value ? { note: e.target.value } : {} }))}
          className="w-full rounded-md border border-hairline px-2.5 py-2 text-[13px] outline-none focus:border-ink-muted disabled:bg-muted/50" />
      </section>
      {view.acts.map((act) => ({ ...act, shots: only ? act.shots.filter((id) => only.has(id)) : act.shots }))
        .filter((a) => a.shots.length).map((a) => (
        <section key={a.id}>
          <div className="mb-2 flex items-baseline gap-3">
            <h3 className="font-display text-xl font-semibold">{a.zh || a.en}</h3>
            {a.zh && <span className="text-ink-muted">{a.en}</span>}
            <button type="button" onClick={() => onFilmAt(a.start)} className="ml-auto font-mono text-[11px] text-ink-faint hover:text-cinnabar">
              {clock(a.start)} – {clock(a.end)} · {a.shots.length} shots
            </button>
          </div>
          <div className="overflow-hidden rounded-lg border border-hairline bg-surface">
            {a.shots.map((id, i) => {
              const s = byId.get(id);
              if (!s) return null;
              const e = edits.shots[id];
              const v = e?.verdict ? VERDICT_STYLE[e.verdict] : null;
              return (
                <button key={id} type="button" onClick={() => onOpenShot(id)}
                  className={cx('grid w-full grid-cols-[132px_minmax(0,1fr)] gap-3 p-2 text-left hover:bg-canvas sm:grid-cols-[160px_70px_minmax(0,1fr)_170px]',
                    i > 0 && 'border-t border-hairline')}>
                  <div className="relative aspect-video overflow-hidden rounded bg-muted">
                    {s.stills[0] && <img src={media(s.stills[0].url)} alt={id} loading="lazy" className="h-full w-full object-cover" />}
                    {s.stills.length > 1 && (
                      <span className="absolute bottom-1 right-1 rounded bg-black/60 px-1 font-mono text-[9px] text-white">+{s.stills.length - 1}</span>
                    )}
                  </div>
                  <div className="hidden font-mono text-[11px] leading-5 text-ink-muted sm:block">
                    <div className="text-[13px] font-semibold text-ink">{id}</div>
                    <div>{clock(s.start)}</div>
                    <div>{s.dur.toFixed(2)} s</div>
                  </div>
                  <div className="min-w-0 text-[13px]">
                    <div className="font-mono text-[12px] font-semibold sm:hidden">{id} · {clock(s.start)}</div>
                    {s.line.zh && <div className="font-display">{s.line.zh}</div>}
                    {s.line.en && <div className="text-ink-muted">{s.line.en}</div>}
                    {s.caption && <div className="mt-0.5 line-clamp-2 text-[12px] text-ink-faint">{s.caption}</div>}
                    {e?.note && (
                      <div className="mt-1 flex items-start gap-1 text-[12px] text-amber">
                        <StickyNote size={12} className="mt-0.5 shrink-0" /> <span className="line-clamp-2">{e.note}</span>
                      </div>
                    )}
                  </div>
                  <div className="col-span-2 flex flex-wrap items-start justify-end gap-1 sm:col-span-1">
                    {v && <span className={cx('rounded-full border px-2 py-0.5 text-[11px] font-semibold', v.chip)}>{v.label}</span>}
                    {!!e?.marks?.length && (
                      <span className="inline-flex items-center gap-0.5 rounded-full border border-hairline px-2 py-0.5 text-[11px] text-ink-muted">
                        <MapPin size={10} /> {e.marks.length}
                      </span>
                    )}
                    {(e?.still_prompt || e?.video_prompt) && (
                      <span className="rounded-full border border-hairline px-2 py-0.5 text-[11px] text-ink-muted">new prompt</span>
                    )}
                    {!s.clip && <span className="rounded-full bg-muted px-2 py-0.5 text-[11px] text-ink-faint">no clip</span>}
                  </div>
                </button>
              );
            })}
          </div>
        </section>
      ))}
    </div>
  );
}
