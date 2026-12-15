// One shot, everything about it: its key frames with the prompts that made them, the takes set aside, its clip stepped
// frame by frame, the voice heard in it, the paper (line, caption, camera), and the notes on it. Its earlier takes from
// every version (the takes index) can be used instead, and a retake of the key frame or the clip requested.
import { ArrowLeft, ArrowRight, Clapperboard, Flag, Maximize2, Mic, X } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { media } from '../api';
import type { Edits, FilmView, Mark, Shot } from '../types';
import { clock, cx, setShot, usd, when } from '../util';
import { frameOf, seekFrame, useFrameClock, useStepKeys, VideoStage } from './player';
import { Chip as TagChip, UseTake } from './kit';
import { Retakes } from './Retake';
import { ShotNotes } from './ShotNotes';
import { TakeRefs } from './TakeRefs';
import type { Takes } from './takes';
import { useTakesOnOpen } from './takes';

interface Props {
  view: FilmView;
  shot: Shot;
  edits: Edits;
  editable: boolean;
  update: (fn: (e: Edits) => Edits) => void;
  onShot: (id: string) => void;
  onFilmAt: (t: number) => void;
  takes: Takes;
}

export function ShotPage({ view, shot, edits, editable, update, onShot, onFilmAt, takes }: Props) {
  useTakesOnOpen(takes);
  const i = view.shots.indexOf(shot);
  const prev = view.shots[i - 1];
  const next = view.shots[i + 1];
  const ref = useRef<HTMLVideoElement>(null);
  const src = shot.clip ? media(shot.clip.url) : '';
  const c = useFrameClock(ref, view.fps, src);
  const [zoom, setZoom] = useState<string | null>(null);
  const se = edits.shots[shot.id] || {};
  const stillKeys = new Set(shot.stills.map((s) => s.key));
  const stillInUse = (key: string) => !se.still_pick && stillKeys.has(key);
  const pickStill = (key: string | undefined) =>
    update((e) => setShot(e, shot.id, { still_pick: key && !stillKeys.has(key) ? key : undefined }));
  const pickClip = (key: string | undefined) =>
    update((e) => setShot(e, shot.id, { clip_pick: key && key !== shot.clip?.key ? key : undefined }));
  const stillSlots = shot.stills.length ? shot.stills.map((s) => `image:${s.id}`) : [`image:${shot.id}`];
  const act = view.acts.find((a) => a.id === shot.act);

  const step = (n: number) => {
    const v = ref.current;
    if (!v) return;
    v.pause();
    seekFrame(v, frameOf(v.currentTime, view.fps) + n, view.fps);
  };
  const mark = () => {
    if (!editable || !shot.clip) return;
    const m: Mark = { frame: c.frame, where: 'clip', note: '' };
    update((e) => {
      const cur = e.shots[shot.id]?.marks || [];
      if (cur.some((x) => x.where === 'clip' && x.frame === m.frame)) return e;
      return setShot(e, shot.id, { marks: [...cur, m].sort((a, b) => (a.where + a.frame).localeCompare(b.where + b.frame)) });
    });
  };
  useStepKeys(
    {
      step,
      toggle: () => {
        const v = ref.current;
        if (v) v.paused ? v.play().catch(() => undefined) : v.pause();
      },
      prevShot: () => prev && onShot(prev.id),
      nextShot: () => next && onShot(next.id),
      mark,
    },
    view.fps,
    !zoom,
  );
  useEffect(() => {
    if (!zoom) return;
    const on = (e: KeyboardEvent) => e.key === 'Escape' && setZoom(null);
    window.addEventListener('keydown', on);
    return () => window.removeEventListener('keydown', on);
  }, [zoom]);

  const jump = (m: Mark) => {
    if (m.where === 'film') onFilmAt((m.frame + 0.25) / view.fps);
    else if (ref.current) seekFrame(ref.current, m.frame, view.fps);
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <div className="text-[12px] text-ink-faint">
            {act ? `${act.zh} ${act.en}` : shot.act} · shot {i + 1} of {view.shots.length}
          </div>
          <h2 className="font-display text-3xl font-semibold tracking-tight">{shot.id}</h2>
          <div className="mt-1 font-mono text-[12px] text-ink-muted">
            {clock(shot.start)} – {clock(shot.start + shot.dur)} · {shot.dur.toFixed(2)} s · {Math.round(shot.dur * view.fps)} frames
            {shot.transition ? ` · ${shot.transition}` : ''}
          </div>
        </div>
        <div className="flex gap-2">
          <button type="button" disabled={!prev} onClick={() => prev && onShot(prev.id)} title="The shot before ([)"
            className="inline-flex items-center gap-1 rounded-md border border-hairline bg-surface px-3 py-1.5 text-[12px] font-semibold hover:bg-muted disabled:opacity-40">
            <ArrowLeft size={14} /> {prev?.id || ''}
          </button>
          <button type="button" onClick={() => onFilmAt(shot.start)}
            className="inline-flex items-center gap-1 rounded-md border border-hairline bg-surface px-3 py-1.5 text-[12px] font-semibold hover:bg-muted">
            <Clapperboard size={14} /> In the film
          </button>
          <button type="button" disabled={!next} onClick={() => next && onShot(next.id)} title="The shot after (])"
            className="inline-flex items-center gap-1 rounded-md border border-hairline bg-surface px-3 py-1.5 text-[12px] font-semibold hover:bg-muted disabled:opacity-40">
            {next?.id || ''} <ArrowRight size={14} />
          </button>
        </div>
      </div>

      <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_380px]">
        <div className="min-w-0 space-y-5">
          {(shot.line.zh || shot.line.en || shot.caption || shot.camera) && (
            <section className="rounded-lg border border-hairline bg-surface p-4">
              {shot.line.zh && <p className="font-display text-xl">{shot.line.zh}</p>}
              {shot.line.en && <p className="text-ink-muted">{shot.line.en}</p>}
              <dl className="mt-3 grid gap-x-6 gap-y-1 text-[12px] sm:grid-cols-2">
                {shot.caption && <Field k="Caption" v={shot.caption} />}
                {shot.camera && <Field k="Camera" v={shot.camera} />}
                {shot.line.at != null && <Field k="Line at" v={`${shot.line.at} s into the shot`} />}
                {shot.spoken && <Field k="Spoken on camera" v={String(shot.spoken)} />}
                {shot.atmosphere.length > 0 && <Field k="Atmosphere" v={shot.atmosphere.join(', ')} />}
                {shot.ambience.length > 0 && <Field k="Ambience" v={shot.ambience.join(', ')} />}
                {shot.effects.length > 0 && <Field k="Effects" v={shot.effects.join(', ')} />}
              </dl>
            </section>
          )}

          <section>
            <h3 className="mb-2 flex items-center gap-2 text-[11px] font-semibold uppercase tracking-wide text-ink-faint">
              Key frame{shot.stills.length > 1 ? 's' : ''}
              {se.still_pick && <TagChip tone="leaf">take changed: {se.still_pick.split('/').pop()}</TagChip>}
            </h3>
            {!shot.stills.length && <p className="text-[13px] text-ink-faint">No key frame in this version.</p>}
            <div className="space-y-4">
              {shot.stills.map((s) => (
                <article key={s.key} className="overflow-hidden rounded-lg border border-hairline bg-surface">
                  <div className="grid gap-0 lg:grid-cols-[minmax(0,1.15fr)_minmax(0,1fr)]">
                    <button type="button" className="group relative block bg-black" onClick={() => setZoom(media(s.url))} aria-label={`Look at ${s.id}`}>
                      <img src={media(s.url)} alt={s.id} loading="lazy" className="aspect-video w-full object-contain" />
                      <span className="absolute right-2 top-2 rounded bg-black/50 p-1 text-white opacity-0 group-hover:opacity-100">
                        <Maximize2 size={14} />
                      </span>
                    </button>
                    <div className="space-y-2 p-3 text-[12px]">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className="font-mono font-semibold">{s.id}</span>
                        {s.reused && <Chip>reuses {s.reused}</Chip>}
                        {s.route && <Chip>{s.route}</Chip>}
                        {s.cost != null && <Chip>{usd(s.cost)}</Chip>}
                        {s.since != null && <Chip>since v{s.since}</Chip>}
                      </div>
                      <Prompt label="Prompt as sent" text={s.prompt} />
                      {s.written && s.written !== s.prompt && <Prompt label="As written in the shot list" text={s.written} />}
                      {!!s.references?.length && (
                        <p className="text-ink-muted">References: <span className="font-mono">{s.references.join(', ')}</span></p>
                      )}
                      {(s.asked || s.made) && (
                        <p className="text-ink-faint">{s.asked ? `asked ${when(s.asked)}` : ''}{s.made ? ` · ${s.made}` : ''}</p>
                      )}
                      <Retakes view={view} edits={edits} update={update} editable={editable} kind="image" target={s.id}
                        prompt={se.still_prompt || s.prompt || s.written} route={s.route}
                        label={`Request a retake of key frame ${s.id}`} />
                    </div>
                  </div>
                </article>
              ))}
            </div>
          </section>

          {shot.takes.length > 0 && (
            <section>
              <h3 className="mb-2 text-[11px] font-semibold uppercase tracking-wide text-ink-faint">
                Takes set aside ({shot.takes.length})
              </h3>
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                {shot.takes.map((t) => (
                  <div key={t.key}
                    className={cx('overflow-hidden rounded-lg border bg-surface text-left', se.still_pick === t.key ? 'border-leaf' : 'border-hairline')}>
                    <button type="button" onClick={() => setZoom(media(t.url))} className="block w-full" aria-label={`Look at ${t.frame || t.key}`}>
                      <img src={media(t.url)} alt={t.frame || ''} loading="lazy" className="aspect-video w-full bg-black object-contain" />
                    </button>
                    <div className="space-y-1 p-2 text-[11px] text-ink-muted">
                      <div>
                        <span className="font-mono">{t.frame}</span>
                        {t.version != null && ` · made in v${t.version}`}
                        {t.route && ` · ${t.route}`}
                        {t.cost != null && ` · ${usd(t.cost)}`}
                      </div>
                      {t.prompt && <span className="line-clamp-3 block text-ink-faint">{t.prompt}</span>}
                      <UseTake inUse={false} picked={se.still_pick === t.key} editable={editable}
                        onUse={() => pickStill(t.key)} onUndo={() => pickStill(undefined)} />
                    </div>
                  </div>
                ))}
              </div>
            </section>
          )}

          <section>
            <h3 className="mb-2 text-[11px] font-semibold uppercase tracking-wide text-ink-faint">Earlier takes of the key frame</h3>
            <TakeRefs view={view} takes={takes} slots={stillSlots} as="image"
              skip={new Set([...stillKeys, ...shot.takes.map((t) => t.key)])} inUse={stillInUse} picked={se.still_pick}
              editable={editable} onPick={pickStill} onZoom={setZoom} />
          </section>

          <section>
            <h3 className="mb-2 flex items-center gap-2 text-[11px] font-semibold uppercase tracking-wide text-ink-faint">
              Clip
              {se.clip_pick && <TagChip tone="leaf">take changed: {se.clip_pick.split('/').pop()}</TagChip>}
            </h3>
            {!shot.clip && <p className="text-[13px] text-ink-faint">No clip in this version.</p>}
            {shot.clip && (
              <div className="space-y-2">
                <VideoStage src={src} fps={view.fps} videoRef={ref} clock={c} compact onStep={step}
                  poster={shot.stills[0] ? media(shot.stills[0].url) : undefined} label={`${shot.id} clip`} />
                <div className="flex flex-wrap items-center gap-2">
                  <button type="button" disabled={!editable} onClick={mark}
                    className="inline-flex items-center gap-1.5 rounded-md bg-ink px-3 py-1.5 text-[12px] font-semibold text-white hover:bg-black disabled:opacity-40">
                    <Flag size={13} /> Mark clip frame {c.frame}
                  </button>
                  {shot.clip.route && <Chip>{shot.clip.route}</Chip>}
                  {shot.clip.cost != null && <Chip>{usd(shot.clip.cost)}</Chip>}
                  {shot.clip.seconds != null && <Chip>asked {shot.clip.seconds} s</Chip>}
                  {shot.clip.startFrame && <Chip>starts on {shot.clip.startFrame}</Chip>}
                </div>
                <div className="rounded-lg border border-hairline bg-surface p-3 text-[12px]">
                  <Prompt label="Clip prompt as sent" text={shot.clip.prompt} />
                  {shot.clip.written && shot.clip.written !== shot.clip.prompt && (
                    <div className="mt-2"><Prompt label="As written in the shot list" text={shot.clip.written} /></div>
                  )}
                  {shot.clip.settings && Object.keys(shot.clip.settings).length > 0 && (
                    <p className="mt-2 font-mono text-[11px] text-ink-faint">{JSON.stringify(shot.clip.settings)}</p>
                  )}
                </div>
              </div>
            )}
            <div className="mt-2">
              <Retakes view={view} edits={edits} update={update} editable={editable} kind="video" target={shot.id}
                prompt={se.video_prompt || shot.clip?.prompt || shot.clip?.written} route={shot.clip?.route}
                label={shot.clip ? 'Request a retake of the clip' : 'Request a clip'} />
            </div>
          </section>

          <section>
            <h3 className="mb-2 text-[11px] font-semibold uppercase tracking-wide text-ink-faint">Earlier takes of the clip</h3>
            <TakeRefs view={view} takes={takes} slots={[`video:${shot.id}`]} as="video"
              skip={new Set(shot.clip ? [shot.clip.key] : [])} inUse={(k) => !se.clip_pick && k === shot.clip?.key}
              picked={se.clip_pick} editable={editable} onPick={pickClip} limit={8} />
          </section>

          {shot.voice.length > 0 && (
            <section>
              <h3 className="mb-2 text-[11px] font-semibold uppercase tracking-wide text-ink-faint">Voice heard in this shot</h3>
              <div className="grid gap-2 sm:grid-cols-2">
                {shot.voice.map((v) => (
                  <div key={v.key} className="rounded-lg border border-hairline bg-surface p-2">
                    <div className="mb-1 flex items-center gap-1.5 font-mono text-[11px] text-ink-muted">
                      <Mic size={12} /> {v.id} · at {clock(v.t)} · {v.dur?.toFixed?.(2)} s
                    </div>
                    <audio controls preload="none" src={media(v.url)} className="w-full" />
                  </div>
                ))}
              </div>
            </section>
          )}
        </div>

        <aside className="space-y-3 xl:sticky xl:top-[132px] xl:self-start">
          <div className="rounded-lg border border-hairline bg-surface p-3">
            <ShotNotes shot={shot} edits={edits} fps={view.fps} editable={editable} update={update} prompts onJump={jump} />
          </div>
          <p className="text-[11px] text-ink-faint">Keys: ← → one frame of the clip · [ ] shot before / after · M mark this clip frame</p>
        </aside>
      </div>

      {zoom && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/85 p-6" onClick={() => setZoom(null)}>
          <button type="button" className="absolute right-4 top-4 rounded-full bg-white/10 p-2 text-white hover:bg-white/20" title="Close (Esc)" aria-label="Close">
            <X size={18} />
          </button>
          <img src={zoom} alt="" className="max-h-full max-w-full object-contain" />
        </div>
      )}
    </div>
  );
}

function Field({ k, v }: { k: string; v: string }) {
  return (
    <div className="flex gap-2">
      <dt className="shrink-0 text-ink-faint">{k}</dt>
      <dd className="text-ink-muted">{v}</dd>
    </div>
  );
}

function Chip({ children }: { children: React.ReactNode }) {
  return <span className="rounded-full border border-hairline bg-canvas px-2 py-0.5 font-mono text-[10px] text-ink-muted">{children}</span>;
}

function Prompt({ label, text }: { label: string; text?: string }) {
  const [open, setOpen] = useState(false);
  if (!text) return <p className="text-ink-faint">{label}: not recorded in this version</p>;
  return (
    <div>
      <div className="mb-0.5 text-[10px] font-semibold uppercase tracking-wide text-ink-faint">{label}</div>
      <p className={cx('whitespace-pre-wrap font-mono text-[11.5px] leading-relaxed text-ink', !open && 'line-clamp-6')}>{text}</p>
      {text.length > 400 && (
        <button type="button" className="mt-0.5 text-[11px] text-ink-muted underline" onClick={() => setOpen(!open)}>
          {open ? 'less' : 'all of it'}
        </button>
      )}
    </div>
  );
}
