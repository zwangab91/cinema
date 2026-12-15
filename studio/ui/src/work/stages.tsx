// The Workspace's rail, as data: a studio's departments in the order work flows through them, each with its pages.
// An entry with page null is not shown yet; a new tool is a new entry here and a page of its own under src/work/.
// (To come: 'script' Script & Breakdown, 'animatic' Animatic, 'tracker' Shot Tracker, 'editorial' multi-track
// Editorial, 'color' Color, 'qc' QC & Deliverables, 'budget' Budget.)
import {
  Clapperboard, FileText, Film, LayoutGrid, ListChecks, ListVideo, Mic, Music2, Users,
} from 'lucide-react';
import type { ComponentType } from 'react';
import type { LucideIcon } from 'lucide-react';
import type { Edits, FilmView } from '../types';
import type { Stage } from '../util';
import { countPicks } from '../util';
import { Animation } from './Animation';
import { Assets } from './Assets';
import { Dialogue, lineToFix } from './Dialogue';
import { Frames } from './Frames';
import { Music } from './Music';
import { Records } from './Records';
import { RenderQueue } from './RenderQueue';
import { Scenes } from './Scenes';
import { Screening } from './Screening';
import type { StageProps } from './stage';

export type StageGroup = 'Pre-production' | 'Production' | 'Post' | 'Delivery';
export const GROUPS: StageGroup[] = ['Pre-production', 'Production', 'Post', 'Delivery'];

export interface StageEntry {
  id: Stage;
  group: StageGroup;
  label: string;
  short?: string; // on the narrow screens' tab row
  hint: string;
  icon: LucideIcon;
  metric: (view: FilmView, edits: Edits) => string | null;
  page: ComponentType<StageProps> | null;
}

const plural = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;
const fixes = (e: Record<string, { verdict?: string }>) => Object.values(e).filter((x) => x.verdict === 'fix' || x.verdict === 'retake').length;
const queued = (edits: Edits, kinds: string[]) => edits.asks.filter((a) => !a.done && kinds.includes(a.kind)).length;
const withAsks = (s: string, n: number) => (n ? `${s} · ${n} asked` : s);

export const STAGES: StageEntry[] = [
  {
    id: 'cast', group: 'Pre-production', label: 'Assets: Cast & Look', short: 'Cast & Look', icon: Users,
    hint: "Each character's reference sheet, every key frame that used it, and the film's look",
    metric: (v, e) => (v.cast.length ? withAsks(`${v.cast.filter((c) => c.sheet).length}/${v.cast.length} sheets`, queued(e, ['sheet'])) : null),
    page: Assets,
  },
  {
    id: 'frames', group: 'Pre-production', label: 'Storyboard: Key frames', short: 'Key frames', icon: LayoutGrid,
    hint: 'Every key frame as one contact sheet, to compare the look across shots',
    metric: (v, e) => {
      const n = v.shots.reduce((k, s) => k + s.stills.length, 0);
      const bare = v.shots.filter((s) => !s.stills.length).length;
      return withAsks(bare ? `${n} frames · ${bare} shots bare` : `${n} frames`, queued(e, ['image']));
    },
    page: (p) => <Frames view={p.view} edits={p.edits} onOpenShot={p.openShot} />,
  },
  {
    id: 'clips', group: 'Production', label: 'Animation', icon: Film,
    hint: "Every shot's clip as a grid",
    metric: (v, e) => withAsks(`${v.shots.filter((s) => s.clip).length}/${v.shots.length} clips`, queued(e, ['video'])),
    page: Animation,
  },
  {
    id: 'screening', group: 'Post', label: 'Dailies: Screening Room', short: 'Screening', icon: Clapperboard,
    hint: 'The cut, frame by frame, with notes and marks on single frames',
    metric: (v) => {
      const n = v.renders.filter((r) => r.kind === 'video').length;
      return n ? plural(n, 'render') : 'no render';
    },
    page: (p) => (
      <Screening view={p.view} edits={p.edits} editable={p.editable} update={p.update} startAt={p.t} onOpenShot={p.openShot}
        onTime={p.onTime} />
    ),
  },
  {
    id: 'scenes', group: 'Post', label: 'Editorial: Scenes', short: 'Scenes', icon: ListVideo,
    hint: 'The acts and their shots, with lines, captions and notes',
    metric: (v, e) => {
      const f = fixes(e.shots);
      return `${plural(v.acts.length, 'act')} · ${v.shots.length} shots${f ? ` · ${f} to fix` : ''}`;
    },
    page: (p) => <Scenes view={p.view} edits={p.edits} editable={p.editable} update={p.update} onOpenShot={p.openShot} onFilmAt={p.filmAt} />,
  },
  {
    id: 'voice', group: 'Post', label: 'Dialogue & ADR', short: 'Dialogue', icon: Mic,
    hint: 'Every spoken line, its takes from every voice model, and retakes',
    metric: (v, e) => {
      if (!v.voice.length) return null;
      const f = v.voice.filter((l) => lineToFix(l, e.voice[l.id])).length;
      return withAsks(`${plural(v.voice.length, 'line')}${f ? ` · ${f} to fix` : ''}`, queued(e, ['speech']));
    },
    page: Dialogue,
  },
  {
    id: 'score', group: 'Post', label: 'Music & Mix', short: 'Music', icon: Music2,
    hint: "The score's cues on the cut, their takes and ratings, levels, and an audition with picture",
    metric: (v, e) => {
      const n = v.cues.length || v.music.length;
      return n ? withAsks(plural(n, 'cue'), queued(e, ['music'])) : null;
    },
    page: Music,
  },
  {
    id: 'runs', group: 'Delivery', label: 'Render Queue', short: 'Queue', icon: ListChecks,
    hint: 'The retake requests and picks as jobs, their estimate, and how to run them',
    metric: (_v, e) => {
      const n = e.asks.filter((a) => !a.done).length;
      const p = countPicks(e);
      return n || p ? `${plural(n, 'job')} · ${plural(p, 'pick')}` : 'empty';
    },
    page: RenderQueue,
  },
  {
    id: 'records', group: 'Delivery', label: 'Records', icon: FileText,
    hint: "The version's records as text, its note pictures and its renders",
    metric: (v) => plural(v.records.length, 'record'),
    page: (p) => <Records view={p.view} />,
  },
];

/** The entries shown, in rail order, each with its number ("01"). */
export function shownStages(): (StageEntry & { num: string })[] {
  return STAGES.filter((s) => s.page).map((s, i) => ({ ...s, num: String(i + 1).padStart(2, '0') }));
}
