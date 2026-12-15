// The cut as a strip: its acts, its shots (coloured by verdict), the frame marks, and the playhead. Click to seek.
import { ZoomIn, ZoomOut } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import type { Edits, FilmView } from '../types';
import { clock, cx, VERDICT_STYLE } from '../util';

interface Props {
  view: FilmView;
  edits: Edits;
  t: number;
  current: string | null;
  onSeek: (t: number) => void;
}

export function Timeline({ view, edits, t, current, onSeek }: Props) {
  const [zoom, setZoom] = useState(1);
  const box = useRef<HTMLDivElement>(null);
  const D = Math.max(view.duration, 0.001);
  const pct = (x: number) => `${(Math.min(Math.max(x, 0), D) / D) * 100}%`;

  // keep the playhead in sight when zoomed in
  useEffect(() => {
    const el = box.current;
    if (!el || zoom === 1) return;
    const x = (t / D) * el.scrollWidth;
    if (x < el.scrollLeft + 40 || x > el.scrollLeft + el.clientWidth - 40) el.scrollLeft = x - el.clientWidth / 2;
  }, [t, zoom, D]);

  const seekAt = (ev: React.MouseEvent<HTMLDivElement>) => {
    const r = ev.currentTarget.getBoundingClientRect();
    onSeek(((ev.clientX - r.left) / r.width) * D);
  };
  const marks = Object.entries(edits.shots).flatMap(([sid, s]) =>
    (s.marks || []).filter((m) => m.where === 'film').map((m) => ({ sid, ...m })),
  );
  const ticks: number[] = [];
  const every = D / zoom > 600 ? 60 : D / zoom > 240 ? 30 : D / zoom > 60 ? 10 : 5;
  for (let x = 0; x <= D; x += every) ticks.push(x);

  return (
    <div className="rounded-lg border border-hairline bg-surface">
      <div className="flex items-center justify-between border-b border-hairline px-3 py-1.5 text-[11px] text-ink-muted">
        <span>
          {view.shots.length} shots · {clock(D)} · {view.fps} fps
        </span>
        <span className="flex items-center gap-1">
          <button type="button" className="rounded p-1 hover:bg-muted disabled:opacity-40" disabled={zoom <= 1}
            onClick={() => setZoom(Math.max(1, zoom / 2))} title="Zoom out">
            <ZoomOut size={14} />
          </button>
          <span className="w-8 text-center font-mono">{zoom}×</span>
          <button type="button" className="rounded p-1 hover:bg-muted disabled:opacity-40" disabled={zoom >= 16}
            onClick={() => setZoom(Math.min(16, zoom * 2))} title="Zoom in">
            <ZoomIn size={14} />
          </button>
        </span>
      </div>
      <div ref={box} className="overflow-x-auto">
        <div className="relative select-none" style={{ width: `${zoom * 100}%`, minWidth: '100%' }}>
          {/* ruler */}
          <div className="relative h-5 cursor-pointer border-b border-hairline bg-canvas" onClick={seekAt}>
            {ticks.map((x) => (
              <span key={x} className="absolute top-0 h-full border-l border-hairline pl-1 font-mono text-[9px] leading-5 text-ink-faint"
                style={{ left: pct(x) }}>
                {clock(x).replace(/\.0$/, '')}
              </span>
            ))}
          </div>
          {/* acts */}
          <div className="relative h-6 border-b border-hairline">
            {view.acts.map((a, i) => (
              <button key={a.id} type="button" onClick={() => onSeek(a.start)}
                className={cx('absolute top-0 h-full overflow-hidden truncate border-r border-white px-1.5 text-left text-[10px] leading-6',
                  i % 2 ? 'bg-muted text-ink-muted' : 'bg-[#E9E5DC] text-ink')}
                style={{ left: pct(a.start), width: pct(a.end - a.start) }} title={`${a.zh} ${a.en}`}>
                {a.zh || a.en}
              </button>
            ))}
          </div>
          {/* shots */}
          <div className="relative h-10">
            {view.shots.map((s) => {
              const e = edits.shots[s.id];
              const v = e?.verdict ? VERDICT_STYLE[e.verdict] : null;
              return (
                <button key={s.id} type="button" onClick={() => onSeek(s.start)}
                  title={`${s.id} · ${clock(s.start)} · ${s.dur.toFixed(2)} s${s.line.zh ? ` · ${s.line.zh}` : ''}`}
                  className={cx('absolute top-1 bottom-1 overflow-hidden rounded-[3px] border text-[9px] font-medium leading-none',
                    current === s.id ? 'border-ink bg-ink text-white' : 'border-hairline bg-surface text-ink-muted hover:bg-muted')}
                  style={{ left: pct(s.start), width: `calc(${pct(s.dur)} - 1px)` }}>
                  <span className="block truncate px-0.5 pt-1">{s.id}</span>
                  {v && <span className={cx('absolute bottom-0 left-0 right-0 h-1', v.dot)} />}
                  {e?.note && <span className="absolute right-0.5 top-0.5 h-1.5 w-1.5 rounded-full bg-amber" />}
                </button>
              );
            })}
          </div>
          {/* marks */}
          {marks.map((m, i) => (
            <button key={`${m.sid}-${m.frame}-${i}`} type="button" title={`${m.sid} · frame ${m.frame}: ${m.note}`}
              onClick={() => onSeek((m.frame + 0.25) / view.fps)}
              className="absolute top-5 z-10 -ml-[5px] h-0 w-0 border-x-[5px] border-t-[7px] border-x-transparent border-t-cinnabar"
              style={{ left: pct(m.frame / view.fps) }} />
          ))}
          {/* playhead */}
          <div className="pointer-events-none absolute top-0 bottom-0 z-20 w-px bg-cinnabar" style={{ left: pct(t) }}>
            <div className="-ml-[4px] h-2 w-[9px] rounded-b-sm bg-cinnabar" />
          </div>
        </div>
      </div>
    </div>
  );
}
