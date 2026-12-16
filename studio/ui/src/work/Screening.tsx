// The Screening Room: a render of the film, stepped frame by frame, with the shot on screen, its notes, and marks on
// single frames of the film. The picture is the render, or, while the version has none (its clips not all made or not yet
// cut together), the animatic: the key frames held, with the dialogue and the music (Animatic.tsx). Compare puts another
// render with it (Compare.tsx).
import { ArrowUpRight, ImageOff } from 'lucide-react';
import { useEffect, useMemo, useRef, useState } from 'react';
import type { ReactNode, RefObject } from 'react';
import { media } from '../api';
import type { Edits, FilmView, Mark, Shot } from '../types';
import type { Stage } from '../util';
import { bytes, clock, cx, setShot, shotAt } from '../util';
import { AnimaticStage } from './Animatic';
import { DrawOver } from './DrawOver';
import { ReviewStep } from './Review';
import { useCompare } from './Compare';
import { frameOf, seekFrame, useFrameClock, useStepKeys, VideoStage } from './player';
import { ShotNotes } from './ShotNotes';
import type { Takes } from './takes';
import { Timeline } from './Timeline';
import type { Playable } from './transport';
import { Playhead } from './transport';

interface Props {
  view: FilmView;
  edits: Edits;
  editable: boolean;
  update: (fn: (e: Edits) => Edits) => void;
  startAt: number | null;
  onOpenShot: (id: string) => void;
  onTime?: (t: number) => void;
  takes: Takes;
  onOpenItem?: (stage: Stage, id: string) => void; // a line or a cue, in Sound
}


