// The cut as data and as files: the dialogue parts and the score's cues in film time, and the two files an editor's
// tools read, made in the page: an edit decision list (CMX 3600, one picture event per shot) and an OpenTimelineIO
// timeline (the picture, the dialogue and the music as tracks), both at the film's frame rate. No imports but types,
// so a plain node script can test it.
import type { Cue, Edits, FilmView } from '../types';

export interface Part { key: string; url: string; t: number; dur: number; id: string; line: string | null; shot: string | null }

/** The voice parts of the cut, in time: from the lines when the view has them, else from the shots. */
export function voiceParts(view: FilmView): Part[] {
  const seen = new Set<string>();
  const out: Part[] = [];
  const add = (x: Part) => {
    if (seen.has(x.key)) return;
    seen.add(x.key);
    out.push(x);
  };
  if (view.voice.length) {
    for (const l of view.voice)
      for (const x of l.parts) add({ key: x.key, url: x.url, t: x.t, dur: x.dur, id: x.id, line: l.id, shot: x.shot });
  } else {
    for (const s of view.shots) for (const v of s.voice) add({ key: v.key, url: v.url, t: v.t, dur: v.dur, id: v.id, line: null, shot: s.id });
  }
  return out.sort((a, b) => a.t - b.t);
}

/** Items laid on as few lanes as they need, none overlapping another on its lane (in order of start). */
export function lanes<T>(items: T[], start: (x: T) => number, end: (x: T) => number): T[][] {
  const out: { end: number; items: T[] }[] = [];
  for (const x of items.slice().sort((a, b) => start(a) - start(b))) {
    const lane = out.find((l) => l.end <= start(x) + 1e-6);
    if (lane) {
      lane.items.push(x);
      lane.end = end(x);
    } else out.push({ end: end(x), items: [x] });
  }
  return out.map((l) => l.items);
}

/** A cue's level at film time x: its fades (linear) times its gain, at most full level (as a browser can play it). */
export function level(x: number, c: Pick<Cue, 't0' | 't1' | 'fin' | 'fout'>, gainDb: number): number {
  if (x < c.t0 || x >= c.t1) return 0;
  const fin = c.fin > 0 ? Math.min(1, (x - c.t0) / c.fin) : 1;
  const fout = c.fout > 0 ? Math.min(1, (c.t1 - x) / c.fout) : 1;
  return Math.max(0, Math.min(1, Math.min(fin, fout) * 10 ** (gainDb / 20)));
}

// ---------------------------------------------------------------- the files
export interface CutOptions {
  edits?: Edits; // the notes on screen (the draft's), for verdicts and levels; the version's own by default
  url?: (u: string) => string; // a media url as the file should name it (the page makes it absolute)
  cueTake?: (c: Cue) => { url: string; name: string } | null; // the take each cue plays (default: its chosen take)
}

const base = (k: string) => k.split('/').pop() || k;
const framesOf = (t: number, fps: number) => Math.round(t * fps);

/** HH:MM:SS:FF, non-drop (a frame rate like 23.976 counts on 24). */
export function tc(f: number, fps: number): string {
  const r = Math.max(1, Math.round(fps));
  const two = (n: number) => String(n).padStart(2, '0');
  const s = Math.floor(f / r);
  return `${two(Math.floor(s / 3600))}:${two(Math.floor(s / 60) % 60)}:${two(s % 60)}:${two(f % r)}`;
}

/** The shots on the record side, in frames: each starts where the one before ends when they meet. */
function shotFrames(view: FilmView) {
  const fps = view.fps;
  let end = -1;
  return view.shots.map((s) => {
    let i = framesOf(s.start, fps);
    if (end >= 0 && Math.abs(i - end) <= 1) i = end;
    end = Math.max(i + 1, framesOf(s.start + s.dur, fps));
    return { s, i, o: end };
  });
}

const defaultCueTake = (c: Cue) => {
  const t = c.takes.find((x) => x.chosen) || c.takes[0];
  return t ? { url: t.url, name: t.take || base(t.key) } : null;
};

/** The picture cut as a CMX 3600 edit decision list: one event per shot (reel and source named for the shot, its clip
 *  from its first frame, or its key frame where it has no clip), record times from 00:00:00:00. */
export function edl(view: FilmView, o: CutOptions = {}): string {
  const fps = view.fps;
  const url = o.url || ((u: string) => u);
  const reel = (id: string) => (id.toUpperCase().replace(/[^A-Z0-9_]/g, '_').slice(0, 8) || 'AX').padEnd(8);
  const title = `${view.film} v${view.version}`.replace(/[\r\n]/g, ' ').slice(0, 70);
  const out = [`TITLE: ${title}`, 'FCM: NON-DROP FRAME', ''];
  const shots = shotFrames(view);
  shots.forEach(({ s, i, o: e }, n) => {
    const d = e - i;
    const media = s.clip || s.stills[0];
    out.push(`${String(n + 1).padStart(3, '0')}  ${reel(s.id)} V     C        ${tc(0, fps)} ${tc(d, fps)} ${tc(i, fps)} ${tc(e, fps)}`);
    out.push(`* FROM CLIP NAME: ${media ? base(media.key) : s.id}`);
    if (media) out.push(`* FROM CLIP: ${url(media.url)}`); // the media itself (Avid's comment, read by OTIO's adapter)
    if (!s.clip && media) out.push('* COMMENT: KEY FRAME HELD (NO CLIP)');
    if (s.transition && s.transition !== 'cut') out.push(`* COMMENT: TRANSITION IN: ${s.transition.toUpperCase()}`);
    out.push('');
  });
  const end = shots.length ? shots[shots.length - 1].o : 0;
  const total = framesOf(view.duration, fps);
  if (total > end) out.push(`* COMMENT: ${tc(end, fps)} TO ${tc(total, fps)} HAS NO SHOT (END TITLES)`, '');
  return out.join('\r\n');
}

