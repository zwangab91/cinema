// A video that steps frame by frame: the frame on screen (requestVideoFrameCallback where the browser has it), seeks
// that land inside a frame, and the keys the Screening Room and the shot page share. The clock and the transport bar
// also drive a picture that is no single video (the animatic: transport.ts).
import { ChevronLeft, ChevronRight, ChevronsLeft, ChevronsRight, Pause, Play, Volume2, VolumeX } from 'lucide-react';
import { useCallback, useEffect, useRef, useState } from 'react';
import type { ReactNode, RefObject } from 'react';
import { cx, timecode } from '../util';
import type { Playable } from './transport';

type RVFC = (cb: (now: number, meta: { mediaTime: number }) => void) => number;

export interface Clock {
  t: number;
  frame: number;
  playing: boolean;
  duration: number;
}

export function frameOf(t: number, fps: number): number {
  return Math.max(0, Math.floor(t * fps + 1e-4));
}

/** Seek so that frame n is the one on screen (a quarter of a frame in, away from the boundary). */
export function seekFrame(v: Playable, n: number, fps: number) {
  const max = Number.isFinite(v.duration) ? Math.max(0, Math.floor(v.duration * fps) - 1) : Infinity;
  const f = Math.min(Math.max(0, n), max);
  v.currentTime = (f + 0.25) / fps;
}

export function useFrameClock(ref: RefObject<Playable | null>, fps: number, src: string): Clock {
  const [c, setC] = useState<Clock>({ t: 0, frame: 0, playing: false, duration: 0 });
  useEffect(() => {
    const v = ref.current;
    if (!v) return;
    let alive = true;
    let handle = 0;
    const rvfc = (v as unknown as { requestVideoFrameCallback?: RVFC }).requestVideoFrameCallback?.bind(v);
    const set = (t: number) =>
      alive && setC({ t, frame: frameOf(t, fps), playing: !v.paused && !v.ended, duration: v.duration || 0 });
    const onFrame = (_: number, meta: { mediaTime: number }) => {
      set(meta.mediaTime);
      if (alive && rvfc) handle = rvfc(onFrame);
    };
    if (rvfc) handle = rvfc(onFrame);
    const plain = () => set(v.currentTime);
    const events = ['timeupdate', 'seeked', 'play', 'pause', 'loadedmetadata', 'ended'];
    events.forEach((e) => v.addEventListener(e, plain));
    plain();
    return () => {
      alive = false;
      const cancel = (v as unknown as { cancelVideoFrameCallback?: (h: number) => void }).cancelVideoFrameCallback;
      if (handle && cancel) cancel.call(v, handle);
      events.forEach((e) => v.removeEventListener(e, plain));
    };
  }, [ref, fps, src]);
  return c;
}

export interface StepKeys {
  step: (frames: number) => void;
  toggle: () => void;
  prevShot?: () => void;
  nextShot?: () => void;
  mark?: () => void;
}

/** ←/→ one frame, Shift ±1 s (fps frames), space play/pause, [ ] the shot before/after, M mark this frame. Keys typed
 *  in a text box, or pressed on a focused audio/video player with its own controls, stay there. (The list is in the
 *  header's "?": KEYS below.) */
export function useStepKeys(keys: StepKeys, fps: number, active = true) {
  const ref = useRef(keys);
  ref.current = keys;
  useEffect(() => {
    if (!active) return;
    const on = (ev: KeyboardEvent) => {
      const el = ev.target as HTMLElement | null;
      if (el && (el.tagName === 'INPUT' || el.tagName === 'TEXTAREA' || el.tagName === 'SELECT' || el.isContentEditable)) return;
      // a focused <audio>/<video> with its own controls keeps its keys (space plays it, arrows seek it)
      if (el && (el.tagName === 'AUDIO' || el.tagName === 'VIDEO') && (el as HTMLMediaElement).controls) return;
      if (el?.closest?.('[role="dialog"]')) return; // a dialog on top keeps its keys
      if (ev.metaKey || ev.ctrlKey || ev.altKey) return;
      const k = ref.current;
      const n = ev.shiftKey ? fps : 1;
      if (ev.key === 'ArrowLeft' || ev.key === ',') k.step(-n);
      else if (ev.key === 'ArrowRight' || ev.key === '.') k.step(n);
      else if (ev.key === ' ' || ev.key === 'k') k.toggle();
      else if (ev.key === '[' && k.prevShot) k.prevShot();
      else if (ev.key === ']' && k.nextShot) k.nextShot();
      else if ((ev.key === 'm' || ev.key === 'M') && k.mark) k.mark();
      else return;
      ev.preventDefault();
    };
    window.addEventListener('keydown', on);
    return () => window.removeEventListener('keydown', on);
  }, [fps, active]);
}

