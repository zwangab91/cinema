// Watch › Animatic: each shot's key frame held for the shot's length with a slow push-in, the titles, the dialogue parts
// and the score's cues at their fades and levels, all on one transport (transport.ts), so a cut can be judged before
// its clips exist.
import { useEffect, useMemo, useRef, useState } from 'react';
import { media } from '../api';
import type { Edits, FilmView, Media } from '../types';
import { baseName, shotAt } from '../util';
import { level, voiceParts } from './cut';
import type { Clock } from './player';
import { TransportBar } from './player';
import type { Takes } from './takes';
import { reusedTake } from './takes';
import type { Follower, Playhead } from './transport';
import { useFollow } from './transport';

export interface Heard { url: string; name: string }

/** The take each cue plays, as its card in Sound shows it: the take to use, else the version's chosen one, else the one
 *  chosen where the score was made, else the newest. */
export function cueTakes(view: FilmView, edits: Edits, of: Takes['of']): Record<string, Heard> {
  const out: Record<string, Heard> = {};
  for (const c of view.cues) {
    const pick = edits.cues[c.id]?.pick;
    const refs = of(`music:${c.id}`);
    const chosen = c.takes.find((t) => t.chosen) || c.takes[0];
    const inherited = c.takes.length ? undefined : reusedTake(refs);
    const newest = c.takes.length || inherited ? undefined : refs[0];
    const picked = pick ? c.takes.find((t) => t.key === pick) || refs.find((r) => r.key === pick) : undefined;
    const t: (Media & { take?: string }) | undefined = picked || chosen || inherited || newest;
    if (t) out[c.id] = { url: t.url, name: t.take || baseName(t.key) };
  }
  return out;
}

/** The takes index, asked for when a cue's take may be in it (a score reused from another version, or another take
 *  to use). */
export function useCueIndex(view: FilmView, edits: Edits, takes: Takes | undefined, active = true) {
  const need = active && !!takes && view.cues.some((c) => !c.takes.length || edits.cues[c.id]?.pick);
  const load = takes?.load;
  const state = takes?.state;
  useEffect(() => {
    if (need && state === 'idle') load?.();
  }, [need, state, load]);
}

const AHEAD = 20; // seconds of sound loaded ahead of the playhead
const PUSH = 0.06; // a shot's key frame is this much closer at its end

export function AnimaticStage({ view, edits, takes, head, clock, onStep, label }: {
  view: FilmView; edits: Edits; takes: Takes; head: Playhead; clock: Clock; onStep: (frames: number) => void; label?: string;
}) {
  useCueIndex(view, edits, takes);
  const [rate, setRate] = useState(1);
  const [muted, setMuted] = useState(false);
  const master = useMemo(() => ({ current: head }), [head]);
  const parts = useMemo(() => voiceParts(view), [view]);
  const heard = useMemo(() => cueTakes(view, edits, takes.of), [view, edits, takes.of]);
  const cues = view.cues.filter((c) => heard[c.id]);
  const els = useRef<Record<string, HTMLAudioElement | null>>({});
  const quiet = useRef(muted);
  quiet.current = muted;
  useFollow(master, () => [
    ...parts.map((p): Follower => ({ el: els.current[p.key], at: p.t, from: p.t, to: p.t + p.dur, vol: quiet.current ? 0 : 1 })),
    ...cues.map((c): Follower => {
      const g = edits.cues[c.id]?.gain ?? c.gain;
      return { el: els.current[`cue:${c.id}`], at: c.t0, from: c.t0, to: c.t1, vol: quiet.current ? 0 : (x) => level(x, c, g) };
    }),
  ], head);
  useEffect(() => {
    head.playbackRate = rate;
  }, [head, rate]);

  const t = clock.t;
  const near = (from: number, to: number) => to > t - 1 && from < t + AHEAD; // only the sound about to be heard is loaded
  const at = shotAt(view.shots, t);
  const shot = at && t < at.start + at.dur ? at : null; // after the last shot: the end titles, on black
  const next = view.shots.find((s) => s.start > t); // its key frame loaded ahead
  const still = shot?.stills[0];
  const into = shot ? Math.min(1, Math.max(0, (t - shot.start) / Math.max(shot.dur, 0.001))) : 0;
  const words = view.titles.filter((x) => x.t0 <= t && t < x.t1 && x.text.some(Boolean));
  const [w, h] = view.size?.[0] && view.size?.[1] ? view.size : [16, 9];
  const toggle = () => (head.paused ? head.play() : head.pause());
  return (
    <div className="overflow-hidden rounded-lg border border-hairline bg-black">
      <div className="relative mx-auto w-full cursor-pointer overflow-hidden bg-black" style={{ aspectRatio: `${w} / ${h}`, maxWidth: `calc(62vh * ${w / h})` }}
        onClick={toggle}>
        {still && (
          <img key={still.key} src={media(still.url)} alt={`${shot!.id} key frame`} draggable={false}
            className="absolute inset-0 h-full w-full object-cover" style={{ transform: `scale(${1 + PUSH * into})` }} />
        )}
        {shot && !still && (
          <div className="absolute inset-0 flex items-center justify-center font-mono text-[12px] text-white/60">{shot.id}: no key frame</div>
        )}
        {next?.stills[0] && <img src={media(next.stills[0].url)} alt="" className="hidden" />}
        {words.map((x, i) => {
          const low = x.kind === 'sub' || x.kind === 'gloss';
          return (
            <div key={`${x.kind}-${x.t0}-${i}`}
              className={low ? 'pointer-events-none absolute inset-x-[8%] bottom-[6%] text-center text-[13px] leading-snug text-white'
                : 'pointer-events-none absolute inset-x-[10%] top-1/2 -translate-y-1/2 text-center font-display text-[17px] leading-snug text-white'}
              style={{ textShadow: '0 1px 3px rgba(0,0,0,.9)' }}>
              {x.text.filter(Boolean).map((line, j) => <div key={j} className={j ? 'text-[0.85em] text-white/85' : ''}>{line}</div>)}
            </div>
          );
        })}
        {label && (
          <div className="pointer-events-none absolute left-2 top-2 rounded bg-black/55 px-2 py-0.5 font-mono text-[11px] text-white/90">
            {label}
          </div>
        )}
      </div>
      <TransportBar fps={view.fps} clock={clock} onStep={onStep} onToggle={toggle} rate={rate} onRate={setRate} muted={muted} onMuted={setMuted} />
      {parts.filter((p) => near(p.t, p.t + p.dur)).map((p) => (
        <audio key={p.key} ref={(el) => { els.current[p.key] = el; }} src={media(p.url)} preload="auto" className="hidden" />
      ))}
      {cues.filter((c) => near(c.t0, c.t1)).map((c) => (
        <audio key={`cue:${c.id}:${heard[c.id].url}`} ref={(el) => { els.current[`cue:${c.id}`] = el; }} src={media(heard[c.id].url)} preload="auto"
          className="hidden" />
      ))}
    </div>
  );
}
