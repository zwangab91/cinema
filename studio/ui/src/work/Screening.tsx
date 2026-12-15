// The Screening Room: a render of the film, stepped frame by frame, with the shot on screen, its notes, and marks on
// single frames of the film. The picture is the render or, where there is none yet or when asked, the animatic (the
// key frames held, with the dialogue and the music: Animatic.tsx); Compare puts another render with it (Compare.tsx).
import { Flag, ImageOff } from 'lucide-react';
import { useEffect, useMemo, useRef, useState } from 'react';
import type { ReactNode, RefObject } from 'react';
import { media } from '../api';
import type { Edits, FilmView, Mark, Shot } from '../types';
import type { Stage } from '../util';
import { bytes, clock, cx, setShot, shotAt, timecode } from '../util';
import { AnimaticStage } from './Animatic';
import { DrawOver } from './DrawOver';
import { ReviewBar } from './Review';
import { useCompare } from './Compare';
import { Tabs } from './kit';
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

const PICTURES = [
  { id: 'render', label: 'Render' },
  { id: 'animatic', label: 'Animatic' },
] as const;
type Picture = (typeof PICTURES)[number]['id'];

export function Screening({ view, edits, editable, update, startAt, onOpenShot, onTime, takes, onOpenItem }: Props) {
  const videos = view.renders.filter((r) => r.kind === 'video');
  const audios = view.renders.filter((r) => r.kind === 'audio');
  const [pick, setPick] = useState(() => videos[0]?.key || '');
  const render = videos.find((r) => r.key === pick) || videos[0];
  const boards = view.shots.some((s) => s.stills.length > 0);
  const [want, setWant] = useState<Picture>('render');
  const animatic = boards && (!render || want === 'animatic');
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

  // the render and the animatic open on the same frame when switched
  const carry = useRef<number | null>(null);
  const choose = (p: Picture) => {
    if ((p === 'animatic') === animatic) return;
    carry.current = c.t;
    master.current?.pause();
    setWant(p);
  };
  useEffect(() => {
    const v = master.current;
    const t = carry.current;
    if (!v || t == null) return;
    carry.current = null;
    const go = () => seekFrame(v, frameOf(t, view.fps), view.fps);
    if (v.readyState >= 1) go();
    else v.addEventListener('loadedmetadata', go, { once: true });
  }, [master, view.fps]);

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
    <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_360px]">
      <div className="min-w-0 space-y-3">
        <div className="flex flex-wrap items-center gap-2 text-[12px]">
          {render && boards && <Tabs label="Picture" items={PICTURES} on={animatic ? 'animatic' : 'render'} onPick={choose} />}
          {render && !animatic && (
            <>
              {!boards && <span className="text-ink-faint">Render</span>}
              {videos.map((r) => (
                <button key={r.key} type="button" onClick={() => setPick(r.key)} title={`${r.key} · ${bytes(r.bytes)}`}
                  className={cx('rounded-full border px-2.5 py-1 font-mono text-[11px]',
                    r.key === render.key ? 'border-ink bg-ink text-white' : 'border-hairline bg-surface text-ink-muted hover:bg-muted')}>
                  {r.name}
                </button>
              ))}
              <span className="ml-auto">{compare.toggle}</span>
            </>
          )}
          {animatic && (
            <span className="text-ink-muted">
              {render ? 'The key frames held for each shot, with the dialogue and the music: the cut before its clips.'
                : 'No render of this version yet: its key frames, held for each shot, with the dialogue and the music.'}
            </span>
          )}
        </div>
        {!animatic && compare.bar}
        <ReviewBar view={view} edits={edits} takes={takes} current={shot}
          onGo={(t) => { master.current?.pause(); seek(t); }} />
        {animatic ? (
          <AnimaticStage view={view} edits={edits} takes={takes} head={head} clock={c} onStep={step} label={label} />
        ) : (
          <VideoStage src={src} fps={view.fps} videoRef={ref} clock={c} onStep={step} label={label} picture={picture} />
        )}
        <Timeline view={view} edits={edits} t={c.t} current={shot?.id || null} onSeek={seek} takes={takes}
          onOpenShot={onOpenShot} onOpenItem={onOpenItem} />
        {audios.length > 0 && (
          <div className="rounded-lg border border-hairline bg-surface p-3">
            <div className="mb-2 text-[11px] font-semibold uppercase tracking-wide text-ink-faint">Sound renders</div>
            <div className="grid gap-2 sm:grid-cols-2">
              {audios.map((a) => (
                <div key={a.key}>
                  <div className="mb-1 font-mono text-[11px] text-ink-muted">{a.name} · {bytes(a.bytes)}</div>
                  <audio controls preload="none" src={media(a.url)} className="w-full" />
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
      {shot && (
        <aside className="space-y-4">
          <div className="rounded-lg border border-hairline bg-surface p-3">
            <div className="mb-2 flex items-baseline justify-between">
              <button type="button" className="font-display text-lg font-semibold hover:text-cinnabar" onClick={() => onOpenShot(shot.id)}>
                {shot.id}
              </button>
              <span className="font-mono text-[11px] text-ink-muted">
                {clock(shot.start)}–{clock(shot.start + shot.dur)} · {shot.dur.toFixed(2)} s
              </span>
            </div>
            {shot.stills[0] && (
              <button type="button" onClick={() => onOpenShot(shot.id)} className="block w-full">
                <img src={media(shot.stills[0].url)} alt={`${shot.id} key frame`} loading="lazy"
                  className="aspect-video w-full rounded border border-hairline object-cover" />
              </button>
            )}
            {(shot.line.zh || shot.line.en) && (
              <p className="mt-2 text-[13px] leading-snug">
                <span className="font-display">{shot.line.zh}</span>
                {shot.line.en && <span className="block text-ink-muted">{shot.line.en}</span>}
              </p>
            )}
            {shot.caption && <p className="mt-1 text-[12px] text-ink-faint">{shot.caption}</p>}
            <div className="mt-3 flex gap-2">
              <button type="button" disabled={!editable} onClick={() => addMark()}
                className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-md bg-ink px-3 py-1.5 text-[12px] font-semibold text-white hover:bg-black disabled:opacity-40">
                <Flag size={13} /> Mark frame {c.frame}
              </button>
              <button type="button" onClick={() => onOpenShot(shot.id)}
                className="rounded-md border border-hairline px-3 py-1.5 text-[12px] font-semibold hover:bg-muted">
                Open shot
              </button>
            </div>
            {filmMarks.length > 0 && (
              <p className="mt-2 text-[11px] text-ink-faint">
                {filmMarks.length} mark{filmMarks.length > 1 ? 's' : ''} in this shot: {filmMarks.map((m) => timecode(m.frame / view.fps, view.fps)).join(', ')}
              </p>
            )}
          </div>
          <div className="rounded-lg border border-hairline bg-surface p-3">
            <ShotNotes shot={shot} edits={edits} fps={view.fps} editable={editable} update={update} compact
              onJump={(m) => (m.where === 'film' ? seek((m.frame + 0.25) / view.fps) : onOpenShot(shot.id))} />
          </div>
        </aside>
      )}
    </div>
  );
}
