// The Workspace's rail, as data: five places, each a plain name with the studio departments it stands for as a small
// subtitle. A later tool goes inside one of these places as a view or a tab, never as a new place. A place answers to
// its own id and to its views' ids (old links: ?stage=frames opens Shots on its key frames). Records is not a place:
// it is the small link under the rail.
import { Clapperboard, FileText, ListChecks, Music2, Rows3, Users } from 'lucide-react';
import type { ComponentType } from 'react';
import type { LucideIcon } from 'lucide-react';
import type { Edits, FilmView } from '../types';
import type { Stage } from '../util';
import { clock, countPicks } from '../util';
import { Cast } from './Cast';
import { misheard } from './Dialogue';
import { Queue } from './Queue';
import { Records } from './Records';
import { Screening } from './Screening';
import { Shots } from './Shots';
import { Sound } from './Sound';
import type { StageProps } from './stage';

export interface Place {
  id: Stage;
  views: Stage[]; // the other stage ids that open this place
  label: string;
  sub: string; // the studio departments, small
  icon: LucideIcon;
  metric: (view: FilmView, edits: Edits) => string | null; // one short phrase, or nothing
  page: ComponentType<StageProps> | null; // null: not shown yet
  minor?: boolean; // a small link under the rail, not a place
}

const needFix = (n: number) => (n ? `${n} need${n === 1 ? 's' : ''} a fix` : null);
const fix = (v?: string) => v === 'fix' || v === 'retake';

export const PLACES: Place[] = [
  {
    id: 'screening', views: [], label: 'Watch', sub: 'Dailies', icon: Clapperboard,
    metric: (v) => (v.renders.some((r) => r.kind === 'video') ? clock(v.duration).replace(/\.\d$/, '') : 'no render yet'),
    page: (p) => (
      <Screening view={p.view} edits={p.edits} editable={p.editable} update={p.update} startAt={p.t} onOpenShot={p.openShot}
        onTime={p.onTime} takes={p.takes} onOpenItem={p.openStage} />
    ),
  },
  {
    id: 'shots', views: ['scenes', 'frames', 'clips', 'status', 'script'], label: 'Shots', sub: 'Storyboard · Animation · Editorial', icon: Rows3,
    metric: (v, e) => needFix(Object.values(e.shots).filter((s) => fix(s.verdict)).length) || `${v.shots.length} shots`,
    page: Shots,
  },
  {
    id: 'cast', views: [], label: 'Cast & Look', sub: 'Art department', icon: Users,
    metric: (v) => {
      if (!v.cast.length) return null;
      const bare = v.cast.filter((c) => !c.sheet).length;
      return bare ? `${bare} without a sheet` : `${v.cast.length} characters`;
    },
    page: Cast,
  },
  {
    id: 'sound', views: ['voice', 'score', 'subtitles'], label: 'Sound', sub: 'Dialogue · Music · Subtitles', icon: Music2,
    metric: (v, e) => {
      const n = v.voice.filter((l) => (e.voice[l.id]?.verdict ? fix(e.voice[l.id].verdict) : misheard(l))).length
        + v.cues.filter((c) => fix(e.cues[c.id]?.verdict)).length;
      return needFix(n) || (v.voice.length ? `${v.voice.length} lines` : v.cues.length || v.music.length ? `${v.cues.length || v.music.length} cues` : null);
    },
    page: Sound,
  },
  {
    id: 'queue', views: ['runs'], label: 'Queue', sub: 'Render queue · Budget · Delivery', icon: ListChecks,
    metric: (_v, e) => {
      const n = e.asks.filter((a) => !a.done).length + countPicks(e);
      return n ? `${n} to run` : null;
    },
    page: Queue,
  },
  {
    id: 'records', views: [], label: 'Records', sub: "The version's files as text", icon: FileText, minor: true,
    metric: () => null,
    page: (p) => <Records view={p.view} />,
  },
];

/** The place a stage id opens ('shot', one shot's page, belongs to Shots). */
export function placeOf(stage: Stage): Place | undefined {
  const s = stage === 'shot' ? 'shots' : stage;
  return PLACES.find((x) => x.page && (x.id === s || x.views.includes(s)));
}
