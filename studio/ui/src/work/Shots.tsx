// Shots (storyboard, animation, editorial): the shots of the cut in one place, seen five ways: List (the acts and
// their shots, with lines and notes), Key frames (one contact sheet), Clips (one grid), Status (each shot's parts and
// their state, one row a shot) or Script (the screenplay, or the breakdown). Each opens the shot's page.
import type { StageProps } from './stage';
import { Clips } from './Clips';
import { Frames } from './Frames';
import { Tabs } from './kit';
import { Scenes } from './Scenes';
import { Script } from './Script';
import { Status } from './Status';

const VIEWS = [
  { id: 'scenes', label: 'List' },
  { id: 'frames', label: 'Key frames' },
  { id: 'clips', label: 'Clips' },
  { id: 'status', label: 'Status' },
  { id: 'script', label: 'Script' },
] as const;

export function Shots(p: StageProps) {
  const { view, edits, editable, update, openShot, filmAt, stage, openStage, item } = p;
  // ?stage=shots&item=status: an earlier address of Status
  const on = stage === 'frames' || stage === 'clips' || stage === 'status' || stage === 'script' ? stage : item === 'status' ? 'status' : 'scenes';
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3 border-b border-hairline pb-3">
        <div>
          <h2 className="font-display text-2xl font-semibold tracking-tight">Shots</h2>
          <p className="mt-0.5 text-[13px] text-ink-muted">
            {on === 'status' ? "Each shot's key frame, clip, voice, music and cast at a glance; open a cell to work on it."
              : on === 'script' ? 'The screenplay with its shots, lines, cues and cast one click away, or the breakdown sheet.'
              : 'Open a shot to see its key frame and clip, use another take, or ask for a retake.'}
          </p>
        </div>
        <Tabs label="View" items={VIEWS} on={on} onPick={(id) => openStage(id)} />
      </div>
      {!view.shots.length && <p className="text-[13px] text-ink-faint">This version has no shots.</p>}
      {on === 'scenes' && <Scenes view={view} edits={edits} editable={editable} update={update} onOpenShot={openShot} onFilmAt={filmAt} />}
      {on === 'frames' && <Frames view={view} edits={edits} onOpenShot={openShot} />}
      {on === 'clips' && <Clips view={view} edits={edits} onOpenShot={openShot} />}
      {on === 'status' && view.shots.length > 0 && <Status {...p} />}
      {on === 'script' && <Script {...p} />}
    </div>
  );
}
