// The cut as a strip: its acts, its shots as a scroll of their key frames (a bar under each for its verdict), the frame
// marks, and the playhead. Hover to see the shot under the pointer, click to go to it, double-click to open it.
// "Tracks" opens it into an editor's timeline: the picture (V1), the dialogue (A1), the music with its fades (A2) and
// the titles; and Export, the cut as an EDL or an OpenTimelineIO file (cut.ts).
import { ChevronDown, ChevronRight, Download, ZoomIn, ZoomOut } from 'lucide-react';
import { useEffect, useMemo, useRef, useState } from 'react';
import type { ReactNode } from 'react';
import { media } from '../api';
import type { Edits, FilmView, Shot } from '../types';
import type { Stage } from '../util';
import { clock, cx, shotAt, VERDICT_STYLE } from '../util';
import type { Heard } from './Animatic';
import { cueTakes, useCueIndex } from './Animatic';
import type { CutOptions } from './cut';
import { edl, lanes, otio, voiceParts } from './cut';
import type { Takes } from './takes';

interface Props {
  view: FilmView;
  edits: Edits;
  t: number;
  current: string | null;
  onSeek: (t: number) => void;
  takes?: Takes; // the take each cue plays, on the music track and in the export
  onOpenShot?: (id: string) => void;
  onOpenItem?: (stage: Stage, id: string) => void; // a line or a cue, in Sound
  lead?: ReactNode; // in the strip's header, after the counts (Watch: the review stepper)
}

const TRACKS = 'studio-tracks'; // the strip opened into tracks, kept in this browser
const NONE: Takes['of'] = () => [];

