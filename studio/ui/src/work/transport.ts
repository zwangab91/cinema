// One transport for several things at once: a clock with a video's controls for a picture that is no single video (the
// animatic), and media that follow whatever plays (the other picture in Compare, the dialogue and music under the
// animatic), the way the Music audition keeps a cue under the picture.
import { useEffect, useRef } from 'react';
import type { RefObject } from 'react';

/** What the player reads and drives: a <video>, or a Playhead. */
export interface Playable {
  currentTime: number;
  readonly duration: number;
  readonly paused: boolean;
  readonly ended: boolean;
  playbackRate: number;
  readonly readyState: number;
  play(): Promise<void>;
  pause(): void;
  addEventListener(type: string, fn: () => void, opts?: { once?: boolean }): void;
  removeEventListener(type: string, fn: () => void): void;
}

/** A clock that plays like a video: play, pause, seek, speed, and the same events, one 'timeupdate' a frame. */
export class Playhead extends EventTarget implements Playable {
  readonly readyState = 4;
  readonly duration: number;
  paused = true;
  ended = false;
  private fps: number;
  private at = 0; // the time when paused, or when it last started or was moved while playing
  private since = 0; // performance.now() then
  private rate = 1;
  private raf = 0;
  private shown = -1; // the frame last announced

  constructor(duration: number, fps: number) {
    super();
    this.duration = Math.max(0, duration);
    this.fps = fps;
  }

  get currentTime(): number {
    if (this.paused) return this.at;
    return Math.min(this.duration, this.at + ((performance.now() - this.since) / 1000) * this.rate);
  }

  set currentTime(x: number) {
    this.at = Math.max(0, Math.min(this.duration, x));
    this.since = performance.now();
    this.ended = false;
    this.emit('seeked');
    this.emit('timeupdate');
  }

  get playbackRate(): number {
    return this.rate;
  }

  set playbackRate(r: number) {
    this.at = this.currentTime;
    this.since = performance.now();
    this.rate = r;
    this.emit('ratechange');
  }

  play(): Promise<void> {
    if (this.paused) {
      if (this.at >= this.duration - 1e-3) this.at = 0;
      this.since = performance.now();
      this.paused = false;
      this.ended = false;
      this.emit('play');
      this.raf = requestAnimationFrame(this.tick);
    }
    return Promise.resolve();
  }

  pause() {
    if (this.paused) return;
    this.at = this.currentTime;
    this.paused = true;
    cancelAnimationFrame(this.raf);
    this.emit('pause');
    this.emit('timeupdate');
  }

  private tick = () => {
    if (this.paused) return;
    const t = this.currentTime;
    if (t >= this.duration) {
      this.at = this.duration;
      this.paused = true;
      this.ended = true;
      this.emit('timeupdate');
      this.emit('pause');
      this.emit('ended');
      return;
    }
    const f = Math.floor(t * this.fps);
    if (f !== this.shown) {
      this.shown = f;
      this.emit('timeupdate');
    }
    this.raf = requestAnimationFrame(this.tick);
  };

  private emit(type: string) {
    this.dispatchEvent(new Event(type));
  }
}

/** A medium that follows the clock: heard (or seen) from film time `from` to `to`, its own time being the film's less
 *  `at`, at a volume (a number, or one for the film time). */
export interface Follower {
  el: HTMLMediaElement | null;
  at: number;
  from: number;
  to: number;
  vol: number | ((x: number) => number);
}

/** Put one follower where the clock is: playing inside its span while the clock plays, else paused on the same time. */
export function place(m: Playable, f: Follower) {
  const el = f.el;
  if (!el) return;
  const x = m.currentTime;
  const want = x - f.at;
  const inside = x >= f.from && x < f.to && want >= 0 && (!Number.isFinite(el.duration) || want < el.duration);
  el.volume = Math.max(0, Math.min(1, typeof f.vol === 'function' ? f.vol(x) : f.vol));
  if (el.playbackRate !== m.playbackRate) el.playbackRate = m.playbackRate;
  if (inside && !m.paused) {
    if (Math.abs(el.currentTime - want) > 0.15) el.currentTime = want;
    if (el.paused) el.play().catch(() => undefined);
  } else {
    if (!el.paused) el.pause();
    if (inside && Math.abs(el.currentTime - want) > 0.01) el.currentTime = want;
  }
}

/** Keep the followers (read afresh on every frame) with the clock in `master`; `key` restarts the watch (a new set). */
export function useFollow(master: RefObject<Playable | null>, list: () => Follower[], key: unknown) {
  const get = useRef(list);
  get.current = list;
  useEffect(() => {
    const m = master.current;
    if (!m) return;
    let raf = 0;
    const sync = () => get.current().forEach((f) => place(m, f));
    const loop = () => {
      sync();
      if (!m.paused) raf = requestAnimationFrame(loop);
    };
    const go = () => {
      cancelAnimationFrame(raf);
      raf = requestAnimationFrame(loop);
    };
    const stop = () => {
      cancelAnimationFrame(raf);
      sync();
    };
    const still = ['pause', 'seeked', 'ratechange', 'ended', 'loadedmetadata'];
    m.addEventListener('play', go);
    still.forEach((e) => m.addEventListener(e, stop));
    if (m.paused) sync();
    else go();
    return () => {
      cancelAnimationFrame(raf);
      m.removeEventListener('play', go);
      still.forEach((e) => m.removeEventListener(e, stop));
      get.current().forEach((f) => f.el?.pause());
    };
  }, [master, key]);
}
