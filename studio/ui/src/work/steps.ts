// The pipeline's six steps as the rail and each step's head name them: number, name, what it holds, and its count
// (Paperwing's "Stage 03 · 41/49"). No page is imported here, so the pages can use it too.
import type { Edits, FilmView } from '../types';
import { clock } from '../util';
import type { StepId } from './files';

export interface StepMeta {
  id: StepId;
  n: string;
  label: string;
  sub: string;
  blurb: string;
  /** the count on the rail and in the head, and whether the step is done for this version */
  count: (view: FilmView, edits: Edits) => { text: string; done: boolean } | null;
}

const of = (n: number, all: number, what: string) => ({ text: `${n}/${all} ${what}`, done: all > 0 && n === all });

export const STEPS: StepMeta[] = [
  {
    id: 'story', n: '01', label: 'Story', sub: 'Poem · Shot list · Screenplay',
    blurb: 'The poem, cut into shots. Each shot gives the next steps its picture text (03 Key frames), its motion text and '
      + 'camera (04 Clips) and its line (05 Sound).',
    count: (v) => (v.shots.length ? { text: `${v.shots.length} shots · ${v.acts.length} acts`, done: true } : null),
  },
  {
    id: 'cast', n: '02', label: 'Cast & Look', sub: 'Character sheets · The look',
    blurb: 'A reference sheet for each character, sent with every key frame they are in so the face and costume stay the '
      + 'same; and the texts every key-frame and clip prompt is wrapped in.',
    count: (v) => (v.cast.length ? of(v.cast.filter((c) => c.sheet).length, v.cast.length, 'sheets') : null),
  },
  {
    id: 'frames', n: '03', label: 'Key frames', sub: 'One picture per shot',
    blurb: 'Each shot’s picture text, wrapped in the look, with the sheets of the characters in it, sent to an image model.',
    count: (v) => (v.shots.length ? of(v.shots.filter((s) => s.stills.length).length, v.shots.length, 'frames') : null),
  },
  {
    id: 'clips', n: '04', label: 'Clips', sub: 'The key frame, set in motion',
    blurb: 'Each key frame, with the shot’s motion text and camera, sent to a video model for a clip as long as the shot.',
    count: (v) => (v.shots.length ? of(v.shots.filter((s) => s.clip).length, v.shots.length, 'clips') : null),
  },
  {
    id: 'sound', n: '05', label: 'Sound', sub: 'Voice · Music · Subtitles',
    blurb: 'Each line read by a speech model and checked by ear; each cue made by a music model and ranked against its '
      + 'prompt. The lines set how long each shot runs.',
    count: (v) => {
      if (!v.voice.length && !v.cues.length) return null;
      const lines = v.voice.filter((l) => l.parts.length || l.takes.some((t) => t.chosen)).length;
      return {
        text: [v.voice.length ? `${lines}/${v.voice.length} lines` : '', v.cues.length ? `${v.cues.length} cue${v.cues.length === 1 ? '' : 's'}` : ''].filter(Boolean).join(' · '),
        done: v.voice.length > 0 && lines === v.voice.length,
      };
    },
  },
  {
    id: 'screening', n: '06', label: 'Watch', sub: 'The film · Scene reel',
    blurb: 'The cut, mixed and rendered: watch it frame by frame, or every shot at once in the scene reel.',
    count: (v) => (v.renders.some((r) => r.kind === 'video')
      ? { text: `Playable · ${clock(v.duration).replace(/\.\d$/, '')}`, done: true }
      : { text: 'No render yet', done: false }),
  },
];

export const stepMeta = (id: StepId) => STEPS.find((s) => s.id === id)!;