export function Timeline({ view, edits, t, current, onSeek, takes, onOpenShot, onOpenItem, lead }: Props) {
  const [zoom, setZoom] = useState(1);
  const [tracks, setTracks] = useState(() => {
    try {
      return localStorage.getItem(TRACKS) === '1';
    } catch {
      return false;
    }
  });
  const box = useRef<HTMLDivElement>(null);
  const outer = useRef<HTMLDivElement>(null);
  // the band the shots lie on: from the first shot's start to the last one's end
  const band = useMemo(() => (view.shots.length
    ? { a: Math.min(...view.shots.map((s) => s.start)), b: Math.max(...view.shots.map((s) => s.start + s.dur)) } : null), [view.shots]);
  const [peek, setPeek] = useState<{ s: Shot; x: number; w: number } | null>(null);
  const D = Math.max(view.duration, 0.001);
  const pct = (x: number) => `${(Math.min(Math.max(x, 0), D) / D) * 100}%`;
  useCueIndex(view, edits, takes, tracks);
  const of = takes?.of ?? NONE;
  const heard = useMemo(() => cueTakes(view, edits, of), [view, edits, of]);
  const music = useMemo(() => lanes(view.cues.length ? view.cues : view.music.map((m) => ({ ...m, fin: 0, fout: 0 })), (c) => c.t0, (c) => c.t1),
    [view.cues, view.music]);
  const musicH = 4 + 22 * Math.max(1, music.length);
  const flip = () => {
    setTracks(!tracks);
    try {
      localStorage.setItem(TRACKS, tracks ? '0' : '1');
    } catch { /* not kept */ }
  };

  // keep the playhead in sight when zoomed in
  useEffect(() => {
    const el = box.current;
    if (!el || zoom === 1) return;
    const x = (t / D) * el.scrollWidth;
    if (x < el.scrollLeft + 40 || x > el.scrollLeft + el.clientWidth - 40) el.scrollLeft = x - el.clientWidth / 2;
  }, [t, zoom, D]);

  // the shot under the pointer, shown above the strip (the strip scrolls; the card is placed against its frame)
  const look = (ev: React.MouseEvent<HTMLDivElement>) => {
    const r = ev.currentTarget.getBoundingClientRect();
    const o = outer.current?.getBoundingClientRect();
    const s = o && r.width ? shotAt(view.shots, ((ev.clientX - r.left) / r.width) * D) : undefined;
    setPeek(s && o ? { s, x: ev.clientX - o.left, w: o.width } : null);
  };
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
  const label = 'flex items-center pl-1.5';
  const ruled = `${label} border-b border-hairline`;

  return (
    <div ref={outer} className="relative rounded-lg border border-hairline bg-surface">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 border-b border-hairline px-3 py-1 text-[11px] text-ink-muted">
        <span>
          {view.shots.length} shots · {clock(D)} · {view.fps} fps
        </span>
        {lead}
        <span className="ml-auto flex items-center gap-1">
          <button type="button" aria-expanded={tracks} onClick={flip} title="The picture, dialogue, music and titles as tracks"
            className={cx('inline-flex items-center gap-0.5 rounded px-1.5 py-0.5 hover:bg-muted', tracks && 'font-semibold text-ink')}>
            {tracks ? <ChevronDown size={13} /> : <ChevronRight size={13} />} Tracks
          </button>
          {tracks && <Export view={view} edits={edits} heard={heard} />}
          <span className="mx-1 h-4 w-px bg-hairline" />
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
      <div className="flex">
        {tracks && (
          <div className="w-9 shrink-0 select-none border-r border-hairline bg-canvas font-mono text-[9px] text-ink-faint" aria-hidden>
            <div className={cx(ruled, 'h-5')} />
            <div className={cx(ruled, 'h-6')} />
            <div className={cx(ruled, 'h-14')} title="Picture">V1</div>
            <div className={cx(ruled, 'h-6')} title="Dialogue">A1</div>
            <div className={ruled} style={{ height: musicH }} title="Music">A2</div>
            <div className={cx(label, 'h-5')} title="Titles">T</div>
          </div>
        )}
        <div ref={box} className="min-w-0 flex-1 overflow-x-auto">
          <div className="relative select-none" style={{ width: `${zoom * 100}%`, minWidth: '100%' }}
            onMouseMove={look} onMouseLeave={() => setPeek(null)}>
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
                  className={cx('absolute top-0 h-full overflow-hidden truncate border-r border-white px-1.5 text-left text-[11px] leading-6',
                    i % 2 ? 'bg-muted text-ink-muted' : 'bg-lane text-ink')}
                  style={{ left: pct(a.start), width: pct(a.end - a.start) }} title={`${a.zh} ${a.en}`}>
                  {a.zh || a.en}
                </button>
              ))}
            </div>
            {/* shots (V1): the key frames end to end on one band, like a handscroll, faded a little into the panel but for
                the shot on screen and the one under the pointer; a bar under a shot for its verdict */}
            <div className={cx('relative h-14', tracks && 'border-b border-hairline')}>
              {band && (
                <div className="absolute top-1 bottom-1 overflow-hidden rounded-[3px] bg-surface"
                  style={{ left: pct(band.a), width: pct(band.b - band.a) }}>
                  {view.shots.map((s, i) => {
                    const e = edits.shots[s.id];
                    const v = e?.verdict ? VERDICT_STYLE[e.verdict] : null;
                    const on = current === s.id;
                    const still = s.stills[0];
                    const at = (x: number) => ((x - band.a) / (band.b - band.a)) * 100;
                    return (
                      <button key={s.id} type="button" onClick={() => onSeek(s.start)}
                        onDoubleClick={onOpenShot ? () => onOpenShot(s.id) : undefined}
                        aria-label={`${s.id} · ${clock(s.start)} · ${s.dur.toFixed(2)} s${s.line.zh ? ` · ${s.line.zh}` : ''}`}
                        className={cx('group @container absolute inset-y-0 overflow-hidden text-[9px] font-medium leading-none',
                          still ? 'text-white' : 'bg-muted text-ink-muted')}
                        // a pixel over the next one, so no seam shows between two pictures
                        style={{ left: `${at(s.start)}%`, width: i < view.shots.length - 1 ? `calc(${at(s.start + s.dur) - at(s.start)}% + 1px)` : `${at(s.start + s.dur) - at(s.start)}%` }}>
                        {still && <img src={media(still.url)} alt="" loading="lazy" draggable={false} className="absolute inset-0 h-full w-full object-cover" />}
                        {!on && <span className="absolute inset-0 bg-surface/40 transition-colors group-hover:bg-transparent" />}
                        {/* the shot's name only where it fits whole: a cut-off "P." says nothing */}
                        <span className={cx('relative hidden px-0.5 pt-1 @min-[24px]:block', still && '[text-shadow:0_1px_2px_rgba(0,0,0,.9)]')}>{s.id}</span>
                        {v && <span className={cx('absolute bottom-0 left-0 right-0 h-1', v.dot)} />}
                        {e?.note && <span className="absolute right-0.5 top-0.5 h-1.5 w-1.5 rounded-full bg-amber ring-1 ring-black/60" />}
                        {on && <span className="absolute inset-0 ring-2 ring-inset ring-ink" />}
                      </button>
                    );
                  })}
                </div>
              )}
            </div>
            {tracks && <Lanes view={view} edits={edits} heard={heard} music={music} musicH={musicH} pct={pct} onSeek={onSeek} onOpenItem={onOpenItem} />}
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
      {tracks && (
        <p className="border-t border-hairline px-3 py-1 text-[11px] text-ink-faint">
          Click a clip to go to it, double-click to open it.
        </p>
      )}
      {peek && <Peek {...peek} />}
    </div>
  );
}