export function Screening({ view, edits, editable, update, startAt, onOpenShot, onTime, takes, onOpenItem }: Props) {
  const videos = view.renders.filter((r) => r.kind === 'video');
  const [pick, setPick] = useState(() => videos[0]?.key || '');
  const render = videos.find((r) => r.key === pick) || videos[0];
  const boards = view.shots.some((s) => s.stills.length > 0);
  const animatic = boards && !render; // the render once there is one; until then, the animatic
  const ref = useRef<HTMLVideoElement>(null);
  const head = useMemo(() => new Playhead(view.duration, view.fps), [view.duration, view.fps]);
  useEffect(() => () => head.pause(), [head]);
  const headRef = useMemo(() => ({ current: head }), [head]);
  const master: RefObject<Playable | null> = animatic ? headRef : ref;
  const src = render ? media(render.url) : '';
  const c = useFrameClock(master, view.fps, animatic ? 'animatic' : src);
  const shot = shotAt(view.shots, c.t) || view.shots[0];
  const idx = shot ? view.shots.indexOf(shot) : -1;
  const compare = useCompare(view, render, ref);

  // the time asked for in the address, once the picture can seek
  const started = useRef(false);
  useEffect(() => {
    const v = master.current;
    if (!v || started.current || startAt == null) return;
    const go = () => {
      if (started.current) return;
      started.current = true;
      seekFrame(v, frameOf(startAt, view.fps), view.fps);
    };
    if (v.readyState >= 1) go();
    else v.addEventListener('loadedmetadata', go, { once: true });
  }, [startAt, src, view.fps, master]);
  useEffect(() => {
    if (!c.playing) onTime?.(c.t);
  }, [c.t, c.playing, onTime]);

  const seek = (t: number) => master.current && seekFrame(master.current, frameOf(t, view.fps), view.fps);
  const step = (n: number) => {
    const v = master.current;
    if (!v) return;
    v.pause();
    seekFrame(v, frameOf(v.currentTime, view.fps) + n, view.fps);
  };
  const addMark = (s: Shot | undefined = shot) => {
    if (!s || !editable) return;
    const m: Mark = { frame: c.frame, where: 'film', note: '', render: animatic ? undefined : render?.key };
    update((e) => {
      const cur = e.shots[s.id]?.marks || [];
      if (cur.some((x) => x.where === 'film' && x.frame === m.frame)) return e;
      return setShot(e, s.id, { marks: [...cur, m].sort((a, b) => a.frame - b.frame) });
    });
  };
  useStepKeys(
    {
      step,
      toggle: () => {
        const v = master.current;
        if (v) v.paused ? v.play().catch(() => undefined) : v.pause();
      },
      prevShot: () => {
        const s = view.shots[Math.max(0, (c.t - (shot?.start ?? 0) > 0.5 ? idx : idx - 1))];
        if (s) seek(s.start);
      },
      nextShot: () => {
        const s = view.shots[Math.min(view.shots.length - 1, idx + 1)];
        if (s) seek(s.start);
      },
      mark: () => addMark(),
    },
    view.fps,
  );

  const inShot = shot ? c.t - shot.start : 0;
  const filmMarks = useMemo(() => (shot ? (edits.shots[shot.id]?.marks || []).filter((m) => m.where === 'film') : []),
    [edits, shot]);

  // The film mark on the frame on screen (paused on it): its drawn note shows over the picture (A, when comparing).
  const drawn = !animatic && !c.playing && shot ? filmMarks.find((m) => m.frame === c.frame) : undefined;
  const aspect = view.size?.[0] && view.size?.[1] ? view.size[0] / view.size[1] : undefined;
  const setDraw = (frame: number, draw: Mark['draw']) => shot && update((e) => {
    const cur = e.shots[shot.id]?.marks || [];
    return setShot(e, shot.id, {
      marks: cur.map((m) => (m.where === 'film' && m.frame === frame ? { ...m, draw: draw?.length ? draw : undefined } : m)),
    });
  });
  const picture = drawn
    ? (v: ReactNode) => {
      const a = (
        <div className="relative">
          {v}
          <DrawOver strokes={drawn.draw || []} aspect={aspect} editable={editable} onChange={(d) => setDraw(drawn.frame, d)} />
        </div>
      );
      return compare.picture ? compare.picture(a) : a;
    }
    : compare.picture;

  if (!render && !boards)
    return (
      <div className="rounded-lg border border-dashed border-hairline bg-surface p-10 text-center text-ink-muted">
        <ImageOff className="mx-auto mb-2" />
        This version has no render of the film to watch, and no key frames for an animatic; open Shots to see its shots.
      </div>
    );
  const label = shot ? `${shot.id} · +${inShot.toFixed(2)} s · shot frame ${frameOf(inShot, view.fps)}` : undefined;

  return (
    // wide: the picture with the strip of the cut right under it on the left, the shot on screen and its notes beside
    // them; narrower: the shot and its notes come under the strip
    <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_340px] xl:items-start">
      <div className="min-w-0 space-y-2 xl:col-start-1 xl:row-start-1">
        <div className="flex flex-wrap items-center gap-2 text-[12px]">
          {render && (
            <>
              <span className="text-ink-faint">Render</span>
              {videos.length > 1 ? videos.map((r) => (
                <button key={r.key} type="button" onClick={() => setPick(r.key)} title={`${r.key} · ${bytes(r.bytes)}`}
                  className={cx('max-w-[260px] truncate rounded-full border px-2.5 py-1 font-code text-[11px]',
                    r.key === render.key ? 'border-ink-muted bg-muted text-ink' : 'border-hairline bg-surface text-ink-muted hover:bg-muted')}>
                  {r.name}
                </button>
              )) : <span className="max-w-[360px] truncate font-code text-[11px] text-ink-faint" title={`${render.key} · ${bytes(render.bytes)}`}>{render.name}</span>}
              <span className="ml-auto">{compare.toggle}</span>
            </>
          )}
          {animatic && (
            <span className="text-ink-muted">
              No render of this version yet, so this is its animatic: each shot&rsquo;s key frame held for its length, with the
              dialogue and the music. The render plays here once the clips are made and cut together.
            </span>
          )}
        </div>
        {!animatic && compare.bar}
        {animatic ? (
          <AnimaticStage view={view} edits={edits} takes={takes} head={head} clock={c} onStep={step} label={label} />
        ) : (
          <VideoStage src={src} fps={view.fps} videoRef={ref} clock={c} onStep={step} label={label} picture={picture} />
        )}
        <Timeline view={view} edits={edits} t={c.t} current={shot?.id || null} onSeek={seek} takes={takes}
          onOpenShot={onOpenShot} onOpenItem={onOpenItem}
          lead={<ReviewStep view={view} edits={edits} takes={takes} current={shot} onGo={(t) => { master.current?.pause(); seek(t); }} />} />
      </div>
      {shot && (
        <aside className="space-y-3 rounded-lg border border-hairline bg-surface p-3 xl:sticky xl:top-[60px] xl:col-start-2 xl:row-start-1">
          <div className="flex items-baseline justify-between gap-2">
            <button type="button" onClick={() => onOpenShot(shot.id)} title={`Open ${shot.id}: its key frames, clip, voice and takes`}
              className="group inline-flex items-center gap-1 font-display text-lg font-semibold hover:text-cinnabar">
              {shot.id} <ArrowUpRight size={15} className="text-ink-faint group-hover:text-cinnabar" />
            </button>
            <span className="font-mono text-[11px] text-ink-muted">
              {clock(shot.start)}–{clock(shot.start + shot.dur)} · {shot.dur.toFixed(2)} s
            </span>
          </div>
          {(shot.line.zh || shot.line.en) && (
            <p className="text-[13px] leading-snug">
              <span className="font-display">{shot.line.zh}</span>
              {shot.line.en && <span className="block text-ink-muted">{shot.line.en}</span>}
            </p>
          )}
          {shot.caption && <p className="text-[12px] text-ink-faint">{shot.caption}</p>}
          <div className="border-t border-hairline pt-3">
            <ShotNotes shot={shot} edits={edits} fps={view.fps} editable={editable} update={update} compact
              mark={{ frame: c.frame, done: filmMarks.some((m) => m.frame === c.frame), add: () => addMark() }}
              onJump={(m) => (m.where === 'film' ? seek((m.frame + 0.25) / view.fps) : onOpenShot(shot.id))} />
          </div>
        </aside>
      )}
    </div>
  );
}
