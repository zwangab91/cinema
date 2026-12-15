// Loudness as delivery specs measure it: ITU-R BS.1770-4 integrated loudness (K-weighted, 400 ms blocks every 100 ms,
// gated at -70 LUFS and 10 LU under the mean), EBU Tech 3342 loudness range (3 s windows, gated at -70 LUFS and 20 LU
// under the mean, the spread from the 10th to the 95th percentile) and the highest sample. Pure functions: the page
// decodes the render's sound and passes the channels here.

export interface Loudness {
  integrated: number | null; // LUFS
  range: number | null; // LU
  peak: number | null; // dBFS, the highest sample as decoded (not true peak)
  shortTermMax: number | null; // LUFS, the loudest 3 s
  seconds: number;
}

/** A biquad's coefficients (b0 b1 b2 a1 a2, a0 = 1). */
type Biquad = [number, number, number, number, number];

/** The two K-weighting stages for a sample rate, as libebur128 derives them from the standard's 48 kHz filters. */
export function kWeighting(fs: number): [Biquad, Biquad] {
  let f0 = 1681.974450955533;
  const G = 3.999843853973347;
  let Q = 0.7071752369554196;
  let K = Math.tan((Math.PI * f0) / fs);
  const Vh = 10 ** (G / 20);
  const Vb = Vh ** 0.4996667741545416;
  let a0 = 1 + K / Q + K * K;
  const shelf: Biquad = [
    (Vh + (Vb * K) / Q + K * K) / a0,
    (2 * (K * K - Vh)) / a0,
    (Vh - (Vb * K) / Q + K * K) / a0,
    (2 * (K * K - 1)) / a0,
    (1 - K / Q + K * K) / a0,
  ];
  f0 = 38.13547087602444;
  Q = 0.5003270373238773;
  K = Math.tan((Math.PI * f0) / fs);
  a0 = 1 + K / Q + K * K;
  const highpass: Biquad = [1, -2, 1, (2 * (K * K - 1)) / a0, (1 - K / Q + K * K) / a0];
  return [shelf, highpass];
}

/** Mean square of the K-weighted signal in each 100 ms step (the sub-blocks every gate is built from). */
function stepEnergies(x: Float32Array, fs: number): Float64Array {
  const [s, h] = kWeighting(fs);
  const step = Math.round(fs / 10);
  const n = Math.floor(x.length / step);
  const out = new Float64Array(n);
  let x1 = 0, x2 = 0, y1 = 0, y2 = 0; // shelf state
  let u1 = 0, u2 = 0, z1 = 0, z2 = 0; // high-pass state
  for (let k = 0; k < n; k++) {
    let sum = 0;
    for (let i = k * step, end = i + step; i < end; i++) {
      const v = x[i];
      const y = s[0] * v + s[1] * x1 + s[2] * x2 - s[3] * y1 - s[4] * y2;
      x2 = x1; x1 = v; y2 = y1; y1 = y;
      const z = h[0] * y + h[1] * u1 + h[2] * u2 - h[3] * z1 - h[4] * z2;
      u2 = u1; u1 = y; z2 = z1; z1 = z;
      sum += z * z;
    }
    out[k] = sum / step;
  }
  return out;
}

const lufs = (e: number) => (e > 0 ? -0.691 + 10 * Math.log10(e) : -Infinity);

/** Block energies (summed over channels) of `len` steps, every step. */
function blocks(steps: Float64Array[], len: number): number[] {
  const n = Math.min(...steps.map((s) => s.length));
  const out: number[] = [];
  for (let k = 0; k + len <= n; k++) {
    let e = 0;
    for (const s of steps) {
      let m = 0;
      for (let i = k; i < k + len; i++) m += s[i];
      e += m / len;
    }
    out.push(e);
  }
  return out;
}

function percentile(sorted: number[], p: number): number {
  const i = (sorted.length - 1) * p;
  const lo = Math.floor(i), hi = Math.ceil(i);
  return sorted[lo] + (sorted[hi] - sorted[lo]) * (i - lo);
}

/** Measure decoded channels (front left/right weigh 1; a mono file is one channel). */
export function measure(channels: Float32Array[], fs: number): Loudness {
  const seconds = channels.length ? channels[0].length / fs : 0;
  let peak = 0;
  for (const c of channels) for (let i = 0; i < c.length; i++) { const a = Math.abs(c[i]); if (a > peak) peak = a; }
  const steps = channels.map((c) => stepEnergies(c, fs));
  // integrated: 400 ms blocks (4 steps), absolute then relative gate
  const b = blocks(steps, 4).filter((e) => lufs(e) > -70);
  let integrated: number | null = null;
  if (b.length) {
    const rel = lufs(b.reduce((a, e) => a + e, 0) / b.length) - 10;
    const g = b.filter((e) => lufs(e) > rel);
    if (g.length) integrated = lufs(g.reduce((a, e) => a + e, 0) / g.length);
  }
  // range: 3 s windows (30 steps)
  const st = blocks(steps, 30);
  const stAbs = st.filter((e) => lufs(e) > -70);
  let range: number | null = null;
  if (stAbs.length) {
    const rel = lufs(stAbs.reduce((a, e) => a + e, 0) / stAbs.length) - 20;
    const l = stAbs.map(lufs).filter((v) => v > rel).sort((x, y) => x - y);
    if (l.length) range = percentile(l, 0.95) - percentile(l, 0.1);
  }
  const shortTermMax = st.length ? Math.max(...st.map(lufs)) : null;
  return {
    integrated,
    range,
    peak: peak > 0 ? 20 * Math.log10(peak) : null,
    shortTermMax: shortTermMax != null && isFinite(shortTermMax) ? shortTermMax : null,
    seconds,
  };
}

/** Delivery targets: integrated loudness (with its tolerance) and the highest peak allowed. */
export interface Spec {
  id: string;
  name: string;
  target: number;
  tolerance: number;
  maxPeak: number;
  note?: string;
}

export const SPECS: Spec[] = [
  { id: 'web', name: 'Web and streaming', target: -16, tolerance: 1, maxPeak: -1, note: 'the common target for online video' },
  { id: 'ebu', name: 'Broadcast (EBU R128)', target: -23, tolerance: 0.5, maxPeak: -1 },
  {
    id: 'netflix', name: 'Netflix', target: -27, tolerance: 2, maxPeak: -2,
    note: 'Netflix measures the dialogue only (dialogue-gated); this is the whole programme, so it is a guide',
  },
];

export function verdict(l: Loudness, s: Spec): { loud: boolean | null; peak: boolean | null } {
  return {
    loud: l.integrated == null ? null : Math.abs(l.integrated - s.target) <= s.tolerance,
    peak: l.peak == null ? null : l.peak <= s.maxPeak,
  };
}
