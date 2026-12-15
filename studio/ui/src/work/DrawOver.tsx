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

/** Over a picture (the parent is position: relative and the picture's size). */
export function DrawOver({ strokes, editable, onChange }: { strokes: Stroke[]; editable: boolean; onChange?: (s: Stroke[]) => void }) {
  const cv = useRef<HTMLCanvasElement>(null);
  const [live, setLive] = useState<number[] | null>(null);
  useEffect(() => {
    if (!cv.current) return;
    const c = cv.current;
    paint(c, strokes, live);
    const ro = new ResizeObserver(() => paint(c, strokes, live));
    ro.observe(c);
    return () => ro.disconnect();
  }, [strokes, live]);
  const at = (e: React.PointerEvent) => {
    const r = cv.current!.getBoundingClientRect();
    return [r3((e.clientX - r.left) / r.width), r3((e.clientY - r.top) / r.height)];
  };
  const drawing = editable && !!onChange;
  return (
    <>
      <canvas ref={cv} aria-label="Drawn note"
        className={`absolute inset-0 h-full w-full ${drawing ? 'cursor-crosshair touch-none' : 'pointer-events-none'}`}
        onPointerDown={drawing ? (e) => { (e.target as HTMLElement).setPointerCapture(e.pointerId); setLive(at(e)); } : undefined}
        onPointerMove={drawing ? (e) => live && setLive([...live, ...at(e)]) : undefined}
        onPointerUp={drawing ? () => {
          if (live && live.length >= 2) onChange!([...strokes, { p: live }]);
          setLive(null);
        } : undefined} />
      {drawing && strokes.length > 0 && (
        <button type="button" onClick={() => onChange!(strokes.slice(0, -1))} aria-label="Undo the last stroke"
          className="absolute right-2 top-2 inline-flex items-center gap-1 rounded-md bg-black/60 px-2 py-1 text-[11px] font-semibold text-white hover:bg-black/80">
          <Undo2 size={12} /> Undo
        </button>
      )}
    </>
  );
}
