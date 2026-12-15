// Sound (dialogue, music, mix): the spoken lines and the score's cues, one tab each.
import { Dialogue } from './Dialogue';
import { Tabs } from './kit';
import { Music } from './Music';
import type { StageProps } from './stage';

const TABS = [
  { id: 'voice', label: 'Dialogue' },
  { id: 'score', label: 'Music' },
] as const;

export function Sound(p: StageProps) {
  const on = p.stage === 'score' ? 'score' : 'voice';
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3 border-b border-hairline pb-3">
        <div>
          <h2 className="font-display text-2xl font-semibold tracking-tight">Sound</h2>
          <p className="mt-0.5 text-[13px] text-ink-muted">
            {on === 'voice' ? 'Hear each line, use another take, or ask for a retake with a new delivery.'
              : 'Hear each cue alone or with the picture, set its level, use another take, or ask for a retake.'}
          </p>
        </div>
        <Tabs label="Sound" items={TABS} on={on} onPick={(id) => p.openStage(id)} />
      </div>
      {on === 'voice' ? <Dialogue {...p} /> : <Music {...p} />}
    </div>
  );
}
