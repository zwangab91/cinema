// One Retake dialog for every kind of item (a key frame, a clip, a line, a cue, a cast sheet). It starts from the take
// in use: the same model, the same prompt (or, for a line, the same delivery), one take. The request waits in the
// Queue until Run there; the price shown is the page's guess, which the runner checks again.
import { RefreshCw } from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import type { Ask, AskKind, Edits, FilmView } from '../types';
import { askBasis, cx, estimate, newAskId, putAsk, routeKind, usd } from '../util';
import { field } from './kit';

const KIND: Record<AskKind, string> = { image: 'key frame', video: 'clip', speech: 'line', music: 'cue', sheet: 'cast sheet' };
export const kindLabel = (k: AskKind) => KIND[k] || k;
const MAX = 4000;

export interface RetakeSpec {
  kind: AskKind;
  target: string;
  prompt?: string | null; // as sent
  delivery?: string | null; // a line's
  route?: string | null; // the model of the take in use
}

export function RetakeDialog({ view, spec, existing, update, onClose }: {
  view: FilmView; spec: RetakeSpec; existing?: Ask; update: (fn: (e: Edits) => Edits) => void; onClose: () => void;
}) {
  const { kind, target } = spec;
  const routes = useMemo(() => view.routes.filter((r) => r.kind === routeKind(kind)), [view.routes, kind]);
  const first = existing?.route || spec.route || routes[0]?.id || '';
  const [model, setModel] = useState(first);
  const speech = kind === 'speech';
  const [text, setText] = useState((speech ? existing?.delivery ?? spec.delivery : existing?.prompt ?? spec.prompt) || '');
  const [takes, setTakes] = useState(existing?.takes || 1);
  const [note, setNote] = useState(existing?.note || '');
  const b = askBasis(view, { kind, target });
  const price = estimate(routes.find((r) => r.id === model), b.seconds, b.references, takes);
  const long = text.length > MAX || note.length > MAX;
  useEffect(() => {
    const on = (e: KeyboardEvent) => e.key === 'Escape' && onClose();
    window.addEventListener('keydown', on);
    return () => window.removeEventListener('keydown', on);
  }, [onClose]);

  const save = () => {
    if (!model.trim() || long) return;
    const a: Ask = { id: existing?.id || newAskId(), kind, target, route: model.trim(), takes, added: existing?.added || new Date().toISOString() };
    if (text.trim()) {
      if (speech) a.delivery = text;
      else a.prompt = text;
    }
    if (note.trim()) a.note = note;
    update((e) => putAsk(e, a));
    onClose();
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/30 p-4" onClick={onClose}>
      <form role="dialog" aria-modal="true" aria-label={`Retake ${kindLabel(kind)} ${target}`}
        className="w-full max-w-lg space-y-3 rounded-xl border border-hairline bg-surface p-5 shadow-xl"
        onClick={(e) => e.stopPropagation()}
        onSubmit={(e) => {
          e.preventDefault();
          save();
        }}>
        <h2 className="font-display text-xl font-semibold">
          Retake {kindLabel(kind)} <span className="font-mono text-[16px]">{target}</span>
        </h2>
        <label className="block text-[12px]">
          <span className="mb-1 block font-semibold">Model</span>
          {routes.length ? (
            <select value={model} onChange={(e) => setModel(e.target.value)} className={field}>
              {model && !routes.some((r) => r.id === model) && <option value={model}>{model}</option>}
              {routes.map((r) => (
                <option key={r.id} value={r.id}>{r.name} · {r.price}</option>
              ))}
            </select>
          ) : (
            <input value={model} onChange={(e) => setModel(e.target.value)} placeholder="the model route, e.g. fal:gpt-image-2.6"
              className={cx(field, 'font-mono')} />
          )}
        </label>
        <label className="block text-[12px]">
          <span className="mb-1 block font-semibold">{speech ? 'Delivery' : kind === 'sheet' ? 'Prompt for the sheet' : 'Prompt'}</span>
          <textarea autoFocus rows={speech ? 2 : 7} value={text} onChange={(e) => setText(e.target.value)}
            placeholder={speech ? 'How the line should be said, e.g. slower, warm, a smile on the last word' : 'What to make'}
            className={cx(field, !speech && 'font-mono text-[12px]')} />
          {text.length > MAX && <span className="text-[11px] text-cinnabar">Too long: at most {MAX} characters are kept. Shorten it.</span>}
        </label>
        <details className="text-[12px]">
          <summary className="cursor-pointer text-ink-muted">More</summary>
          <div className="mt-2 space-y-2">
            <div className="flex items-center gap-1.5" role="group" aria-label="How many takes">
              <span className="text-ink-muted">Takes to make</span>
              {[1, 2, 3, 4].map((n) => (
                <button key={n} type="button" aria-pressed={takes === n} onClick={() => setTakes(n)}
                  className={cx('h-6 w-6 rounded border font-mono text-[11px]', takes === n ? 'border-ink bg-ink text-white' : 'border-hairline hover:bg-muted')}>
                  {n}
                </button>
              ))}
            </div>
            <input value={note} onChange={(e) => setNote(e.target.value)} placeholder="A note for the run (optional)" aria-label="Note"
              className={field} />
          </div>
        </details>
        <p className="text-[12px] text-ink-muted">
          {price != null ? <>About <b className="text-ink">{usd(price)}</b></> : 'Price not known here'}; runs when you press Run in Queue.
        </p>
        <div className="flex justify-end gap-2">
          <button type="button" onClick={onClose} className="rounded-md px-3 py-1.5 text-[13px] text-ink-muted hover:bg-muted">Cancel</button>
          <button type="submit" disabled={!model.trim() || long}
            className="inline-flex items-center gap-1.5 rounded-md bg-ink px-3 py-1.5 text-[13px] font-semibold text-white hover:bg-black disabled:opacity-40">
            <RefreshCw size={13} /> {existing ? 'Save' : 'Add to Queue'}
          </button>
        </div>
      </form>
    </div>
  );
}
