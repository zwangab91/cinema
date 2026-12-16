// 04 Clips › Grid: every shot's clip in one grid, act by act. The poster is the key frame; the clip plays muted while the
// pointer (or the keyboard focus) is on it, so nothing loads until then. A click opens the shot.
import { Film } from 'lucide-react';
import { useMemo, useState } from 'react';
import { media } from '../api';
import type { Edits, FilmView, Shot } from '../types';
import { cx, VERDICT_STYLE } from '../util';
import { Chip } from './kit';

export function Clips({ view, edits, onOpenShot, only }: {
  view: FilmView; edits: Edits; onOpenShot: (id: string) => void; only?: (s: Shot) => boolean;
}) {
  const [hover, setHover] = useState<string | null>(null);
  const byId = useMemo(() => new Map(view.shots.map((s) => [s.id, s])), [view.shots]);
  const asked = new Set(edits.asks.filter((a) => a.kind === 'video' && !a.done).map((a) => a.target));
  return (
    <div className="space-y-5">
      {view.acts.map((a) => {
        const shots = a.shots.map((id) => byId.get(id)).filter((s): s is Shot => !!s && (!only || only(s)));
        if (!shots.length) return null;
        return (
          <section key={a.id}>
            <div className="mb-1.5 flex items-baseline gap-3">
              <h3 className="font-display text-lg font-semibold">{a.zh || a.en}</h3>
              {a.zh && <span className="text-[13px] text-ink-muted">{a.en}</span>}
            </div>
            <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fill, minmax(220px, 1fr))' }}>
              {shots.map((s) => {
                const e = edits.shots[s.id];
                const v = e?.verdict ? VERDICT_STYLE[e.verdict] : null;
                const poster = s.stills[0] ? media(s.stills[0].url) : undefined;
                const on = hover === s.id && !!s.clip;
                const leave = () => setHover((h) => (h === s.id ? null : h));
                return (
                  <button key={s.id} type="button" onClick={() => onOpenShot(s.id)}
                    onMouseEnter={() => setHover(s.id)} onMouseLeave={leave} onFocus={() => setHover(s.id)} onBlur={leave}
                    aria-label={`Open shot ${s.id}${s.clip ? '' : ' (no clip)'}`}
                    className="group overflow-hidden rounded-md border border-hairline bg-surface text-left hover:border-ink-muted focus-visible:outline-2 focus-visible:outline-cinnabar">
                    <div className="relative aspect-video bg-black">
                      {poster && <img src={poster} alt="" loading="lazy" className="h-full w-full object-cover" />}
                      {on && (
                        <video src={media(s.clip!.url)} autoPlay muted loop playsInline preload="auto" className="absolute inset-0 h-full w-full object-cover" />
                      )}
                      {!s.clip && <span className="absolute inset-0 flex items-center justify-center bg-black/50 text-[12px] text-white/80">no clip</span>}
                      {s.clip && !on && <span className="absolute bottom-1 right-1 rounded bg-black/60 p-0.5 text-white/80"><Film size={11} /></span>}
                      {v && <span className={cx('absolute left-1.5 top-1.5 h-2.5 w-2.5 rounded-full ring-2 ring-white', v.dot)} />}
                    </div>
                    <div className="flex items-center gap-1.5 px-2 py-1 text-[11px]">
                      <span className="font-mono font-semibold">{s.id}</span>
                      <span className="font-mono text-ink-faint">{s.dur.toFixed(1)} s</span>
                      <span className="ml-auto flex gap-1">
                        {asked.has(s.id) && <Chip tone="amber">retake requested</Chip>}
                        {!asked.has(s.id) && e?.clip_pick && <Chip tone="leaf">other take</Chip>}
                      </span>
                    </div>
                  </button>
                );
              })}
            </div>
          </section>
        );
      })}
    </div>
  );
}
