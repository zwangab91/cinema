// Step 01 · Story: the poem cut into shots. The storyboard lists the acts and, for each shot, what the later steps are
// given: its line (05 Sound), its picture text (03 Key frames) and its motion text and camera (04 Clips), with the cast
// in it (02) and its key frame once made. The screenplay is the same film as film.py exports it to read.
import { MapPin, StickyNote } from 'lucide-react';
import { useMemo } from 'react';
import { media } from '../api';
import type { FilmView, Shot, ShotEdits } from '../types';
import { clock, cx, VERDICT_STYLE } from '../util';
import { Tabs } from './kit';
import { Script, shotLinks } from './Script';
import type { StageProps } from './stage';
import { StepHead } from './Step';

const TABS = [
  { id: 'story', label: 'Storyboard' },
  { id: 'script', label: 'Screenplay' },
] as const;

export function Story(p: StageProps) {
  const on = p.stage === 'script' ? 'script' : 'story';
  return (
    <div className="space-y-4">
      <StepHead step="story" p={p}>
        <Tabs label="View" items={TABS} on={on} onPick={(id) => p.openStage(id)} />
      </StepHead>
      {!p.view.shots.length && <p className="text-[13px] text-ink-faint">This version has no shots.</p>}
      {on === 'story' ? <Storyboard {...p} /> : <Script {...p} />}
    </div>
  );
}

/** The clip prompt without the look every clip prompt starts with (STYLE_VIDEO), which the Cast & Look step shows. */
export function motionText(view: FilmView, prompt?: string | null): string | null {
  if (!prompt) return null;
  const look = view.style.find((s) => s.id === 'STYLE_VIDEO')?.text?.trim();
  if (look && prompt.startsWith(look)) return prompt.slice(look.length).replace(/^[.\s]+/, '');
  return prompt;
}

/** A shot's picture text as it stands: rewritten on the site, else as the film writes it, else as its key frame recorded it. */
export const pictureOf = (s: Shot, e?: ShotEdits) => e?.still_prompt || s.prompts?.still || s.stills[0]?.written || null;

/** A shot's motion text (its clip prompt without the look), the same way. */
export const motionOf = (view: FilmView, s: Shot, e?: ShotEdits) =>
  e?.video_prompt || motionText(view, s.prompts?.video || s.clip?.written);

function Storyboard(p: StageProps) {
  const { view, edits, editable, update, openShot, filmAt, openStage } = p;
  const byId = useMemo(() => new Map(view.shots.map((s) => [s.id, s])), [view.shots]);
  const links = useMemo(() => shotLinks(view), [view]);
  return (
    <div className="space-y-6">
      {view.acts.map((a) => (
        <section key={a.id}>
          <div className="mb-2 flex items-baseline gap-3">
            <h3 className="font-display text-xl font-semibold">{a.zh || a.en}</h3>
            {a.zh && <span className="text-ink-muted">{a.en}</span>}
            <button type="button" onClick={() => filmAt(a.start)} className="ml-auto font-mono text-[11px] text-ink-faint hover:text-cinnabar">
              {clock(a.start)} – {clock(a.end)} · {a.shots.length} shots
            </button>
          </div>
          <div className="overflow-hidden rounded-lg border border-hairline bg-surface">
            {a.shots.map((id, i) => {
              const s = byId.get(id);
              return s ? <Board key={id} s={s} first={i === 0} p={p} cast={links[id]?.cast || []} onCast={(c) => openStage('cast', c)} onOpen={() => openShot(id)} /> : null;
            })}
          </div>
        </section>
      ))}
      <section className="rounded-lg border border-hairline bg-surface p-4">
        <div className="mb-1.5 text-[12px] font-semibold text-ink-muted">Notes on the whole film</div>
        <textarea rows={2} disabled={!editable} value={edits.film.note || ''}
          placeholder={editable ? 'Pacing, the score, the look across shots…' : 'No note'}
          onChange={(e) => update((x) => ({ ...x, film: e.target.value ? { note: e.target.value } : {} }))}
          className="w-full rounded-md border border-hairline px-2.5 py-2 text-[13px] outline-none focus:border-ink-muted disabled:bg-muted/50" />
      </section>
    </div>
  );
}