/** The shot under the pointer, larger, above the strip: its key frame, its place in the film and its line. */
function Peek({ s, x, w }: { s: Shot; x: number; w: number }) {
  const W = 208;
  const still = s.stills[0];
  return (
    <div className="pointer-events-none absolute bottom-full z-40 mb-1.5 rounded-md border border-hairline bg-canvas p-1 shadow-lg"
      style={{ width: W, left: Math.max(0, Math.min(x - W / 2, w - W)) }} aria-hidden>
      {still ? <img src={media(still.url)} alt="" className="aspect-video w-full rounded-sm bg-black object-cover" />
        : <div className="grid aspect-video w-full place-items-center rounded-sm bg-surface text-[11px] text-ink-faint">No key frame</div>}
      <div className="flex items-baseline justify-between gap-2 px-0.5 pt-1 text-[11px]">
        <span className="font-semibold text-ink">{s.id}</span>
        <span className="font-mono text-ink-muted">{clock(s.start)} · {s.dur.toFixed(1)} s</span>
      </div>
      {(s.line.zh || s.line.en) && <div className="truncate px-0.5 pb-0.5 font-display text-[12px] text-ink">{s.line.zh || s.line.en}</div>}
    </div>
  );
}

type Span = { id: string; t0: number; t1: number; fin: number; fout: number };

/** The tracks under the picture: dialogue parts (A1), music cues with their fades (A2), titles (T). */
function Lanes({ view, edits, heard, music, musicH, pct, onSeek, onOpenItem }: {
  view: FilmView; edits: Edits; heard: Record<string, Heard>; music: Span[][]; musicH: number; pct: (x: number) => string;
  onSeek: (t: number) => void; onOpenItem?: (stage: Stage, id: string) => void;
}) {
  const parts = useMemo(() => voiceParts(view), [view]);
  return (
    <>
      <div className="relative h-6 border-b border-hairline">
        {parts.map((p) => {
          const v = p.line ? edits.voice[p.line]?.verdict : undefined;
          return (
            <button key={p.key} type="button" onClick={() => onSeek(p.t)}
              onDoubleClick={p.line && onOpenItem ? () => onOpenItem('voice', p.line!) : undefined}
              title={`${p.line ? `${p.line} · ` : ''}part ${p.id} · ${clock(p.t)} · ${p.dur.toFixed(2)} s`}
              className="absolute top-1 bottom-1 overflow-hidden rounded-[3px] border border-ink-muted/30 bg-ink-muted/15 text-left text-[9px] leading-[14px] text-ink-muted hover:bg-ink-muted/30"
              style={{ left: pct(p.t), width: `calc(${pct(p.dur)} - 1px)` }}>
              <span className="px-0.5">{p.id}</span>
              {v && <span className={cx('absolute bottom-0 left-0 right-0 h-[3px]', VERDICT_STYLE[v].dot)} />}
            </button>
          );
        })}
      </div>
      <div className="relative border-b border-hairline" style={{ height: musicH }}>
        {music.flatMap((lane, row) => lane.map((s) => {
          const w = Math.max(s.t1 - s.t0, 0.001);
          const fi = Math.min(50, (s.fin / w) * 100);
          const fo = Math.min(50, (s.fout / w) * 100);
          const e = edits.cues[s.id];
          const take = heard[s.id];
          return (
            <button key={s.id} type="button" onClick={() => onSeek(s.t0)}
              onDoubleClick={onOpenItem && view.cues.length ? () => onOpenItem('score', s.id) : undefined}
              title={`${s.id} · ${clock(s.t0)}–${clock(s.t1)}${s.fin ? ` · fade in ${s.fin} s` : ''}${s.fout ? ` · fade out ${s.fout} s` : ''} · ${take ? take.name : 'no take'}`}
              className={cx('absolute h-[20px] overflow-hidden rounded-[3px] border text-left text-[9px] font-semibold leading-[18px] text-ink',
                take ? 'border-amber/40' : 'border-dashed border-amber/50')}
              style={{
                left: pct(s.t0), width: `calc(${pct(w)} - 1px)`, top: 2 + row * 22,
                background: `linear-gradient(to right, #B7791F18 0%, #B7791F40 ${fi}%, #B7791F40 ${100 - fo}%, #B7791F18 100%)`,
              }}>
              <span className="px-1">{s.id}</span>
              {e?.verdict && <span className={cx('absolute bottom-0 left-0 right-0 h-[3px]', VERDICT_STYLE[e.verdict].dot)} />}
            </button>
          );
        }))}
      </div>
      <div className="relative h-5">
        {view.titles.map((x, i) => (
          <button key={`${x.t0}-${i}`} type="button" onClick={() => onSeek(x.t0)}
            title={`${x.kind} · ${clock(x.t0)}–${clock(x.t1)}${x.text.length ? ` · ${x.text.join(' / ')}` : ''}`}
            className={cx('absolute top-0.5 bottom-0.5 overflow-hidden whitespace-nowrap rounded-[2px] px-0.5 text-left text-[9px] leading-4',
              x.kind === 'sub' ? 'bg-muted text-ink-muted' : 'bg-lane text-ink')}
            style={{ left: pct(x.t0), width: `calc(${pct(x.t1 - x.t0)} - 1px)` }}>
            {x.text[0] || x.kind}
          </button>
        ))}
      </div>
    </>
  );
}

