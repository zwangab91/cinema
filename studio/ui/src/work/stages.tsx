// The Workspace's rail, as data: the pipeline's six numbered steps (work/steps.ts names and counts them), then Queue
// and Files, which are not steps. A later tool goes inside one of these places as a view or a tab, never as a new
// place. A place answers to its own id and to its views' ids, earlier ids included (?stage=shots opens 01 Story).
import { BookOpen, Clapperboard, FileText, Film, Image, ListChecks, Music2, Users } from 'lucide-react';
import type { ComponentType } from 'react';
import type { LucideIcon } from 'lucide-react';
import type { Edits, FilmView } from '../types';
import type { Stage } from '../util';
import { countPicks } from '../util';
import { Cast } from './Cast';
import { Files } from './Files';
import { ClipsStep, KeyFrames } from './KeyFrames';
import { Queue } from './Queue';
import { Sound } from './Sound';
import type { StageProps } from './stage';
import { STEPS } from './steps';
import type { StepMeta } from './steps';
import { Story } from './Story';
import { Watch } from './Watch';

export interface Place {
  id: Stage;
  views: Stage[]; // the other stage ids that open this place
  label: string;
  sub: string;
  icon: LucideIcon;
  step?: StepMeta; // a numbered step of the pipeline
  metric: (view: FilmView, edits: Edits) => { text: string; done: boolean } | null;
  page: ComponentType<StageProps>;
  minor?: boolean; // after the steps, set apart
}

const PAGES: Record<StepMeta['id'], { page: ComponentType<StageProps>; icon: LucideIcon; views: Stage[] }> = {
  story: { page: Story, icon: BookOpen, views: ['script', 'shots', 'scenes'] },
  cast: { page: Cast, icon: Users, views: [] },
  frames: { page: KeyFrames, icon: Image, views: [] },
  clips: { page: ClipsStep, icon: Film, views: [] },
  sound: { page: Sound, icon: Music2, views: ['voice', 'score', 'subtitles'] },
  screening: { page: Watch, icon: Clapperboard, views: ['reel', 'status'] },
};

export const PLACES: Place[] = [
  ...STEPS.map((s): Place => ({
    id: s.id, views: PAGES[s.id].views, label: s.label, sub: s.sub, icon: PAGES[s.id].icon, step: s, metric: s.count,
    page: PAGES[s.id].page,
  })),
  {
    id: 'queue', views: ['runs'], label: 'Queue', sub: 'Retakes to run · Budget · Delivery', icon: ListChecks, minor: true,
    metric: (_v, e) => {
      const n = e.asks.filter((a) => !a.done).length + countPicks(e);
      return n ? { text: `${n} to run`, done: false } : null;
    },
    page: Queue,
  },
  {
    id: 'files', views: ['records'], label: 'Files', sub: 'What each file is for', icon: FileText, minor: true,
    metric: (v) => ({ text: `${v.records.length}`, done: false }),
    page: Files,
  },
];

/** The place a stage id opens ('shot', one shot's page, is reached from the steps; it belongs to none). */
export function placeOf(stage: Stage): Place | undefined {
  return PLACES.find((x) => x.id === stage || x.views.includes(stage));
}
