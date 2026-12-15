// A note drawn on the frame: strokes over the picture, kept with the frame mark as points from 0 to 1 across and down
// the picture (so they fit it at any size). Editing: draw with the pointer; Undo takes the last stroke away. Shown
// only on the marked frame.
import { Undo2 } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import type { Stroke } from '../types';

const r3 = (x: number) => Math.round(Math.min(1, Math.max(0, x)) * 1000) / 1000;

function paint(cv: HTMLCanvasElement, strokes: Stroke[], live: number[] | null) {
  const g = cv.getContext('2d');
  if (!g) return;
  const w = cv.clientWidth;
  const h = cv.clientHeight;
  const dpr = window.devicePixelRatio || 1;
  if (cv.width !== Math.round(w * dpr) || cv.height !== Math.round(h * dpr)) {
    cv.width = Math.round(w * dpr);
    cv.height = Math.round(h * dpr);
  }
  g.setTransform(dpr, 0, 0, dpr, 0, 0);
  g.clearRect(0, 0, w, h);
  g.lineCap = 'round';
  g.lineJoin = 'round';
  for (const s of [...strokes.map((x) => x.p), ...(live ? [live] : [])]) {
    if (s.length < 2) continue;
    g.beginPath();
    for (let i = 0; i < s.length; i += 2) (i ? g.lineTo : g.moveTo).call(g, s[i] * w, s[i + 1] * h);
    if (s.length === 2) g.lineTo(s[0] * w + 0.1, s[1] * h);
    g.strokeStyle = 'rgba(0,0,0,.55)';
    g.lineWidth = 5;
    g.stroke();
    g.strokeStyle = '#e0452b';
    g.lineWidth = 3;
    g.stroke();
  }
}

/** Over a picture: the parent is position: relative and the picture's box. With `aspect` (width / height) the strokes
 *  keep to the picture inside it when the box letterboxes it (a video with object-fit: contain). */
export function DrawOver({ strokes, editable, onChange, aspect }: {
  strokes: Stroke[]; editable: boolean; onChange?: (s: Stroke[]) => void; aspect?: number;
}) {
  const box = useRef<HTMLDivElement>(null);
  const cv = useRef<HTMLCanvasElement>(null);
  const [live, setLive] = useState<number[] | null>(null);
  const [rect, setRect] = useState<{ l: number; t: number; w: number; h: number } | null>(null);
  useEffect(() => {
    const b = box.current;
    if (!b) return;
    const fit = () => {
      const W = b.clientWidth;
      const H = b.clientHeight;
      let w = W;
      let h = H;
      if (aspect && W && H) {
        h = W / aspect;
        if (h > H) { h = H; w = H * aspect; }
      }
      setRect((r) => r && r.w === w && r.h === h && r.l === (W - w) / 2 && r.t === (H - h) / 2 ? r : { l: (W - w) / 2, t: (H - h) / 2, w, h });
    };
    fit();
    const ro = new ResizeObserver(fit);
    ro.observe(b);
    return () => ro.disconnect();
  }, [aspect]);
  useEffect(() => {
    if (cv.current && rect) paint(cv.current, strokes, live);
  }, [strokes, live, rect]);
  const at = (e: React.PointerEvent) => {
    const r = cv.current!.getBoundingClientRect();
    return [r3((e.clientX - r.left) / r.width), r3((e.clientY - r.top) / r.height)];
  };
  const drawing = editable && !!onChange;
  return (
    <div ref={box} className="pointer-events-none absolute inset-0">
      {rect && (
        <canvas ref={cv} aria-label={drawing ? 'Draw a note on this frame' : 'A note drawn on this frame'}
          style={{ left: rect.l, top: rect.t, width: rect.w, height: rect.h }}
          className={`absolute ${drawing ? 'pointer-events-auto cursor-crosshair touch-none select-none' : ''}`}
          onPointerDown={drawing ? (e) => { e.preventDefault(); (e.target as HTMLElement).setPointerCapture(e.pointerId); setLive(at(e)); } : undefined}
          onPointerMove={drawing ? (e) => live && setLive([...live, ...at(e)]) : undefined}
          onPointerUp={drawing ? () => {
            if (live && live.length >= 2) onChange!([...strokes, { p: live }]);
            setLive(null);
          } : undefined} />
      )}
      {drawing && strokes.length > 0 && (
        <button type="button" onClick={() => onChange!(strokes.slice(0, -1))} aria-label="Undo the last stroke"
          className="pointer-events-auto absolute right-2 top-2 inline-flex items-center gap-1 rounded-md bg-black/60 px-2 py-1 text-[11px] font-semibold text-white hover:bg-black/80">
          <Undo2 size={12} /> Undo
        </button>
      )}
    </div>
  );
}
