// A retake request (an ask in site/edits.json): the model route, the prompt (prefilled with the one sent), the
// delivery for a line, how many takes, and the page's estimate. The Render Queue runs them; the runner re-checks the
// price against studio/models.toml.
import { Copy, Pencil, Plus, RefreshCw, Trash2 } from 'lucide-react';
import { useMemo, useState } from 'react';
import type { Ask, AskKind, Edits, FilmView } from '../types';
import { askBasis, askEstimate, cx, dropAsk, estimate, newAskId, putAsk, routeKind, usd, when } from '../util';
import { Chip, field } from './kit';

const KIND_LABEL: Record<AskKind, string> = {
  image: 'key frame', video: 'clip', speech: 'line', music: 'cue', sheet: 'cast sheet',
};
export const kindLabel = (k: AskKind) => KIND_LABEL[k] || k;
const MAX = 4000;

interface FormProps {
  view: FilmView;
  update: (fn: (e: Edits) => Edits) => void;
  kind: AskKind;
  target: string;
  targets?: string[]; // choose among (the key frames of a shot)
  prompt?: string | null; // as sent
  delivery?: string | null;
  route?: string | null; // the route of the take in use
  existing?: Ask;
  onDone: () => void;
}

export function RetakeForm({ view, update, kind, target, targets, prompt, delivery, route, existing, onDone }: FormProps) {
  const rk = routeKind(kind);
  const routes = useMemo(() => view.routes.filter((r) => r.kind === rk), [view.routes, rk]);
  const startRoute = existing?.route || (route && routes.some((r) => r.id === route) ? route : routes[0]?.id) || route || '';
  const [tgt, setTgt] = useState(existing?.target || target);
  const [rt, setRt] = useState(startRoute);
  const [text, setText] = useState(existing?.prompt ?? prompt ?? '');
  const [deliv, setDeliv] = useState(existing?.delivery ?? delivery ?? '');
  const [takes, setTakes] = useState(existing?.takes || 1);
  const [note, setNote] = useState(existing?.note || '');
  const basis = askBasis(view, { kind, target: tgt });
  const est = estimate(routes.find((r) => r.id === rt), basis.seconds, basis.references, takes);
  const tooLong = text.length > MAX || deliv.length > MAX || note.length > MAX;
  const usesPrompt = kind !== 'speech';

  const submit = () => {
    if (!rt.trim() || tooLong) return;
    const a: Ask = {
      id: existing?.id || newAskId(),
      kind,
      target: tgt,
      route: rt.trim(),
      takes,
      added: existing?.added || new Date().toISOString(),
    };
    if (usesPrompt && text.trim()) a.prompt = text;
    if (kind === 'speech' && deliv.trim()) a.delivery = deliv;
    if (note.trim()) a.note = note;
    update((e) => putAsk(e, a));
    onDone();
  };

  return (
    <form className="space-y-2.5 rounded-lg border border-hairline bg-canvas p-3 text-[12px]"
      onSubmit={(e) => {
        e.preventDefault();
        submit();
      }}>
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-semibold">{existing ? 'Change the retake request' : `Retake request: ${kindLabel(kind)}`}</span>
        {targets && targets.length > 1 ? (
          <label className="flex items-center gap-1 text-ink-muted">
            of
            <select value={tgt} onChange={(e) => setTgt(e.target.value)} className="rounded border border-hairline bg-surface px-1.5 py-0.5 font-mono">
              {targets.map((x) => <option key={x} value={x}>{x}</option>)}
            </select>
          </label>
        ) : (
          <span className="font-mono text-ink-muted">{tgt}</span>
        )}
      </div>
      <label className="block">
        <span className="mb-0.5 block text-[11px] text-ink-muted">Model route</span>
        {routes.length ? (
          <select value={rt} onChange={(e) => setRt(e.target.value)} className={field}>
            {!routes.some((r) => r.id === rt) && rt && <option value={rt}>{rt} (not in this studio's routes)</option>}
            {routes.map((r) => (
              <option key={r.id} value={r.id}>
                {r.name} · {r.price}{r.local ? ' · runs locally' : ''}
              </option>
            ))}
          </select>
        ) : (
          <>
            <input value={rt} onChange={(e) => setRt(e.target.value)} placeholder="e.g. fal:gpt-image-2.6" className={cx(field, 'font-mono')} />
            <span className="mt-0.5 block text-[11px] text-ink-faint">
              This view lists no {rk} routes (an older server): type the route id; the runner checks it.
            </span>
          </>
        )}
      </label>
      {usesPrompt && (
        <label className="block">
          <span className="mb-0.5 flex items-center justify-between text-[11px] text-ink-muted">
            <span>Prompt {kind === 'sheet' ? 'for the sheet' : '(replaces the built one)'}</span>
            {prompt && text !== prompt && (
              <button type="button" onClick={() => setText(prompt)} className="inline-flex items-center gap-1 hover:text-ink">
                <Copy size={11} /> start from the one sent
              </button>
            )}
          </span>
          <textarea rows={5} value={text} onChange={(e) => setText(e.target.value)} className={cx(field, 'font-mono text-[12px]')}
            placeholder={kind === 'music' ? 'The cue as it should sound' : 'The prompt to send'} />
          <span className={cx('block text-right text-[10px]', text.length > MAX ? 'text-cinnabar' : 'text-ink-faint')}>
            {text.length > MAX ? `${text.length} characters: the record keeps at most ${MAX}, shorten it` : `${text.length} / ${MAX}`}
          </span>
        </label>
      )}
      {kind === 'speech' && (
        <label className="block">
          <span className="mb-0.5 block text-[11px] text-ink-muted">Delivery (replaces the line's delivery setting)</span>
          <input value={deliv} onChange={(e) => setDeliv(e.target.value)} maxLength={MAX} className={field}
            placeholder="e.g. slower, warm, a smile on the last word" />
        </label>
      )}
      <div className="flex flex-wrap items-center gap-3">
        <div className="flex items-center gap-1" role="group" aria-label="Takes">
          <span className="text-[11px] text-ink-muted">Takes</span>
          {[1, 2, 3, 4].map((n) => (
            <button key={n} type="button" aria-pressed={takes === n} onClick={() => setTakes(n)}
              className={cx('h-6 w-6 rounded border font-mono text-[11px]', takes === n ? 'border-ink bg-ink text-white' : 'border-hairline bg-surface hover:bg-muted')}>
              {n}
            </button>
          ))}
        </div>
        <input value={note} onChange={(e) => setNote(e.target.value)} maxLength={MAX} placeholder="Note for the run (optional)"
          aria-label="Note for the run" className={cx(field, 'min-w-[10rem] flex-1 py-1 text-[12px]')} />
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-ink-muted">
          {est != null ? <>est. <b className="text-ink">{usd(est)}</b>{takes > 1 ? ` for ${takes} takes` : ''}</> : 'no estimate for this route'}
          <span className="text-ink-faint"> · the runner re-checks the price before it spends</span>
        </span>
        <span className="ml-auto flex gap-2">
          <button type="button" onClick={onDone} className="rounded-md px-2.5 py-1 text-ink-muted hover:bg-muted">Cancel</button>
          <button type="submit" disabled={!rt.trim() || tooLong}
            className="inline-flex items-center gap-1 rounded-md bg-ink px-2.5 py-1 font-semibold text-white hover:bg-black disabled:opacity-40">
            <RefreshCw size={12} /> {existing ? 'Save the request' : 'Add to the Render Queue'}
          </button>
        </span>
      </div>
    </form>
  );
}

/** The retake requests on a target (and a button for a new one). */
export function Retakes({ view, edits, update, editable, kind, target, targets, prompt, delivery, route, label }: {
  view: FilmView; edits: Edits; update: (fn: (e: Edits) => Edits) => void; editable: boolean;
} & Omit<FormProps, 'existing' | 'onDone' | 'update' | 'view'> & { label?: string }) {
  const [open, setOpen] = useState(false);
  const ids = new Set([target, ...(targets || [])]);
  const mine = edits.asks.filter((a) => a.kind === kind && ids.has(a.target));
  return (
    <div className="space-y-2">
      {mine.map((a) => (
        <AskRow key={a.id} view={view} a={a} editable={editable} update={update} targets={targets} prompt={prompt} delivery={delivery} route={route} />
      ))}
      {editable && !open && (
        <button type="button" onClick={() => setOpen(true)}
          className="inline-flex w-full items-center gap-1.5 rounded-md border border-dashed border-hairline px-2.5 py-1.5 text-left text-[12px] text-ink-muted hover:border-ink-muted hover:text-ink">
          <Plus size={13} /> {label || `Request a retake of this ${kindLabel(kind)}`}
        </button>
      )}
      {editable && open && (
        <RetakeForm view={view} update={update} kind={kind} target={target} targets={targets} prompt={prompt} delivery={delivery}
          route={route} onDone={() => setOpen(false)} />
      )}
    </div>
  );
}

/** One request, as a line; edit opens the form in place. */
export function AskRow({ view, a, editable, update, targets, prompt, delivery, route, showTarget, onTarget }: {
  view: FilmView; a: Ask; editable: boolean; update: (fn: (e: Edits) => Edits) => void;
  targets?: string[]; prompt?: string | null; delivery?: string | null; route?: string | null;
  showTarget?: boolean; onTarget?: () => void;
}) {
  const [editing, setEditing] = useState(false);
  const est = askEstimate(view, a);
  const r = view.routes.find((x) => x.id === a.route);
  if (editing)
    return (
      <RetakeForm view={view} update={update} kind={a.kind} target={a.target} targets={targets} prompt={prompt ?? a.prompt}
        delivery={delivery ?? a.delivery} route={route} existing={a} onDone={() => setEditing(false)} />
    );
  return (
    <div className={cx('flex flex-wrap items-start gap-x-3 gap-y-1 rounded-md border px-2.5 py-1.5 text-[12px]',
      a.done ? 'border-leaf/30 bg-leaf/5' : 'border-amber/30 bg-amber/5')}>
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-1.5">
          <RefreshCw size={12} className={a.done ? 'text-leaf' : 'text-amber'} />
          <span className="font-semibold">Retake {kindLabel(a.kind)}</span>
          {showTarget ? (
            <button type="button" onClick={onTarget} className="font-mono font-semibold text-ink hover:text-cinnabar">{a.target}</button>
          ) : a.target && targets && targets.length > 1 ? <span className="font-mono">{a.target}</span> : null}
          <Chip title={r ? `${r.name} · ${r.price}` : 'not in this studio’s routes'}>{r?.name || a.route}</Chip>
          {(a.takes || 1) > 1 && <Chip>{a.takes} takes</Chip>}
          {a.done ? <Chip tone="leaf">ran in v{a.done}</Chip> : <Chip tone="amber">queued</Chip>}
          <span className="text-ink-faint">added {when(a.added)}</span>
        </div>
        {a.prompt && <p className="mt-0.5 line-clamp-2 font-mono text-[11px] text-ink-muted">{a.prompt}</p>}
        {a.delivery && <p className="mt-0.5 text-[11px] text-ink-muted">Delivery: {a.delivery}</p>}
        {a.note && <p className="mt-0.5 text-[11px] text-ink-muted">Note: {a.note}</p>}
      </div>
      <div className="flex items-center gap-1">
        <span className="font-mono text-[11px] text-ink-muted" title="The page's estimate; the runner re-checks">
          {est != null ? `est. ${usd(est)}` : 'no est.'}
        </span>
        {editable && !a.done && (
          <button type="button" onClick={() => setEditing(true)} aria-label={`Change the request ${a.id}`} title="Change"
            className="rounded p-1 text-ink-faint hover:bg-muted hover:text-ink">
            <Pencil size={13} />
          </button>
        )}
        {editable && (
          <button type="button" onClick={() => update((e) => dropAsk(e, a.id))} aria-label={`Remove the request ${a.id}`} title="Remove"
            className="rounded p-1 text-ink-faint hover:bg-muted hover:text-cinnabar">
            <Trash2 size={13} />
          </button>
        )}
      </div>
    </div>
  );
}