// OpenTimelineIO's JSON (the schema names and fields of OTIO 0.15+)
const RT = (value: number, rate: number) => ({ OTIO_SCHEMA: 'RationalTime.1', rate, value });
const TR = (start: number, dur: number, rate: number) => ({ OTIO_SCHEMA: 'TimeRange.1', duration: RT(dur, rate), start_time: RT(start, rate) });
const item = { effects: [], markers: [], enabled: true };
const reference = (target: string | null) => target
  ? { OTIO_SCHEMA: 'ExternalReference.1', metadata: {}, name: '', available_range: null, available_image_bounds: null, target_url: target }
  : { OTIO_SCHEMA: 'MissingReference.1', metadata: {}, name: '', available_range: null, available_image_bounds: null };
const clip = (name: string, target: string | null, dur: number, rate: number, studio: Record<string, unknown>) => ({
  OTIO_SCHEMA: 'Clip.2', metadata: { studio }, name, source_range: TR(0, dur, rate), ...item,
  media_references: { DEFAULT_MEDIA: reference(target) }, active_media_reference_key: 'DEFAULT_MEDIA',
});
const gap = (dur: number, rate: number) => ({ OTIO_SCHEMA: 'Gap.1', metadata: {}, name: '', source_range: TR(0, dur, rate), ...item });

type Placed = { i: number; o: number; make: (dur: number) => object };

/** A track of clips at their record frames, with gaps between them and to the end of the film. */
function track(name: string, kind: 'Video' | 'Audio', placed: Placed[], total: number, rate: number) {
  const children: object[] = [];
  let at = 0;
  for (const p of placed) {
    if (p.i > at) children.push(gap(p.i - at, rate));
    children.push(p.make(p.o - p.i));
    at = p.o;
  }
  if (total > at) children.push(gap(total - at, rate));
  return { OTIO_SCHEMA: 'Track.1', metadata: {}, name, source_range: null, ...item, children, kind };
}

/** The cut as an OpenTimelineIO timeline: the shots (V1), the dialogue parts (A1) and the music cues (A2, and A3 where
 *  cues overlap), gaps between them, each track as long as the film. Fades and levels are in each clip's metadata. */
export function otio(view: FilmView, o: CutOptions = {}): object {
  const rate = view.fps;
  const url = o.url || ((u: string) => u);
  const edits = o.edits || view.edits;
  const shots = shotFrames(view);
  const total = Math.max(framesOf(view.duration, rate), ...shots.map((x) => x.o));
  const pictures: Placed[] = shots.map(({ s, i, o: e }) => {
    const media = s.clip || s.stills[0];
    const v = edits.shots[s.id]?.verdict;
    return {
      i, o: e,
      make: (d) => clip(s.id, media ? url(media.url) : null, d, rate, {
        shot: s.id, act: s.act, transition: s.transition || 'cut', media: s.clip ? 'clip' : media ? 'key frame' : 'none',
        ...(v ? { verdict: v } : {}), ...(s.line.zh || s.line.en ? { line: s.line.zh || s.line.en } : {}),
      }),
    };
  });
  const said = lanes(voiceParts(view), (p) => p.t, (p) => p.t + p.dur).map((lane) =>
    lane.map((p): Placed => {
      const i = framesOf(p.t, rate);
      return { i, o: Math.max(i + 1, framesOf(p.t + p.dur, rate)), make: (d) => clip(p.id, url(p.url), d, rate, { part: p.id, line: p.line, shot: p.shot }) };
    }));
  const take = o.cueTake || defaultCueTake;
  const spans = view.cues.length ? view.cues : view.music.map((m) => ({ ...m, fin: 0, fout: 0, gain: 0, takes: [] } as unknown as Cue));
  const score = lanes(spans, (c) => c.t0, (c) => c.t1).map((lane) =>
    lane.map((c): Placed => {
      const t = take(c);
      const gain = edits.cues[c.id]?.gain ?? c.gain;
      const i = framesOf(c.t0, rate);
      return {
        i, o: Math.max(i + 1, framesOf(c.t1, rate)),
        make: (d) => clip(c.id, t ? url(t.url) : null, d, rate, { cue: c.id, take: t?.name ?? null, fade_in: c.fin, fade_out: c.fout, gain_db: gain }),
      };
    }));
  const tracks = [
    track('V1 Picture', 'Video', pictures, total, rate),
    ...said.map((l, n) => track(`A${n + 1} Dialogue`, 'Audio', l, total, rate)),
    ...score.map((l, n) => track(`A${said.length + n + 1} Music`, 'Audio', l, total, rate)),
  ];
  return {
    OTIO_SCHEMA: 'Timeline.1',
    metadata: { studio: { film: `${view.area}/${view.film}`, version: view.version, fps: view.fps, size: view.size } },
    name: `${view.film} v${view.version}`,
    global_start_time: RT(0, rate),
    tracks: { OTIO_SCHEMA: 'Stack.1', metadata: {}, name: 'tracks', source_range: null, ...item, children: tracks },
  };
}
