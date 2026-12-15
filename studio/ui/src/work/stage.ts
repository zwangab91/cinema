// What every stage page is given by the Workspace (work/stages.tsx lists the pages).
import type { Ask as Dialog } from '../ask';
import type { Edits, FilmView } from '../types';
import type { Stage } from '../util';
import type { Takes } from './takes';

export interface StageProps {
  view: FilmView;
  edits: Edits;
  editable: boolean;
  update: (fn: (e: Edits) => Edits) => void;
  takes: Takes;
  stage: Stage; // the stage in the address: the place, or one of its views (Shots: 'scenes' | 'frames' | 'clips')
  t: number | null; // the film time in the address (?t=)
  item: string | null; // the line, cue or character in the address (?item=)
  openShot: (id: string) => void;
  filmAt: (t: number) => void; // the Screening Room at that time
  onTime: (t: number) => void; // the Screening Room's frame, kept in the address
  openStage: (stage: Stage, item?: string | null) => void;
  setItem: (item: string | null) => void; // the item in the address, replaced (no new history entry)
  flush: () => Promise<string>; // the draft kept on the server now; resolves to its generation
  reload: () => void;
  dialog: Dialog; // the in-page question (never window.confirm)
}