/** Export: the cut as files for an editor's tools, made here and downloaded. */
function Export({ view, edits, heard }: { view: FilmView; edits: Edits; heard: Record<string, Heard> }) {
  const [open, setOpen] = useState(false);
  const name = `${view.film}_v${view.version}${view.draft && view.editing ? '_draft' : ''}`;
  const save = (ext: string, make: (o: CutOptions) => string, type: string) => {
    const o: CutOptions = { edits, url: (u) => new URL(media(u), location.href).href, cueTake: (c) => heard[c.id] || null };
    const href = URL.createObjectURL(new Blob([make(o)], { type }));
    const a = document.createElement('a');
    a.href = href;
    a.download = `${name}.${ext}`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(href), 1000);
    setOpen(false);
  };
  const item = 'block w-full rounded-md px-2 py-1.5 text-left hover:bg-muted';
  return (
    <span className="relative">
      <button type="button" aria-haspopup="menu" aria-expanded={open} onClick={() => setOpen(!open)}
        className={cx('inline-flex items-center gap-1 rounded px-1.5 py-0.5 hover:bg-muted', open && 'bg-muted text-ink')}>
        <Download size={12} /> Export
      </button>
      {open && (
        <>
          <button type="button" aria-label="Close" tabIndex={-1} className="fixed inset-0 z-30 cursor-default" onClick={() => setOpen(false)} />
          <div role="menu" className="absolute right-0 top-full z-40 mt-1 w-72 rounded-lg border border-hairline bg-surface p-1 text-[12px] text-ink shadow-lg"
            onKeyDown={(e) => e.key === 'Escape' && setOpen(false)}>
            <button type="button" role="menuitem" className={item}
              onClick={() => save('edl', (o) => edl(view, o), 'text/plain')}>
              <span className="font-semibold">Edit decision list (.edl)</span>
              <span className="block text-[11px] text-ink-muted">CMX 3600: the picture cut, one event per shot</span>
            </button>
            <button type="button" role="menuitem" className={item}
              onClick={() => save('otio', (o) => JSON.stringify(otio(view, o), null, 2), 'application/json')}>
              <span className="font-semibold">OpenTimelineIO (.otio)</span>
              <span className="block text-[11px] text-ink-muted">The picture, dialogue and music as tracks, with fades and levels</span>
            </button>
            <p className="px-2 pb-1 pt-1.5 text-[11px] text-ink-faint">
              Each clip is named as in the version (P01.mp4) and linked to its address on this site.
            </p>
          </div>
        </>
      )}
    </span>
  );
}
