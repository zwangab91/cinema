// One Retake dialog for every kind of item (a key frame, a clip, a line, a cue, a cast sheet). It starts from the take
// in use: the same model, the same prompt (or, for a line, the same delivery), one take. The request waits in the
// Queue until it is run; the price shown is the page's guess, which the runner checks again. firstRoute and makeAsk
// are the dialog's choices without the dialog: the Watch panel's Retake queues a clip's retake with them.
import { RefreshCw } from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import type { Ask, AskKind, Edits, FilmView, RouteInfo } from '../types';
import { askBasis, cx, estimate, newAskId, putAsk, routeKind, usd } from '../util';
import { field } from './kit';

const KIND: Record<AskKind, string> = { image: 'key frame', video: 'clip', speech: 'line', music: 'cue', sheet: 'cast sheet' };
export const kindLabel = (k: AskKind) => KIND[k] || k;
export const MAX = 4000; // the most text an ask's prompt, delivery or note may hold (the server's films.TEXT_MAX)
const runnable = (r: RouteInfo) => r.runnable ?? (r.execution ? r.execution === 'api' : !r.local);

export interface RetakeSpec {
  kind: AskKind;
  target: string;
  prompt?: string | null; // what the form starts from: a proposed prompt, else the one written or sent
  own?: string | null; // the item's own prompt, when `prompt` is a proposed one (default: `prompt`)
  delivery?: string | null; // a line's
  route?: string | null; // the model of the take in use
}

/** The model a retake starts from: the ask's own; else the model of the take in use, if the site's runner can send
 *  it; else the cheapest one it can ('' when it can send none for this kind of item). */
export function firstRoute(view: FilmView, spec: RetakeSpec, existing?: Ask): string {
  const all = view.routes.filter((r) => r.kind === routeKind(spec.kind));
  const routes = all.filter(runnable);
  const inUse = all.find((r) => r.id === spec.route);
  const b = askBasis(view, spec);
  const cheapest = routes
    .filter((r) => r.estimate)
    .sort((x, y) => (estimate(x, b.seconds, b.references) ?? 0) - (estimate(y, b.seconds, b.references) ?? 0))[0];
  return existing?.route || (inUse && runnable(inUse) ? inUse.id : '') || cheapest?.id || routes[0]?.id || '';
}

/** A retake as the Queue keeps it (edits.asks). The prompt (a line's delivery) goes with it only when it differs
 *  from the item's own: unchanged, the runner makes it from the item's own prompt or delivery (with the model's own
 *  additions, a cue's tempo and key), as the pipeline does. */
export function makeAsk(spec: RetakeSpec, o: { route: string; text: string; takes: number; note: string; existing?: Ask }): Ask {
  const speech = spec.kind === 'speech';
  const base = ((speech ? spec.delivery : spec.own ?? spec.prompt) || '').trim(); // what the item is made from now
  const a: Ask = { id: o.existing?.id || newAskId(), kind: spec.kind, target: spec.target, route: o.route, takes: o.takes,
    added: o.existing?.added || new Date().toISOString() };
  const text = o.text.trim();
  if (text && (text !== base || (speech ? o.existing?.delivery : o.existing?.prompt))) {
    if (speech) a.delivery = o.text;
    else a.prompt = o.text;
  }
  if (o.note.trim()) a.note = o.note;
  return a;
}

export function RetakeDialog({ view, spec, existing, update, onClose }: {
  view: FilmView; spec: RetakeSpec; existing?: Ask; update: (fn: (e: Edits) => Edits) => void; onClose: () => void;
}) {
  const { kind, target } = spec;
  const b = askBasis(view, { kind, target });
  const all = useMemo(() => view.routes.filter((r) => r.kind === routeKind(kind)), [view.routes, kind]);
  // only the models the site's runner can send; the rest (on this machine, through an agent) are made with the pipeline
  const routes = useMemo(() => all.filter(runnable), [all]);
  const inUse = all.find((r) => r.id === spec.route);
  const [model, setModel] = useState(() => firstRoute(view, spec, existing));
  const speech = kind === 'speech';
  const [text, setText] = useState((speech ? existing?.delivery ?? spec.delivery : existing?.prompt ?? spec.prompt) || '');
  const [takes, setTakes] = useState(existing?.takes || 1);
  const [note, setNote] = useState(existing?.note || '');
  const price = estimate(routes.find((r) => r.id === model), b.seconds, b.references, takes);
  const long = text.length > MAX || note.length > MAX;
  const needsText = kind === 'sheet' && !text.trim(); // a sheet is drawn from a description: there is nothing to send without one
  const ok = !!model.trim() && !long && !needsText;
  useEffect(() => {
    const on = (e: KeyboardEvent) => e.key === 'Escape' && onClose();
    window.addEventListener('keydown', on);
    return () => window.removeEventListener('keydown', on);
  }, [onClose]);

  const save = () => {
    if (!ok) return;
    update((e) => putAsk(e, makeAsk(spec, { route: model.trim(), text, takes, note, existing })));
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
          {inUse && !runnable(inUse) && (
            <span className="mb-1 block text-[11px] font-normal text-ink-muted">
              The take in use came from {inUse.name}, {inUse.local ? 'made on the studio machine' : 'made through an agent'}; from here you can ask:
            </span>
          )}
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
          {needsText && <span className="text-[11px] text-cinnabar">Describe the character first: the sheet is drawn from this.</span>}
        </label>
        <details className="text-[12px]">
          <summary className="cursor-pointer text-ink-muted">More</summary>
          <div className="mt-2 space-y-2">
            <div className="flex items-center gap-1.5" role="group" aria-label="How many takes">
              <span className="text-ink-muted">Takes to make</span>
              {[1, 2, 3, 4].map((n) => (
                <button key={n} type="button" aria-pressed={takes === n} onClick={() => setTakes(n)}
                  className={cx('h-6 w-6 rounded border font-mono text-[11px]', takes === n ? 'border-ink bg-ink text-canvas' : 'border-hairline hover:bg-muted')}>
                  {n}
                </button>
              ))}
            </div>
            <input value={note} onChange={(e) => setNote(e.target.value)} placeholder="A note for the run (optional)" aria-label="Note"
              className={field} />
          </div>
        </details>
        <p className="text-[12px] text-ink-muted">
          {price != null ? <>About <b className="text-ink">{usd(price)}</b></> : 'Price not known here'}; waits in the Queue until it is run.
        </p>
        <div className="flex justify-end gap-2">
          <button type="button" onClick={onClose} className="rounded-md px-3 py-1.5 text-[13px] text-ink-muted hover:bg-muted">Cancel</button>
          <button type="submit" disabled={!ok}
            className="inline-flex items-center gap-1.5 rounded-md bg-ink px-3 py-1.5 text-[13px] font-semibold text-canvas hover:bg-white disabled:opacity-40">
            <RefreshCw size={13} /> {existing ? 'Save' : 'Add to Queue'}
          </button>
        </div>
      </form>
    </div>
  );
}
