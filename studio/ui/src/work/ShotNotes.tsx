// The notes on one shot: a verdict, a note, and proposed prompts for its key frame and its clip. Pressing Retake offers,
// right under the verdict, to queue a new take of the shot's clip with the note: the same request "Retake…" on the
// clip makes (one Retake, not two). Fix stays a mark and a note (python -m studio.review from-site turns the site's
// verdicts and notes into a review round's to-do list).
import { Copy, RefreshCw } from 'lucide-react';
import { useState } from 'react';
import type { Edits, FilmView, Shot, Verdict } from '../types';
import { askBasis, cx, estimate, putAsk, setShot, usd, VERDICT_STYLE } from '../util';
import { firstRoute, makeAsk, MAX, type RetakeSpec } from './RetakeDialog';

interface Props {
  view: FilmView;
  shot: Shot;
  edits: Edits;
  editable: boolean;
  update: (fn: (e: Edits) => Edits) => void;
  prompts?: boolean;
  compact?: boolean;
}

const area =
  'w-full rounded-md border border-hairline bg-surface px-2.5 py-2 text-[13px] leading-relaxed outline-none focus:border-ink-muted disabled:bg-muted/50 disabled:text-ink-muted';

const HINT: Record<Verdict, string> = {
  keep: 'Good as it is',
  fix: 'Needs a change: say what in the note. python -m studio.review from-site turns the verdicts and notes into a review round\'s to-do list',
  retake: 'Make it again: offers to queue a new take of the clip, with the note',
};

export function ShotNotes({ view, shot, edits, editable, update, prompts, compact }: Props) {
  const e = edits.shots[shot.id] || {};
  const set = (patch: Parameters<typeof setShot>[2]) => update((x) => setShot(x, shot.id, patch));
  const sentStill = shot.stills[0]?.prompt || shot.stills[0]?.written || '';
  const sentClip = shot.clip?.prompt || shot.clip?.written || '';
  // the clip's retake, as "Retake…" on the shot's clip asks for it: its model, a proposed clip prompt if there is one
  const own = shot.clip?.written || shot.clip?.prompt || null;
  const clip: RetakeSpec | null = shot.clip
    ? { kind: 'video', target: shot.id, prompt: e.video_prompt || own, own, route: shot.clip.route }
    : null;
  const route = clip ? firstRoute(view, clip) : '';
  const queued = edits.asks.some((a) => !a.done && a.kind === 'video' && a.target === shot.id);
  const [offer, setOffer] = useState<string | null>(null); // the shot whose Retake was just pressed
  const verdict = (v: Verdict) => {
    const on = e.verdict !== v;
    set({ verdict: on ? v : undefined });
    setOffer(on && v === 'retake' && route && !queued ? shot.id : null);
  };
  const queue = () => {
    if (!clip || !route) return;
    update((x) => putAsk(x, makeAsk(clip, { route, text: clip.prompt || '', takes: 1, note: (e.note || '').slice(0, MAX) })));
    setOffer(null);
  };
  const r = view.routes.find((x) => x.id === route);
  const price = clip ? estimate(r, askBasis(view, clip).seconds, askBasis(view, clip).references) : null;
  return (
    <div className="space-y-3">
      <div>
        <div className="mb-1.5 text-[12px] font-semibold text-ink-muted">Verdict</div>
        <div className="flex gap-1.5">
          {(['keep', 'fix', 'retake'] as Verdict[]).map((v) => (
            <button key={v} type="button" disabled={!editable} onClick={() => verdict(v)} title={HINT[v]}
              aria-pressed={e.verdict === v}
              className={cx('inline-flex flex-1 items-center justify-center gap-1.5 rounded-md border px-2 py-1.5 text-[12px] font-semibold transition-colors',
                e.verdict === v ? VERDICT_STYLE[v].chip : 'border-hairline text-ink-muted hover:bg-muted hover:text-ink',
                !editable && 'opacity-60')}>
              <span className={cx('h-1.5 w-1.5 rounded-full', VERDICT_STYLE[v].dot)} aria-hidden />
              {VERDICT_STYLE[v].label}
            </button>
          ))}
        </div>
        {editable && offer === shot.id && e.verdict === 'retake' && !queued && (
          <div role="group" aria-label={`Queue a retake of ${shot.id}'s clip`}
            className="mt-2 space-y-1.5 rounded-md border border-hairline bg-canvas px-2.5 py-2 text-[12px]">
            <p>
              Queue a new take of the clip, with the note below?
              {r && <span className="text-ink-muted"> {r.name}{price != null ? <>, about <b className="text-ink">{usd(price)}</b></> : null}.</span>}
            </p>
            <div className="flex gap-1.5">
              <button type="button" onClick={queue}
                className="inline-flex items-center gap-1 rounded-md bg-ink px-2.5 py-1 font-semibold text-canvas hover:bg-white">
                <RefreshCw size={12} /> Queue retake
              </button>
              <button type="button" onClick={() => setOffer(null)} className="rounded-md px-2 py-1 text-ink-muted hover:bg-muted">
                Not now
              </button>
            </div>
          </div>
        )}
        {queued && <p className="mt-1.5 text-[11px] text-ink-muted">A new take of the clip waits in the Queue.</p>}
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
