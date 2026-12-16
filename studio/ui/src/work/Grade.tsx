// A shot's colour grade: six plain sliders over an ASC CDL (exposure, warmth, tint, midtones, blacks, saturation), the
// key frame graded as they move (hold "Before" to compare), an RGB parade of the graded frame, and "Match to" another
// shot of the act, which sets the slopes so this frame's average colour meets that one's. The grade is kept in the
// draft and applied to the shot's clip when the film is rebuilt (the runner: studio/edit.py, the same arithmetic).
import { SlidersHorizontal } from 'lucide-react';
import { useEffect, useMemo, useRef, useState } from 'react';
import { media } from '../api';
import { applyCdl, fromSimple, IDENTITY, isIdentity, tidy, toSimple, type Simple } from '../cdl';
import type { Cdl, Edits, FilmView, Shot } from '../types';
import { cx, setShot } from '../util';

const W = 480;
const H = 270;

/** Pixels of an image at a size, or null when it cannot be read (not loaded, or another site's without CORS). */
export function pixels(url: string, w: number, h: number): Promise<ImageData | null> {
  return new Promise((resolve) => {
    const img = new Image();
    img.crossOrigin = 'anonymous';
    img.onload = () => {
      try {
        const c = document.createElement('canvas');
        c.width = w;
        c.height = h;
        const g = c.getContext('2d', { willReadFrequently: true })!;
        g.drawImage(img, 0, 0, w, h);
        resolve(g.getImageData(0, 0, w, h));
      } catch {
        resolve(null);
      }
    };
    img.onerror = () => resolve(null);
    img.src = url;
  });
}

export function meanRgb(px: Uint8ClampedArray): [number, number, number] {
  const s = [0, 0, 0];
  for (let i = 0; i < px.length; i += 4) for (let c = 0; c < 3; c++) s[c] += px[i + c];
  const n = px.length / 4 || 1;
  return [s[0] / n / 255, s[1] / n / 255, s[2] / n / 255];
}

const graded = (d: ImageData, g: Cdl) => {
  const px = new Uint8ClampedArray(d.data);
  applyCdl(px, g);
  return px;
};

/** The grade in effect for a shot: the draft's, else the one its film was rendered with. */
export const gradeOf = (edits: Edits, s: Shot): Cdl | undefined => edits.shots[s.id]?.grade ?? s.grade ?? undefined;

const SLIDERS: { k: keyof Simple; label: string; min: number; max: number; step: number; fmt: (v: number) => string }[] = [
  { k: 'exposure', label: 'Exposure', min: -2, max: 2, step: 0.05, fmt: (v) => `${v > 0 ? '+' : ''}${v.toFixed(2)} stops` },
  { k: 'warmth', label: 'Warmth', min: -3, max: 3, step: 0.1, fmt: (v) => v.toFixed(1) },
  { k: 'tint', label: 'Tint', min: -3, max: 3, step: 0.1, fmt: (v) => v.toFixed(1) },
  { k: 'midtones', label: 'Midtones', min: -2, max: 2, step: 0.05, fmt: (v) => v.toFixed(2) },
  { k: 'blacks', label: 'Blacks', min: -0.1, max: 0.1, step: 0.005, fmt: (v) => v.toFixed(3) },
  { k: 'sat', label: 'Saturation', min: 0, max: 2, step: 0.05, fmt: (v) => `${Math.round(v * 100)}%` },
];

