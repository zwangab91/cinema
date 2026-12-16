// Shots (storyboard, animation, editorial): the shots of the cut in one place, seen five ways: List (the acts and
// their shots, with lines and notes), Key frames (one contact sheet), Clips (one grid), Status (each shot's parts and
// their state, one row a shot) or Script (the screenplay, or the breakdown). Each opens the shot's page.
import { useState } from 'react';
import type { FilmView } from '../types';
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
  const [all, setAll] = useState(false);
  const held = view.shots.filter((s) => s.stills.length || s.clip).map((s) => s.id);
  const partial = held.length > 0 && held.length < view.shots.length;
  const only = partial && !all ? new Set(held) : null;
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
      {on !== 'script' && view.shots.length > 0 && held.length < view.shots.length && (
        <Coverage view={view} held={held} all={all} onAll={on === 'scenes' && partial ? () => setAll(!all) : null}
          onSound={() => openStage('sound')} />
      )}
      {on === 'scenes' && <Scenes view={view} edits={edits} editable={editable} update={update} onOpenShot={openShot} onFilmAt={filmAt} only={only} />}
      {on === 'frames' && <Frames view={view} edits={edits} onOpenShot={openShot} />}
      {on === 'clips' && <Clips view={view} edits={edits} onOpenShot={openShot} />}
      {on === 'status' && view.shots.length > 0 && <Status {...p} />}
      {on === 'script' && <Script {...p} />}
    </div>
  );
}

/** A version that holds key frames or clips for only some of the film's shots, or for none: say so, rather than show
 *  empty cards. The comparison experiments hold the test minute only; the sound ones and the overview hold none. */
function Coverage({ view, held, all, onAll, onSound }: {
  view: FilmView; held: string[]; all: boolean; onAll: (() => void) | null; onSound: () => void;
}) {
  const n = view.shots.length;
  const named = held.length <= 8 ? held.join(', ') : `${held[0]} … ${held[held.length - 1]}`;
  const sound = view.voice.length > 0 || view.music.length > 0;
  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-1 rounded-md border border-hairline bg-muted/50 px-3 py-2 text-[13px] text-ink-muted">
      <span>
        {held.length
          ? <>This version holds key frames or clips for <b className="text-ink">{held.length} of its {n} shots</b> ({named}). The other shots were not made in it.</>
          : <>This version holds <b className="text-ink">no key frames or clips</b>: its {n} shots are the film's plan only.{sound ? ' Its work is the sound.' : ''}</>}
      </span>
      {onAll && (
        <button type="button" onClick={onAll} className="font-medium text-ink underline underline-offset-2 hover:text-cinnabar">
          {all ? `Show only these ${held.length}` : `Show all ${n} shots`}
        </button>
      )}
      {!held.length && sound && (
        <button type="button" onClick={onSound} className="font-medium text-ink underline underline-offset-2 hover:text-cinnabar">Open Sound</button>
      )}
    </div>
  );
}
