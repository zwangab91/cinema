// A question in the page, in place of the browser's confirm() and prompt(): some places the site is shown (a sandboxed
// frame, such as the preview) refuse those. ask(text) resolves to '' on OK and null on Cancel; with { input } it shows a
// text field and resolves to what was typed.
import { useCallback, useState, type ReactNode } from 'react';

interface Question {
  text: string;
  ok: string;
  input?: string;
  resolve: (answer: string | null) => void;
}

export type Ask = (text: string, opts?: { ok?: string; input?: string }) => Promise<string | null>;

export function useAsk(): [Ask, ReactNode] {
  const [q, setQ] = useState<Question | null>(null);
  const [value, setValue] = useState('');
  const ask = useCallback<Ask>(
    (text, opts = {}) =>
      new Promise((resolve) => {
        setValue(opts.input ?? '');
        setQ({ text, ok: opts.ok || 'OK', input: opts.input, resolve });
      }),
    [],
  );
  const close = (answer: string | null) => {
    q?.resolve(answer);
    setQ(null);
  };
  const node = q && (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/30 p-4" onClick={() => close(null)}>
      <form role="dialog" aria-modal="true" className="w-full max-w-md rounded-xl border border-hairline bg-surface p-5 shadow-xl"
        onClick={(e) => e.stopPropagation()}
        onKeyDown={(e) => e.key === 'Escape' && close(null)}
        onSubmit={(e) => {
          e.preventDefault();
          if (q.input !== undefined && !value.trim()) return;
          close(q.input !== undefined ? value.trim() : '');
        }}>
        <p className="whitespace-pre-line text-[14px]">{q.text}</p>
        {q.input !== undefined && (
          <input autoFocus value={value} onChange={(e) => setValue(e.target.value)}
            className="mt-3 w-full rounded-md border border-hairline px-2.5 py-2 font-mono text-[13px] outline-none focus:border-ink-muted" />
        )}
        <div className="mt-4 flex justify-end gap-2">
          <button type="button" onClick={() => close(null)} className="rounded-md px-3 py-1.5 text-[13px] text-ink-muted hover:bg-muted">
            Cancel
          </button>
          <button type="submit" autoFocus={q.input === undefined}
            className="rounded-md bg-ink px-3 py-1.5 text-[13px] font-semibold text-canvas hover:bg-white">
            {q.ok}
          </button>
        </div>
      </form>
    </div>
  );
  return [ask, node];
}