export function Grade({ view, shot, edits, editable, update }: {
  view: FilmView; shot: Shot; edits: Edits; editable: boolean; update: (fn: (e: Edits) => Edits) => void;
}) {
  const rendered = shot.grade ?? undefined;
  const g = gradeOf(edits, shot) ?? IDENTITY;
  const changed = edits.shots[shot.id]?.grade !== undefined;
  const [open, setOpen] = useState(!isIdentity(g));
  const [src, setSrc] = useState<ImageData | null | 'failed'>(null);
  const [before, setBefore] = useState(false);
  const [busy, setBusy] = useState(false);
  const pic = useRef<HTMLCanvasElement>(null);
  const scope = useRef<HTMLCanvasElement>(null);
  const still = shot.stills[0];
  useEffect(() => {
    if (!open || !still) return;
    let alive = true;
    setSrc(null);
    pixels(media(still.url), W, H).then((d) => alive && setSrc(d ?? 'failed'));
    return () => {
      alive = false;
    };
  }, [open, still?.url]);
  const shown = useMemo(() => (src && src !== 'failed' ? (before ? new Uint8ClampedArray(src.data) : graded(src, g)) : null), [src, g, before]);
  useEffect(() => {
    if (!shown) return;
    pic.current?.getContext('2d')?.putImageData(new ImageData(new Uint8ClampedArray(shown), W, H), 0, 0);
    drawParade(scope.current, shown);
  }, [shown]);

  const set = (next: Cdl) => {
    const t = tidy(next);
    const same = JSON.stringify(t ?? null) === JSON.stringify(tidy(rendered ?? IDENTITY) ?? null);
    update((e) => setShot(e, shot.id, { grade: same ? undefined : t ?? IDENTITY }));
  };
  const simple = toSimple(g);
  const act = view.shots.filter((s) => s.act === shot.act && s.id !== shot.id && s.stills[0]);
  const match = async (id: string) => {
    const ref = view.shots.find((s) => s.id === id);
    if (!ref || !still) return;
    setBusy(true);
    const [a, b] = await Promise.all([pixels(media(still.url), 64, 36), pixels(media(ref.stills[0].url), 64, 36)]);
    setBusy(false);
    if (!a || !b) return;
    const to = meanRgb(graded(b, gradeOf(edits, ref) ?? IDENTITY));
    let next: Cdl = { ...g, slope: [...g.slope] as Cdl['slope'] };
    for (let i = 0; i < 4; i++) { // the slopes, nudged until the graded average meets the other shot's
      const m = meanRgb(graded(a, next));
      next = { ...next, slope: next.slope.map((s, c) => Math.min(4, Math.max(0.25, s * (to[c] / Math.max(m[c], 0.01))))) as Cdl['slope'] };
    }
    set(next);
  };

  if (!still) return null;
  return (
    <section className="rounded-lg border border-hairline bg-surface p-3">
      <button type="button" aria-expanded={open} onClick={() => setOpen(!open)} className="flex w-full items-center gap-2 text-left">
        <SlidersHorizontal size={14} className="text-ink-muted" />
        <span className="text-[13px] font-semibold">Colour grade</span>
        <span className="text-[12px] text-ink-muted">
          {changed ? 'changed: applied when the film is rebuilt' : isIdentity(g) ? 'none' : 'in this version'}
        </span>
        <span className="ml-auto text-[11px] text-ink-faint">{open ? 'Hide' : 'Show'}</span>
      </button>
      {open && (
        <div className="mt-3 grid gap-3 lg:grid-cols-[minmax(0,1fr)_260px]">
          <div className="space-y-2">
            {src === 'failed' ? (
              <p className="text-[12px] text-ink-faint">The key frame could not be read here (the bucket must let this site read it).</p>
            ) : (
              <canvas ref={pic} width={W} height={H} className="w-full rounded-md bg-black" aria-label={`${shot.id} key frame, ${before ? 'before' : 'after'} the grade`} />
            )}
            <div className="flex flex-wrap items-center gap-2 text-[11px]">
              <button type="button" onPointerDown={() => setBefore(true)} onPointerUp={() => setBefore(false)} onPointerLeave={() => setBefore(false)}
                onKeyDown={(e) => e.key === ' ' && setBefore(true)} onKeyUp={() => setBefore(false)}
                className={cx('rounded-md border px-2 py-0.5 font-semibold', before ? 'border-ink bg-ink text-canvas' : 'border-hairline hover:bg-muted')}>
                Hold for before
              </button>
              <canvas ref={scope} width={258} height={64} className="h-16 rounded bg-black" aria-label="RGB parade of the graded frame" />
              <span className="text-ink-faint">RGB parade</span>
            </div>
          </div>
          <div className="space-y-1.5">
            {SLIDERS.map((s) => (
              <label key={s.k} className="block text-[11px]">
                <span className="flex justify-between text-ink-muted"><span>{s.label}</span><span className="font-mono">{s.fmt(simple[s.k])}</span></span>
                <input type="range" min={s.min} max={s.max} step={s.step} value={simple[s.k]} disabled={!editable} className="w-full accent-cinnabar"
                  onChange={(e) => set(fromSimple({ ...simple, [s.k]: Number(e.target.value) }))}
                  onDoubleClick={() => set(fromSimple({ ...simple, [s.k]: s.k === 'sat' ? 1 : 0 }))} />
              </label>
            ))}
            {editable && (
              <div className="flex flex-wrap items-center gap-2 pt-1">
                {act.length > 0 && (
                  <select value="" disabled={busy} onChange={(e) => e.target.value && void match(e.target.value)}
                    className="rounded-md border border-hairline bg-surface px-1.5 py-1 text-[11px]" aria-label="Match to another shot">
                    <option value="">{busy ? 'Matching…' : 'Match to shot…'}</option>
                    {act.map((s) => <option key={s.id} value={s.id}>{s.id}</option>)}
                  </select>
                )}
                <button type="button" onClick={() => set(IDENTITY)} disabled={isIdentity(g)}
                  className="rounded-md border border-hairline px-2 py-1 text-[11px] hover:bg-muted disabled:opacity-40">No grade</button>
                {changed && (
                  <button type="button" onClick={() => update((e) => setShot(e, shot.id, { grade: undefined }))}
                    className="rounded-md border border-hairline px-2 py-1 text-[11px] hover:bg-muted">Undo changes</button>
                )}
              </div>
            )}
            <p className="pt-1 font-mono text-[10px] leading-snug text-ink-faint">
              CDL slope {g.slope.map((x) => x.toFixed(3)).join(' ')} · offset {g.offset.map((x) => x.toFixed(3)).join(' ')} · power{' '}
              {g.power.map((x) => x.toFixed(3)).join(' ')} · sat {g.sat.toFixed(3)}
            </p>
          </div>
        </div>
      )}
    </section>
  );
}

/** Three waveforms side by side (R, G, B): each column of the picture, its values from black (bottom) to white. */
function drawParade(cv: HTMLCanvasElement | null, px: Uint8ClampedArray) {
  const g = cv?.getContext('2d');
  if (!cv || !g) return;
  const pw = Math.floor(cv.width / 3);
  const h = cv.height;
  const n = new Uint32Array(cv.width * h);
  for (let y = 0; y < H; y += 2) {
    for (let x = 0; x < W; x += 2) {
      const i = (y * W + x) * 4;
      const col = Math.floor((x / W) * (pw - 2));
      for (let c = 0; c < 3; c++) {
        const row = h - 1 - Math.floor((px[i + c] / 255) * (h - 1));
        n[row * cv.width + c * pw + 1 + col]++;
      }
    }
  }
  const out = g.createImageData(cv.width, h);
  const k = 255 / 6;
  for (let p = 0; p < n.length; p++) {
    const v = Math.min(255, n[p] * k);
    const c = Math.min(2, Math.floor((p % cv.width) / pw));
    out.data[p * 4 + c] = v;
    if (v) out.data[p * 4 + ((c + 1) % 3)] = v * 0.25;
    out.data[p * 4 + 3] = 255;
  }
  g.putImageData(out, 0, 0);
}
