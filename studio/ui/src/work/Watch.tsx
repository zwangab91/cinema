// Step 06 · Watch: the film (the Screening Room: the render, frame by frame, with a verdict and note for each shot) or the scene reel
// (every shot with the state of its key frame, clip, voice, music and cast, one row a shot).
import { Tabs } from './kit';
import { Screening } from './Screening';
import type { StageProps } from './stage';
import { Status } from './Status';
import { StepHead } from './Step';

const TABS = [
  { id: 'screening', label: 'The film' },
  { id: 'reel', label: 'Scene reel' },
] as const;

export function Watch(p: StageProps) {
  // ?stage=status, ?stage=shots&item=status: earlier addresses of the scene reel
  const on = p.stage === 'reel' || p.stage === 'status' ? 'reel' : 'screening';
  return (
    <div className="space-y-4">
      <StepHead step="screening" p={p}>
        <Tabs label="Watch" items={TABS} on={on} onPick={(id) => p.openStage(id)} />
      </StepHead>
      {on === 'screening'
        ? <Screening view={p.view} edits={p.edits} editable={p.editable} update={p.update} startAt={p.t} onOpenShot={p.openShot}
            onTime={p.onTime} takes={p.takes} onOpenItem={p.openStage} />
        : p.view.shots.length ? <Status {...p} /> : <p className="text-[13px] text-ink-faint">This version has no shots.</p>}
    </div>
  );
}