/** The keys, as the header's "?" lists them. */
export const KEYS: [string, string][] = [
  ['← →', 'one frame back / forward'],
  ['Shift + ← →', 'one second back / forward'],
  ['Space or K', 'play / pause'],
  ['[  ]', 'the shot before / after'],
  ['M', 'mark the frame on screen (with a note)'],
  ['Esc', 'close a picture or a dialog'],
];

interface StageProps {
  src: string;
  fps: number;
  videoRef: RefObject<HTMLVideoElement | null>;
  clock: Clock;
  poster?: string;
  label?: string;
  compact?: boolean;
  totalFrames?: number;
  onStep?: (frames: number) => void;
  picture?: (video: ReactNode) => ReactNode; // the picture laid out around the video (Watch's Compare)
}

export function VideoStage({ src, fps, videoRef, clock, poster, label, compact, onStep, picture }: StageProps) {
  const [rate, setRate] = useState(1);
  const [muted, setMuted] = useState(false);
  const step = useCallback(
    (n: number) => {
      const el = videoRef.current;
      if (!el) return;
      el.pause();
      if (onStep) onStep(n);
      else seekFrame(el, frameOf(el.currentTime, fps) + n, fps);
    },
    [videoRef, fps, onStep],
  );
  useEffect(() => {
    if (videoRef.current) videoRef.current.playbackRate = rate;
  }, [rate, videoRef, src]);
  const video = (
    <video
      ref={videoRef}
      src={src}
      poster={poster}
      preload="auto"
      playsInline
      muted={muted}
      className={cx('mx-auto block w-full bg-black object-contain', compact ? 'max-h-[42vh]' : 'max-h-[62vh]')}
      onClick={(e) => {
        const el = e.currentTarget;
        if (el.paused) el.play().catch(() => undefined);
        else el.pause();
      }}
    />
  );
  return (
    <div className="overflow-hidden rounded-lg border border-hairline bg-black">
      <div className="checker relative">
        {picture ? picture(video) : video}
        {label && (
          <div className="pointer-events-none absolute left-2 top-2 rounded bg-black/55 px-2 py-0.5 font-mono text-[11px] text-white/90">
            {label}
          </div>
        )}
      </div>
      <TransportBar fps={fps} clock={clock} onStep={step} rate={rate} onRate={setRate} muted={muted} onMuted={setMuted}
        onToggle={() => {
          const el = videoRef.current;
          if (el) el.paused ? el.play().catch(() => undefined) : el.pause();
        }} />
    </div>
  );
}

/** The bar under a picture: a second and a frame back and forward, play, the timecode and frame, speed, sound. */
export function TransportBar({ fps, clock, onStep, onToggle, rate, onRate, muted, onMuted }: {
  fps: number; clock: Clock; onStep: (frames: number) => void; onToggle: () => void;
  rate: number; onRate: (r: number) => void; muted: boolean; onMuted: (m: boolean) => void;
}) {
  const total = clock.duration ? Math.floor(clock.duration * fps) : 0;
  const btn = 'inline-flex h-8 w-8 items-center justify-center rounded-md text-white/85 hover:bg-white/10 hover:text-white';
  return (
    <div className="flex flex-wrap items-center gap-1 bg-[#141416] px-2 py-1.5 text-white">
      <button type="button" className={btn} title="Back one second (Shift+←)" onClick={() => onStep(-fps)}>
        <ChevronsLeft size={16} />
      </button>
      <button type="button" className={btn} title="Back one frame (←)" onClick={() => onStep(-1)}>
        <ChevronLeft size={16} />
      </button>
      <button type="button" className={cx(btn, 'bg-white/10')} title="Play / pause (space)" onClick={onToggle}>
        {clock.playing ? <Pause size={16} /> : <Play size={16} />}
      </button>
      <button type="button" className={btn} title="Forward one frame (→)" onClick={() => onStep(1)}>
        <ChevronRight size={16} />
      </button>
      <button type="button" className={btn} title="Forward one second (Shift+→)" onClick={() => onStep(fps)}>
        <ChevronsRight size={16} />
      </button>
      <div className="ml-2 font-mono text-[12px] tabular-nums text-white/90">
        {timecode(clock.t, fps)}
        <span className="ml-2 text-white/50">
          frame {clock.frame}
          {total ? ` / ${total - 1}` : ''}
        </span>
      </div>
      <div className="ml-auto flex items-center gap-1">
        <select
          value={rate}
          onChange={(e) => onRate(Number(e.target.value))}
          className="h-7 rounded bg-white/10 px-1 font-mono text-[11px] text-white outline-none"
          title="Speed"
        >
          {[0.1, 0.25, 0.5, 1, 1.5, 2].map((r) => (
            <option key={r} value={r} className="text-black">
              {r}×
            </option>
          ))}
        </select>
        <button type="button" className={btn} title={muted ? 'Sound on' : 'Mute'} onClick={() => onMuted(!muted)}>
          {muted ? <VolumeX size={15} /> : <Volume2 size={15} />}
        </button>
      </div>
    </div>
  );
}
