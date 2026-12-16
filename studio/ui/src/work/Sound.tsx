// Step 05 · Sound (dialogue, music, subtitles): the spoken lines, the score's cues and the subtitles, one tab each.
import { Dialogue } from './Dialogue';
import { Tabs } from './kit';
import { Music } from './Music';
import type { StageProps } from './stage';
import { StepHead } from './Step';
import { Subtitles } from './Subtitles';

const TABS = [
  { id: 'voice', label: 'Dialogue' },
  { id: 'score', label: 'Music' },
  { id: 'subtitles', label: 'Subtitles' },
] as const;

const HINT = {
  voice: 'Hear each line, use another take, or ask for a retake with a new delivery.',
  score: 'Hear each cue alone or with the picture, set its level, use another take, or ask for a retake.',
  subtitles: 'Each subtitle checked for reading speed, time on screen and line length; jump to it, or download the file.',
};

export function Sound(p: StageProps) {
  const on = p.stage === 'score' || p.stage === 'subtitles' ? p.stage : 'voice';
  return (
    <div className="space-y-4">
      <StepHead step="sound" p={p}>
        <Tabs label="Sound" items={TABS} on={on} onPick={(id) => p.openStage(id)} />
      </StepHead>
      <p className="text-[13px] text-ink-muted">{HINT[on]}</p>
      {on === 'voice' ? <Dialogue {...p} /> : on === 'score' ? <Music {...p} /> : <Subtitles {...p} />}
    </div>
  );
}
