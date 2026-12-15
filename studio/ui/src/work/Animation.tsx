// Animation: every shot's clip as one grid, act by act. The poster is the key frame; the clip plays muted while the
// pointer (or the keyboard focus) is on it, so nothing loads until asked. A click opens the shot, where its earlier
// takes and a retake request are.
import { Film } from 'lucide-react';
import { useMemo, useState } from 'react';
import { media } from '../api';
import type { Shot } from '../types';
import { cx, VERDICT_STYLE } from '../util';
import { Chip, Empty, PageHead } from './kit';
import type { StageProps } from './stage';

type Filter = 'all' | 'missing' | 'fix' | 'changed' | 'asked';

export function Animation({ view, edits, openShot }: StageProps) {
  const [size, setSize] = useState(240);
  const [only, setOnly] = useState<Filter>('all');
  const [hover, setHover] = useState<string | null>(null);
  const byId = useMemo(() => new Map(view.shots.map((s) => [s.id, s])), [view.shots]);
  const asked = new Set(edits.asks.filter((a) => a.kind === 'video' && !a.done).map((a) => a.target));
  const test = (s: Shot, f: Filter) => {
    const e = edits.shots[s.id];
    if (f === 'missing') return !s.clip;
    if (f === 'fix') return e?.verdict === 'fix' || e?.verdict === 'retake';
    if (f === 'changed') return !!e?.clip_pick;
    if (f === 'asked') return asked.has(s.id);
    return true;
  };
  const clips = view.shots.filter((s) => s.clip);
  const routes = new Map<string, number>();
  for (const s of clips) routes.set(s.clip!.route || 'unknown', (routes.get(s.clip!.route || 'unknown') || 0) + 1);

  return (
    <div className="space-y-4">
      <PageHead title="Animation"
        hint="Every clip of the cut. Hover (or tab to) a clip to play it muted; open a shot to step it frame by frame, use an earlier take, or request a retake.">
        <span className="text-[12px] text-ink-muted">
          {clips.length}/{view.shots.length} shots animated
        </span>
      </PageHead>
      {routes.size > 0 && (
        <div className="flex flex-wrap items-center gap-1.5 text-[11px] text-ink-muted">
          <span>Models:</span>
          {[...routes].map(([r, n]) => <Chip key={r}>{r} × {n}</Chip>)}
        </div>
      )}
      <div className="flex flex-wrap items-center gap-2 text-[12px]">
        {(['all', 'missing', 'fix', 'changed', 'asked'] as Filter[]).map((k) => (
          <button key={k} type="button" aria-pressed={only === k} onClick={() => setOnly(k)}
            className={cx('rounded-full border px-2.5 py-1', only === k ? 'border-ink bg-ink text-white' : 'border-hairline bg-surface text-ink-muted hover:bg-muted')}>
            {{ all: 'All', missing: 'No clip', fix: 'To fix', changed: 'Take changed', asked: 'Retake requested' }[k]} (
            {view.shots.filter((s) => test(s, k)).length})
          </button>
        ))}
        <label className="ml-auto flex items-center gap-2 text-ink-muted">
          Size
          <input type="range" min={160} max={480} value={size} onChange={(e) => setSize(Number(e.target.value))} />
        </label>
      </div>
      {!view.shots.length && <Empty>No shots in this version.</Empty>}
      {view.acts.map((a) => {
        const shots = a.shots.map((id) => byId.get(id)).filter((s): s is Shot => !!s && test(s, only));
        if (!shots.length) return null;
        return (
          <section key={a.id}>
            <div className="mb-1.5 flex items-baseline gap-3">
              <h3 className="font-display text-lg font-semibold">{a.zh || a.en}</h3>
              {a.zh && <span className="text-[13px] text-ink-muted">{a.en}</span>}
              <span className="ml-auto font-mono text-[11px] text-ink-faint">{shots.length} shots</span>
            </div>
            <div className="grid gap-2" style={{ gridTemplateColumns: `repeat(auto-fill, minmax(${size}px, 1fr))` }}>
              {shots.map((s) => {
                const e = edits.shots[s.id];
                const v = e?.verdict ? VERDICT_STYLE[e.verdict] : null;
                const poster = s.stills[0] ? media(s.stills[0].url) : undefined;
                const on = hover === s.id && !!s.clip;
                return (
                  <button key={s.id} type="button" onClick={() => openShot(s.id)}
                    onMouseEnter={() => setHover(s.id)} onMouseLeave={() => setHover((h) => (h === s.id ? null : h))}
                    onFocus={() => setHover(s.id)} onBlur={() => setHover((h) => (h === s.id ? null : h))}
                    aria-label={`Open shot ${s.id}${s.clip ? '' : ' (no clip)'}`}
                    className="group overflow-hidden rounded-md border border-hairline bg-surface text-left hover:border-ink-muted focus-visible:outline-2 focus-visible:outline-cinnabar">
                    <div className="relative aspect-video bg-black">
                      {poster && <img src={poster} alt="" loading="lazy" className="h-full w-full object-cover" />}
                      {on && (
                        <video src={media(s.clip!.url)} autoPlay muted loop playsInline preload="auto"
                          className="absolute inset-0 h-full w-full object-cover" />
                      )}
                      {!s.clip && (
                        <span className="absolute inset-0 flex items-center justify-center bg-black/50 text-[12px] text-white/80">no clip</span>
                      )}
                      {s.clip && !on && (
                        <span className="absolute bottom-1 right-1 rounded bg-black/60 p-0.5 text-white/80"><Film size={11} /></span>
                      )}
                      {v && <span className={cx('absolute left-1.5 top-1.5 h-2.5 w-2.5 rounded-full ring-2 ring-white', v.dot)} />}
                    </div>
                    <div className="space-y-0.5 px-2 py-1 text-[11px]">
                      <div className="flex items-baseline justify-between gap-2">
                        <span className="font-mono font-semibold">{s.id}</span>
                        <span className="font-mono text-ink-faint">
                          {s.dur.toFixed(1)} s{s.clip?.seconds != null && Math.abs(s.clip.seconds - s.dur) > 0.05 ? ` of ${s.clip.seconds} s` : ''}
                        </span>
                      </div>
                      <div className="flex flex-wrap items-center gap-1">
                        {s.clip?.route && <span className="truncate text-ink-faint">{s.clip.route}</span>}
                        {e?.clip_pick && <Chip tone="leaf">take changed</Chip>}
                        {asked.has(s.id) && <Chip tone="amber">retake requested</Chip>}
                      </div>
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
