// Sound (dialogue, music, mix, subtitles): the spoken lines, the score's cues and the subtitles, one tab each.
import { Dialogue } from './Dialogue';
import { Tabs } from './kit';
import { Music } from './Music';
import type { StageProps } from './stage';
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
      <div className="flex flex-wrap items-end justify-between gap-3 border-b border-hairline pb-3">
        <div>
          <h2 className="font-display text-2xl font-semibold tracking-tight">Sound</h2>
          <p className="mt-0.5 text-[13px] text-ink-muted">{HINT[on]}</p>
        </div>
        <Tabs label="Sound" items={TABS} on={on} onPick={(id) => p.openStage(id)} />
      </div>
      {on === 'voice' ? <Dialogue {...p} /> : on === 'score' ? <Music {...p} /> : <Subtitles {...p} />}
    </div>
  );
}
