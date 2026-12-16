// One shot, everything about it: the shot on paper (line, caption, camera), its key frame(s) and its clip on the item
// card (the take in use on top; "Use another take" opens the takes set aside and those of every other version;
// "Retake…" asks for a new one; the prompts as sent, the model and the cost are in Details), the voice heard in it,
// and the notes on it. The clip steps frame by frame (the keys are in the header's "?").
import { ArrowLeft, ArrowRight, Clapperboard, Flag, Maximize2, Mic, X } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { media } from '../api';
import type { Edits, FilmView, Mark, Shot, Still, TakeRef } from '../types';
import { baseName, clock, cx, setShot, usd, when } from '../util';
import { DrawOver } from './DrawOver';
import { Grade } from './Grade';
import { Facts, ItemCard, statusOf } from './ItemCard';
import { Prompt, UseTake } from './kit';
import { frameOf, seekFrame, useFrameClock, useStepKeys, VideoStage } from './player';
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
  const se = edits.shots[shot.id] || {};
  const clipRefs = takes.of(`video:${shot.id}`);
  const clipPicked = se.clip_pick ? clipRefs.find((r) => r.key === se.clip_pick) : undefined;
  const clipShown = clipPicked || shot.clip;
  const ref = useRef<HTMLVideoElement>(null);
  const src = clipShown ? media(clipShown.url) : '';
  const c = useFrameClock(ref, view.fps, src);
  const [zoom, setZoom] = useState<string | null>(null);
  const act = view.acts.find((a) => a.id === shot.act);
  const pickClip = (key: string | undefined) =>
    update((e) => setShot(e, shot.id, { clip_pick: key && key !== shot.clip?.key ? key : undefined }));

  const step = (n: number) => {
    const v = ref.current;
    if (!v) return;
    v.pause();
    seekFrame(v, frameOf(v.currentTime, view.fps) + n, view.fps);
  };
  const mark = () => {
    if (!editable || !shot.clip || clipPicked) return;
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

  // The mark on the frame on screen (paused on it): its drawn note shows over the clip, and can be drawn on.
  const drawn = !c.playing && shot.clip && !clipPicked
    ? (se.marks || []).find((m) => m.where === 'clip' && m.frame === c.frame) : undefined;
  const aspect = view.size?.[0] && view.size?.[1] ? view.size[0] / view.size[1] : undefined;
  const setDraw = (where: Mark['where'], frame: number, draw: Mark['draw']) =>
    update((e) => {
      const cur = e.shots[shot.id]?.marks || [];
      return setShot(e, shot.id, {
        marks: cur.map((m) => (m.where === where && m.frame === frame ? { ...m, draw: draw?.length ? draw : undefined } : m)),
      });
    });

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
          <button type="button" disabled={!prev} onClick={() => prev && onShot(prev.id)} title="The shot before"
            className="inline-flex items-center gap-1 rounded-md border border-hairline bg-surface px-3 py-1.5 text-[12px] font-semibold hover:bg-muted disabled:opacity-40">
            <ArrowLeft size={14} /> {prev?.id || ''}
          </button>
          <button type="button" onClick={() => onFilmAt(shot.start)}
            className="inline-flex items-center gap-1 rounded-md border border-hairline bg-surface px-3 py-1.5 text-[12px] font-semibold hover:bg-muted">
            <Clapperboard size={14} /> Watch in the film
          </button>
          <button type="button" disabled={!next} onClick={() => next && onShot(next.id)} title="The shot after"
            className="inline-flex items-center gap-1 rounded-md border border-hairline bg-surface px-3 py-1.5 text-[12px] font-semibold hover:bg-muted disabled:opacity-40">
            {next?.id || ''} <ArrowRight size={14} />
          </button>
        </div>
      </div>

      {/* wide: the pictures on the left, the verdict and notes beside them; narrower: the notes right under the key frame */}
      <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_340px] xl:items-start">
        <div className="min-w-0 space-y-4 xl:col-start-1 xl:row-start-1">
          {(shot.line.zh || shot.line.en || shot.caption) && (
            <section className="rounded-lg border border-hairline bg-surface p-4">
              {shot.line.zh && <p className="font-display text-xl">{shot.line.zh}</p>}
              {shot.line.en && <p className="text-ink-muted">{shot.line.en}</p>}
              {shot.caption && <p className="mt-1 text-[12px] text-ink-faint">{shot.caption}</p>}
            </section>
          )}

          {!shot.stills.length && <p className="text-[13px] text-ink-faint">No key frame in this version.</p>}
          {shot.stills.map((s) => (
            <FrameCard key={s.key} s={s} shot={shot} p={{ view, edits, editable, update, takes }} onZoom={setZoom} />
          ))}
        </div>

        <aside className="space-y-3 xl:sticky xl:top-[112px] xl:col-start-2 xl:row-span-2 xl:row-start-1">
          <div className="rounded-lg border border-hairline bg-surface p-3">
            <ShotNotes shot={shot} edits={edits} fps={view.fps} editable={editable} update={update} onJump={jump}
              prompts={!!(se.still_prompt || se.video_prompt)} />
          </div>
        </aside>

        <div className="min-w-0 space-y-4 xl:col-start-1 xl:row-start-2">

          <ItemCard edits={edits} layout="stack" view={view} editable={editable} update={update}
            title={<span className="text-[13px] font-semibold">Clip</span>}
            media={clipShown ? (
              <div className="space-y-2">
                <VideoStage src={src} fps={view.fps} videoRef={ref} clock={c} compact onStep={step}
                  poster={shot.stills[0] ? media(shot.stills[0].url) : undefined} label={`${shot.id} clip`}
                  picture={drawn ? (v) => (
                    <div className="relative">
                      {v}
                      <DrawOver strokes={drawn.draw || []} aspect={aspect} editable={editable && !clipPicked}
                        onChange={(d) => setDraw('clip', drawn.frame, d)} />
                    </div>
                  ) : undefined} />
                {editable && shot.clip && !clipPicked && (drawn ? (
                  <p className="text-[12px] text-ink-muted">
                    <Flag size={12} className="mr-1 inline text-cinnabar" />Frame {c.frame} is marked: draw on the picture to show what to fix.
                  </p>
                ) : (
                  <button type="button" onClick={mark}
                    title="Mark the frame on screen (M), then draw on it"
                    className="inline-flex items-center gap-1.5 rounded-md border border-hairline px-3 py-1.5 text-[12px] font-semibold hover:bg-muted">
                    <Flag size={13} className="text-cinnabar" /> Mark frame {c.frame}
                  </button>
                ))}
              </div>
            ) : <p className="text-[13px] text-ink-faint">No clip yet.</p>}
            take={clipPicked ? <span className="font-mono">{clipPicked.take || baseName(clipPicked.key)}</span> : null}
            changed={!!se.clip_pick}
            status={statusOf(view, edits, ['video'], [shot.id], se.verdict)}
            retake={{ kind: 'video', target: shot.id, prompt: se.video_prompt || shot.clip?.written || shot.clip?.prompt, route: shot.clip?.route }}
            others={() => (
              <TakeRefs view={view} takes={takes} slots={[`video:${shot.id}`]} as="video" skip={new Set(shot.clip ? [shot.clip.key, shot.clip.url] : [])}
                inUse={(k) => !se.clip_pick && k === shot.clip?.key} picked={se.clip_pick} editable={editable} onPick={pickClip} limit={8} />
            )}
            details={() => shot.clip ? (
              <>
                <Facts rows={[
                  ['Model', shot.clip.route],
                  ['Cost', shot.clip.cost != null ? usd(shot.clip.cost) : null],
                  ['Asked for', shot.clip.seconds != null ? `${shot.clip.seconds} s` : null],
                  ['Starts on', shot.clip.startFrame],
                  ['Made', shot.clip.asked ? when(shot.clip.asked) : null],
                  ['Settings', shot.clip.settings && Object.keys(shot.clip.settings).length
                    ? <span className="font-mono text-[11px]">{JSON.stringify(shot.clip.settings)}</span> : null],
                ]} />
                <Prompt label="Prompt as sent" text={shot.clip.prompt} />
                {shot.clip.written && shot.clip.written !== shot.clip.prompt && <Prompt label="As written in the shot list" text={shot.clip.written} />}
              </>
            ) : <p className="text-ink-faint">No clip in this version.</p>}
          />

          <Grade view={view} shot={shot} edits={edits} editable={editable} update={update} />

          {shot.voice.length > 0 && (
            <section>
              <h3 className="mb-2 text-[12px] font-semibold text-ink-muted">Voice heard in this shot</h3>
              <div className="grid gap-2 sm:grid-cols-2">
                {shot.voice.map((v) => (
                  <div key={v.key} className="rounded-lg border border-hairline bg-surface p-2">
                    <div className="mb-1 flex items-center gap-1.5 font-mono text-[11px] text-ink-muted">
                      <Mic size={12} /> {v.id} · at {clock(v.t)}
                    </div>
                    <audio controls preload="none" src={media(v.url)} className="w-full" aria-label={`Play ${v.id}`} />
                  </div>
                ))}
              </div>
            </section>
          )}

          {(shot.camera || shot.atmosphere.length > 0 || shot.ambience.length > 0 || shot.effects.length > 0 || shot.spoken || shot.line.at != null) && (
            <details className="rounded-lg border border-hairline bg-surface p-3 text-[12px]">
              <summary className="cursor-pointer text-ink-muted">The shot on paper</summary>
              <div className="mt-2">
                <Facts rows={[
                  ['Camera', shot.camera],
                  ['Line at', shot.line.at != null ? `${shot.line.at} s into the shot` : null],
                  ['Spoken on camera', shot.spoken ? String(shot.spoken) : null],
                  ['Atmosphere', shot.atmosphere.join(', ')],
                  ['Ambience', shot.ambience.join(', ')],
                  ['Effects', [...new Set(shot.effects.map((e) => (Array.isArray(e) ? String(e[0]) : String(e))))].join(', ')],
                ]} />
              </div>
            </details>
          )}
        </div>
      </div>

      {zoom && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/85 p-6" onClick={() => setZoom(null)}>
          <button type="button" className="absolute right-4 top-4 rounded-full bg-white/10 p-2 text-white hover:bg-white/20" aria-label="Close">
            <X size={18} />
          </button>
          <img src={zoom} alt="" className="max-h-full max-w-full object-contain" />
        </div>
      )}
    </div>
  );
}

