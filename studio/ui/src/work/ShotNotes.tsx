// The notes on one shot: a verdict, a note, and proposed prompts for its key frame and its clip.
import { Copy } from 'lucide-react';
import { useState } from 'react';
import type { Edits, Shot, Verdict } from '../types';
import { cx, setShot, VERDICT_STYLE } from '../util';

interface Props {
  shot: Shot;
  edits: Edits;
  editable: boolean;
  update: (fn: (e: Edits) => Edits) => void;
  prompts?: boolean;
  compact?: boolean;
}

const area =
  'w-full rounded-md border border-hairline bg-surface px-2.5 py-2 text-[13px] leading-relaxed outline-none focus:border-ink-muted disabled:bg-muted/50 disabled:text-ink-muted';

export function ShotNotes({ shot, edits, editable, update, prompts, compact }: Props) {
  const e = edits.shots[shot.id] || {};
  const set = (patch: Parameters<typeof setShot>[2]) => update((x) => setShot(x, shot.id, patch));
  const verdict = (v: Verdict) => set({ verdict: e.verdict === v ? undefined : v });
  const sentStill = shot.stills[0]?.prompt || shot.stills[0]?.written || '';
  const sentClip = shot.clip?.prompt || shot.clip?.written || '';
  return (
    <div className="space-y-3">
      <div>
        <div className="mb-1.5 text-[12px] font-semibold text-ink-muted">Verdict</div>
        <div className="flex gap-1.5">
          {(['keep', 'fix', 'retake'] as Verdict[]).map((v) => (
            <button key={v} type="button" disabled={!editable} onClick={() => verdict(v)}
              aria-pressed={e.verdict === v}
              className={cx('inline-flex flex-1 items-center justify-center gap-1.5 rounded-md border px-2 py-1.5 text-[12px] font-semibold transition-colors',
                e.verdict === v ? VERDICT_STYLE[v].chip : 'border-hairline text-ink-muted hover:bg-muted hover:text-ink',
                !editable && 'opacity-60')}>
              <span className={cx('h-1.5 w-1.5 rounded-full', VERDICT_STYLE[v].dot)} aria-hidden />
              {VERDICT_STYLE[v].label}
            </button>
          ))}
        </div>
      </div>
      <div>
        <div className="mb-1.5 text-[12px] font-semibold text-ink-muted">Note on {shot.id}</div>
        <textarea className={area} rows={compact ? 3 : 4} disabled={!editable} value={e.note || ''}
          placeholder={editable ? 'What is wrong, what to keep, what to try…' : 'No note'}
          onChange={(ev) => set({ note: ev.target.value })} />
      </div>
      {prompts && (
        <>
          <PromptBox label="Proposed key-frame prompt" value={e.still_prompt} sent={sentStill} editable={editable}
            onChange={(v) => set({ still_prompt: v })} />
          {shot.clip && (
            <PromptBox label="Proposed clip prompt" value={e.video_prompt} sent={sentClip} editable={editable}
              onChange={(v) => set({ video_prompt: v })} />
          )}
        </>
      )}
    </div>
  );
}

function PromptBox({ label, value, sent, editable, onChange }: {
  label: string; value?: string; sent: string; editable: boolean; onChange: (v: string) => void;
}) {
  const [open, setOpen] = useState(!!value);
  if (!open && !value)
    return editable ? (
      <button type="button" onClick={() => setOpen(true)}
        className="w-full rounded-md border border-dashed border-hairline px-2 py-1.5 text-left text-[12px] text-ink-muted hover:border-ink-muted">
        + {label}
      </button>
    ) : null;
  return (
    <div>
      <div className="mb-1.5 flex items-center justify-between text-[12px] font-semibold text-ink-muted">
        <span>{label}</span>
        {editable && sent && (
          <button type="button" onClick={() => onChange(sent)} title="Start from the prompt that was sent"
            className="inline-flex items-center gap-1 font-normal normal-case text-ink-muted hover:text-ink">
            <Copy size={11} /> start from the one sent
          </button>
        )}
      </div>
      <textarea className={area + ' font-code text-[12px]'} rows={6} disabled={!editable} value={value || ''}
        placeholder="The prompt to send next time" onChange={(ev) => onChange(ev.target.value)} />
    </div>
  );
}
