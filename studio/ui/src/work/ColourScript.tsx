// The colour script: the film as a strip of colour, one band per shot (as wide as the shot is long), each the average
// colour of its key frame with the shot's grade applied, so a drift in palette or light from shot to shot shows at a
// glance. Click a band for its shot. It reads the key frames only when opened. The grades download as a .ccc file.
import { Download, Palette } from 'lucide-react';
import { useEffect, useState } from 'react';
import { media } from '../api';
import { applyCdl, isIdentity, toCcc } from '../cdl';
import type { Cdl, Edits, FilmView } from '../types';
import { clock, cx } from '../util';
import { gradeOf, pixels } from './Grade';

type RGB = [number, number, number];
const lin = (c: number) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
const srgb = (c: number) => Math.round(255 * (c <= 0.0031308 ? 12.92 * c : 1.055 * c ** (1 / 2.4) - 0.055));

/** The average colour of an image's pixels, averaged in linear light (as the eye mixes them), as sRGB. */
export function averageColour(data: Uint8ClampedArray): RGB {
  const sum = [0, 0, 0];
  let n = 0;
  for (let i = 0; i < data.length; i += 4) {
    if (data[i + 3] < 8) continue;
    for (let k = 0; k < 3; k++) sum[k] += lin(data[i + k] / 255);
    n++;
  }
  return n ? (sum.map((s) => srgb(s / n)) as RGB) : [0, 0, 0];
}

function colourOf(d: ImageData, g: Cdl | undefined): RGB {
  const px = new Uint8ClampedArray(d.data);
  if (g) applyCdl(px, g);
  return averageColour(px);
}

export function ColourScript({ view, edits, onShot }: { view: FilmView; edits: Edits; onShot: (id: string) => void }) {
  const [open, setOpen] = useState(false);
  const [colours, setColours] = useState<Record<string, ImageData | 'failed'>>({});
  const grades = view.shots.map((s) => [s.id, gradeOf(edits, s)] as const).filter((x): x is [string, Cdl] => !!x[1] && !isIdentity(x[1]));
  const shots = view.shots.filter((s) => s.dur > 0);
  const D = Math.max(view.duration, ...shots.map((s) => s.start + s.dur), 0.001);
  useEffect(() => {
    if (!open) return;
    let alive = true;
    const todo = shots.filter((s) => s.stills[0] && !colours[s.id]);
    let next = 0;
    const work = async () => {
      while (alive && next < todo.length) {
        const s = todo[next++];
        const c = (await pixels(media(s.stills[0].url), 32, 18)) ?? ('failed' as const);
        if (alive) setColours((x) => ({ ...x, [s.id]: c }));
      }
    };
    for (let i = 0; i < 6; i++) void work();
    return () => {
      alive = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, view.version]);
  const failed = Object.values(colours).filter((c) => c === 'failed').length;
  const pending = open ? shots.filter((s) => s.stills[0] && !colours[s.id]).length : 0;
  return (
    <div className="rounded-lg border border-hairline bg-surface p-3">
      <button type="button" aria-expanded={open} onClick={() => setOpen(!open)} className="flex w-full items-center gap-2 text-left">
        <Palette size={14} className="text-ink-muted" />
        <span className="text-[13px] font-semibold">Colour script</span>
        <span className="text-[12px] text-ink-muted">each shot's key frame as one colour, across the film</span>
        <span className="ml-auto text-[11px] text-ink-faint">{open ? 'Hide' : 'Show'}</span>
      </button>
      {grades.length > 0 && (
        <div className="mt-2 flex items-center gap-2 text-[11px] text-ink-muted">
          {grades.length} shot{grades.length === 1 ? '' : 's'} graded
          <button type="button" title="The shots' grades as an ASC CDL collection, which colour tools import"
            onClick={() => {
              const a = document.createElement('a');
              a.href = URL.createObjectURL(new Blob([toCcc(grades)], { type: 'application/xml' }));
              a.download = `${view.film}-v${view.version}-grades.ccc`;
              a.click();
              setTimeout(() => URL.revokeObjectURL(a.href), 1000);
            }}
            className="inline-flex items-center gap-1 rounded-md border border-hairline bg-surface px-2 py-0.5 font-semibold hover:bg-muted">
            <Download size={11} /> Grades (.ccc)
          </button>
        </div>
      )}
      {open && (
        <div className="mt-3 space-y-1.5">
          <div className="relative h-12 overflow-hidden rounded-md border border-hairline bg-canvas">
            {shots.map((s) => {
              const c = colours[s.id];
              const fill = c && c !== 'failed' ? `rgb(${colourOf(c, gradeOf(edits, s)).join(',')})` : undefined;
              return (
                <button key={s.id} type="button" onClick={() => onShot(s.id)} title={`${s.id} · ${clock(s.start)}`} aria-label={`Shot ${s.id}`}
                  className={cx('absolute inset-y-0 border-r border-black/5 hover:outline hover:outline-2 hover:-outline-offset-2 hover:outline-ink',
                    !fill && 'bg-[repeating-linear-gradient(45deg,transparent_0_4px,rgba(0,0,0,.06)_4px_8px)]')}
                  style={{ left: `${(s.start / D) * 100}%`, width: `${(s.dur / D) * 100}%`, background: fill }} />
              );
            })}
          </div>
          <div className="relative h-4">
            {view.acts.map((a) => (
              <span key={a.id} className="absolute truncate border-l border-hairline pl-1 text-[11px] text-ink-faint"
                style={{ left: `${(a.start / D) * 100}%`, width: `${((a.end - a.start) / D) * 100}%` }}>
                {a.zh || a.en}
              </span>
            ))}
          </div>
          <p className="text-[11px] text-ink-faint">
            {pending ? `Reading ${pending} key frames… ` : ''}
            Striped bands have no key frame (titles, cards).
            {failed ? ` ${failed} frames could not be read here: the bucket must let this site read them (scripts/setup_site.sh sets that).` : ''}
          </p>
        </div>
      )}
    </div>
  );
}
