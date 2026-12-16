// 03 Key frames › Contact sheet: every key frame of the version on one sheet, to compare the look across shots, with
// one filter (by verdict), its own or the step's.
import { useState } from 'react';
import { media } from '../api';
import type { Edits, FilmView, Verdict } from '../types';
import { cx, VERDICT_STYLE } from '../util';

export function Frames({ view, edits, onOpenShot, only: given }: {
  view: FilmView; edits: Edits; onOpenShot: (id: string) => void; only?: 'all' | Verdict | 'noted';
}) {
  const [own, setOnly] = useState<'all' | Verdict | 'noted'>('all');
  const only = given ?? own;
  const items = view.shots.flatMap((s) => s.stills.map((st) => ({ s, st })));
  const shown = items.filter(({ s }) => {
    const e = edits.shots[s.id];
    if (only === 'all') return true;
    if (only === 'noted') return !!(e?.note || e?.marks?.length);
    return e?.verdict === only;
  });
  return (
    <div className="space-y-3">
      {!given && <div className="flex flex-wrap items-center gap-2 text-[12px]">
        {(['all', 'noted', 'keep', 'fix', 'retake'] as const).map((k) => (
          <button key={k} type="button" onClick={() => setOnly(k)}
            className={cx('rounded-full border px-2.5 py-1', only === k ? 'border-ink bg-ink text-canvas' : 'border-hairline bg-surface text-ink-muted hover:bg-muted')}>
            {k === 'all' ? `All (${items.length})` : k === 'noted' ? 'With notes' : VERDICT_STYLE[k].label}
          </button>
        ))}
      </div>}
      <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fill, minmax(220px, 1fr))' }}>
        {shown.map(({ s, st }) => {
          const v = edits.shots[s.id]?.verdict;
          return (
            <button key={st.key} type="button" onClick={() => onOpenShot(s.id)}
              className="group overflow-hidden rounded-md border border-hairline bg-surface text-left hover:border-ink-muted">
              <div className="relative aspect-video bg-black">
                <img src={media(st.url)} alt={st.id} loading="lazy" className="h-full w-full object-cover" />
                {v && <span className={cx('absolute left-1.5 top-1.5 h-2.5 w-2.5 rounded-full ring-2 ring-white', VERDICT_STYLE[v].dot)} />}
              </div>
              <div className="flex items-baseline justify-between px-2 py-1 text-[11px]">
                <span className="font-mono font-semibold">{st.id}</span>
                <span className="truncate pl-2 text-ink-faint">{st.route || ''}</span>
              </div>
            </button>
          );
        })}
      </div>
      {!shown.length && <p className="py-10 text-center text-ink-faint">No key frames match.</p>}
    </div>
  );
}
