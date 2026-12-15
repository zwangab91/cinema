// ASC CDL (Color Decision List, v1.2): the grade every colour tool exchanges. Per channel, out = clamp(in * slope + offset)
// ^ power; then saturation about Rec. 709 luma. Applied here to the picture's encoded values (0–1), as studio/edit.py
// applies it when the film is rebuilt, so the preview and the render agree.
import type { Cdl } from './types';

export const IDENTITY: Cdl = { slope: [1, 1, 1], offset: [0, 0, 0], power: [1, 1, 1], sat: 1 };
const LUMA = [0.2126, 0.7152, 0.0722];
const clamp01 = (x: number) => (x < 0 ? 0 : x > 1 ? 1 : x);
const r4 = (x: number) => Math.round(x * 1e4) / 1e4;

export function isIdentity(g: Cdl | undefined): boolean {
  if (!g) return true;
  return [0, 1, 2].every((c) => Math.abs(g.slope[c] - 1) < 1e-4 && Math.abs(g.offset[c]) < 1e-4 && Math.abs(g.power[c] - 1) < 1e-4)
    && Math.abs(g.sat - 1) < 1e-4;
}

/** The grade rounded as a CDL file writes it (4 decimals), or undefined for none. */
export function tidy(g: Cdl): Cdl | undefined {
  const t: Cdl = { slope: g.slope.map(r4) as Cdl['slope'], offset: g.offset.map(r4) as Cdl['offset'], power: g.power.map(r4) as Cdl['power'], sat: r4(g.sat) };
  return isIdentity(t) ? undefined : t;
}

/** One 8-bit value per channel through slope, offset and power: three 256-entry tables. */
export function luts(g: Cdl): Float32Array[] {
  return [0, 1, 2].map((c) => {
    const t = new Float32Array(256);
    for (let i = 0; i < 256; i++) t[i] = clamp01(i / 255 * g.slope[c] + g.offset[c]) ** g.power[c];
    return t;
  });
}

/** The grade applied to RGBA pixels in place. */
export function applyCdl(px: Uint8ClampedArray, g: Cdl): void {
  if (isIdentity(g)) return;
  const [lr, lg, lb] = luts(g);
  const s = g.sat;
  for (let i = 0; i < px.length; i += 4) {
    let r = lr[px[i]], gg = lg[px[i + 1]], b = lb[px[i + 2]];
    if (s !== 1) {
      const y = LUMA[0] * r + LUMA[1] * gg + LUMA[2] * b;
      r = y + s * (r - y);
      gg = y + s * (gg - y);
      b = y + s * (b - y);
    }
    px[i] = Math.round(clamp01(r) * 255);
    px[i + 1] = Math.round(clamp01(gg) * 255);
    px[i + 2] = Math.round(clamp01(b) * 255);
  }
}

// The sliders: a plain-language face on the CDL. Exposure (stops), warmth and tint move the slopes; midtones the power;
// blacks the offset; saturation is the CDL's own. From a CDL with per-channel power or offset, the sliders show the mean.
export interface Simple { exposure: number; warmth: number; tint: number; midtones: number; blacks: number; sat: number }

export function toSimple(g: Cdl = IDENTITY): Simple {
  const [r, gr, b] = g.slope;
  const e = Math.log2(Math.max((r + b) / 2, 1e-4));
  const k = 2 ** e;
  const mean = (v: number[]) => (v[0] + v[1] + v[2]) / 3;
  return { exposure: e, warmth: (r - b) / (r + b || 1) * 10, tint: (gr / k - 1) * 10, midtones: -Math.log2(Math.max(mean(g.power), 1e-4)) * 2,
    blacks: mean(g.offset), sat: g.sat };
}

export function fromSimple(s: Simple): Cdl {
  const k = 2 ** s.exposure;
  const w = s.warmth / 10;
  const p = 2 ** (-s.midtones / 2);
  return { slope: [k * (1 + w), k * (1 + s.tint / 10), k * (1 - w)], offset: [s.blacks, s.blacks, s.blacks], power: [p, p, p], sat: s.sat };
}

/** Slopes that bring a frame's average colour to another's: the quick match a colourist starts a scene from. */
export function matchSlopes(from: [number, number, number], to: [number, number, number], g: Cdl = IDENTITY): Cdl {
  const slope = [0, 1, 2].map((c) => Math.min(2, Math.max(0.5, to[c] / Math.max(from[c], 0.02)))) as Cdl['slope'];
  return { ...g, slope };
}

/** The shots' grades as a ColorCorrectionCollection (.ccc), the file colour tools import, one correction per shot. */
export function toCcc(grades: [string, Cdl][]): string {
  const f = (v: number[]) => v.map((x) => x.toFixed(4)).join(' ');
  const esc = (s: string) => s.replace(/[<>&"]/g, (c) => ({ '<': '&lt;', '>': '&gt;', '&': '&amp;', '"': '&quot;' })[c]!);
  return `<?xml version="1.0" encoding="UTF-8"?>\n<ColorCorrectionCollection xmlns="urn:ASC:CDL:v1.2">\n${grades.map(([id, g]) => `  <ColorCorrection id="${esc(id)}">
    <SOPNode>
      <Slope>${f(g.slope)}</Slope>
      <Offset>${f(g.offset)}</Offset>
      <Power>${f(g.power)}</Power>
    </SOPNode>
    <SatNode>
      <Saturation>${g.sat.toFixed(4)}</Saturation>
    </SatNode>
  </ColorCorrection>`).join('\n')}\n</ColorCorrectionCollection>\n`;
}