function Board({ s, first, p, cast, onCast, onOpen }: {
  s: Shot; first: boolean; p: StageProps; cast: { id: string; name: string }[]; onCast: (id: string) => void; onOpen: () => void;
}) {
  const e = p.edits.shots[s.id];
  const v = e?.verdict ? VERDICT_STYLE[e.verdict] : null;
  const picture = pictureOf(s, e);
  const motion = motionOf(p.view, s, e);
  return (
    <div className={cx('grid grid-cols-[120px_minmax(0,1fr)] gap-3 p-2.5 sm:grid-cols-[150px_minmax(0,1fr)]', !first && 'border-t border-hairline')}>
      <button type="button" onClick={onOpen} className="block text-left" title={`Open shot ${s.id}`}>
        <div className="relative aspect-video overflow-hidden rounded bg-muted">
          {s.stills[0] && <img src={media(s.stills[0].url)} alt={s.id} loading="lazy" className="h-full w-full object-cover" />}
          {!s.stills[0] && <span className="absolute inset-0 flex items-center justify-center text-[11px] text-ink-faint">no key frame</span>}
        </div>
        <div className="mt-1 flex items-baseline gap-1.5 font-mono text-[11px] text-ink-muted">
          <span className="text-[12.5px] font-semibold text-ink hover:text-cinnabar">{s.id}</span>
          <span>{clock(s.start)}</span>
          <span className="text-ink-faint">{s.dur.toFixed(1)} s</span>
        </div>
      </button>
      <div className="min-w-0 space-y-1.5 text-[13px]">
        <div className="flex flex-wrap items-start gap-x-3 gap-y-1">
          <div className="min-w-0 flex-1">
            {s.line.zh && <div className="font-display">{s.line.zh}</div>}
            {s.line.en && <div className="text-ink-muted">{s.line.en}</div>}
            {!s.line.zh && !s.line.en && <div className="text-ink-faint">No line</div>}
          </div>
          <div className="flex flex-wrap items-center justify-end gap-1">
            {cast.map((c) => (
              <button key={c.id} type="button" onClick={() => onCast(c.id)} title="In 02 Cast & Look"
                className="rounded-full border border-hairline px-2 py-0.5 text-[11px] text-ink-muted hover:border-ink-muted hover:text-ink">
                {c.name}
              </button>
            ))}
            {v && <span className={cx('rounded-full border px-2 py-0.5 text-[11px] font-semibold', v.chip)}>{v.label}</span>}
            {!!e?.marks?.length && (
              <span className="inline-flex items-center gap-0.5 rounded-full border border-hairline px-2 py-0.5 text-[11px] text-ink-muted">
                <MapPin size={10} /> {e.marks.length}
              </span>
            )}
          </div>
        </div>
        <Field label="Picture" to="03 Key frames" text={picture} edited={!!e?.still_prompt}
          more={s.prompts?.reuses ? `Uses the key frame of ${s.prompts.reuses}` : undefined} />
        <Field label="Motion" to="04 Clips" text={motion} edited={!!e?.video_prompt} />
        {s.camera && <Field label="Camera" to="04 Clips" text={s.camera.replace(/_/g, ' ')} edited={false} />}
        {e?.note && (
          <div className="flex items-start gap-1 text-[12px] text-amber">
            <StickyNote size={12} className="mt-0.5 shrink-0" /> <span className="line-clamp-2">{e.note}</span>
          </div>
        )}
      </div>
    </div>
  );
}

function Field({ label, to, text, edited, more }: { label: string; to: string; text?: string | null; edited: boolean; more?: string }) {
  return (
    <div className="grid grid-cols-[64px_minmax(0,1fr)] gap-2 text-[12px]">
      <div className="pt-px text-[11.5px] font-semibold text-ink-muted" title={`Sent to ${to}`}>
        {label}
      </div>
      <div className="min-w-0">
        {text ? <p className="line-clamp-2 text-ink-muted" title={text}>{text}</p> : <p className="text-ink-faint">{more || 'Not written'}</p>}
        {edited && <span className="text-[11px] text-amber">rewritten here, not yet made</span>}
        {text && more && <span className="text-[11px] text-ink-faint">{more}</span>}
      </div>
    </div>
  );
}