/** A key frame on the item card. The shot's one other take (still_pick) shows on the key frame whose slot it fills. */
function FrameCard({ s, shot, p, onZoom }: {
  s: Still; shot: Shot; p: { view: FilmView; edits: Edits; editable: boolean; update: (fn: (e: Edits) => Edits) => void; takes: Takes };
  onZoom: (url: string) => void;
}) {
  const { view, edits, editable, update, takes } = p;
  const se = edits.shots[shot.id] || {};
  const slot = `image:${s.id}`;
  const refs = takes.of(slot);
  const aside = shot.takes.filter((t) => shot.stills.length === 1 || !t.frame || t.frame === s.id);
  const picked: TakeRef | (typeof aside)[number] | undefined = se.still_pick
    ? refs.find((r) => r.key === se.still_pick) || aside.find((t) => t.key === se.still_pick)
    : undefined;
  const shown = picked || s;
  const pick = (key: string | undefined) => update((e) => setShot(e, shot.id, { still_pick: key && key !== s.key ? key : undefined }));
  const isUsed = (key: string) => !se.still_pick && key === s.key;
  return (
    <ItemCard edits={edits} layout="side" view={view} editable={editable} update={update}
      title={<>
        <span className="text-[13px] font-semibold">Key frame</span>
        <span className="font-mono text-[12px] text-ink-muted">{s.id}</span>
      </>}
      media={(
        <button type="button" className="group relative block w-full bg-black" onClick={() => onZoom(media(shown.url))} aria-label={`Look at ${s.id}`}>
          <img src={media(shown.url)} alt={s.id} loading="lazy" className="aspect-video w-full object-contain" />
          <span className="absolute right-2 top-2 rounded bg-black/50 p-1 text-white opacity-0 group-hover:opacity-100"><Maximize2 size={14} /></span>
        </button>
      )}
      take={picked ? <span className="font-mono">{baseName(picked.key)}</span> : s.reused ? <span>reuses {s.reused}</span> : null}
      changed={!!picked}
      status={statusOf(view, edits, ['image'], [s.id, shot.id], se.verdict)}
      retake={{ kind: 'image', target: s.id, prompt: se.still_prompt || s.written || s.prompt, route: s.route }}
      others={() => (
        <div className="space-y-3">
          {aside.length > 0 && (
            <div>
              <div className="mb-1 text-[11px] text-ink-faint">Set aside in this version</div>
              <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fill, minmax(180px, 1fr))' }}>
                {aside.map((t) => (
                  <div key={t.key} className={cx('overflow-hidden rounded-md border bg-surface', se.still_pick === t.key ? 'border-leaf' : 'border-hairline')}>
                    <button type="button" onClick={() => onZoom(media(t.url))} className="block w-full bg-black" aria-label={`Look at ${t.frame || t.key}`}>
                      <img src={media(t.url)} alt="" loading="lazy" className="aspect-video w-full object-contain" />
                    </button>
                    <div className="space-y-1 p-1.5 text-[11px] text-ink-muted">
                      <div className="truncate font-mono" title={t.prompt}>{baseName(t.key)}{t.version != null ? ` · v${t.version}` : ''}</div>
                      <UseTake inUse={false} picked={se.still_pick === t.key} editable={editable} onUse={() => pick(t.key)} onUndo={() => pick(undefined)} />
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
          <div>
            <div className="mb-1 text-[11px] text-ink-faint">From other versions</div>
            <TakeRefs view={view} takes={takes} slots={[slot]} as="image" skip={new Set([s.key, s.url, ...aside.flatMap((t) => [t.key, t.url])])}
              inUse={isUsed} picked={se.still_pick} editable={editable} onPick={pick} onZoom={onZoom} />
          </div>
        </div>
      )}
      details={() => (
        <>
          <Facts rows={[
            ['Model', s.route],
            ['Cost', s.cost != null ? usd(s.cost) : null],
            ['References', s.references?.length ? <span className="font-mono">{s.references.join(', ')}</span> : null],
            ['Unchanged since', s.since != null ? `version ${s.since}` : null],
            ['Made', s.asked ? when(s.asked) : s.made],
          ]} />
          <Prompt label="Prompt as sent" text={s.prompt} />
          {s.written && s.written !== s.prompt && <Prompt label="As written in the shot list" text={s.written} />}
        </>
      )}
    />
  );
}
