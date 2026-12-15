// Spend (the budget against what was spent): the version's journal of paid requests (journal/spend.json) summed by
// model and by account, against the budgets its production.json set. Read when opened; nothing is sent anywhere.
import { ChevronDown, ChevronRight } from 'lucide-react';
import { useEffect, useState } from 'react';
import { api } from '../api';
import type { FilmView } from '../types';
import { cx } from '../util';

interface Row { route?: string; unit?: string; amount?: number; state?: string; price_is_estimate?: boolean; confirmed?: boolean; request_id?: string }
interface Production { budgets?: Record<string, number>; budget_usd?: number }

const PAID = new Set(['accepted', 'paid', 'charged', 'done', 'succeeded']);
const money = (unit: string) => unit.endsWith('_usd');
const fmt = (unit: string, n: number) =>
  money(unit) ? `$${n.toFixed(2)}` : unit.endsWith('_seconds') ? `${Math.round(n)} s` : `${Math.round(n * 100) / 100} ${unit.replace(/_/g, ' ')}`;
const account = (unit: string) => unit.replace(/_(usd|credits|seconds)$/, '').replace(/_/g, ' ');
// the departments a request's kind (request_id "kind:target") belongs to
const DEPT: Record<string, string> = { image: 'Key frames', sheet: 'Cast sheets', video: 'Animation', speech: 'Dialogue', voice: 'Dialogue', music: 'Music', score: 'Music' };

export function Spend({ view }: { view: FilmView }) {
  const [open, setOpen] = useState(false);
  const [rows, setRows] = useState<Row[] | null>(null);
  const [prod, setProd] = useState<Production | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    if (!open || rows) return;
    let alive = true;
    const read = (key: string) => api.record(view.area, view.film, key, view.version).then((t) => JSON.parse(t)).catch(() => null);
    Promise.all([read('journal/spend.json'), read('production.json')]).then(([s, p]) => {
      if (!alive) return;
      if (!Array.isArray(s)) setErr('This version keeps no journal of paid requests.');
      setRows(Array.isArray(s) ? s : []);
      setProd(p && typeof p === 'object' ? p : null);
    });
    return () => {
      alive = false;
    };
  }, [open, rows, view.area, view.film, view.version]);

  const paid = (rows || []).filter((r) => PAID.has(String(r.state)) && typeof r.amount === 'number');
  const other = (rows || []).filter((r) => !PAID.has(String(r.state)));
  const byUnit = new Map<string, number>();
  const byRoute = new Map<string, { unit: string; n: number; sum: number }>();
  for (const r of paid) {
    const u = r.unit || '?';
    byUnit.set(u, (byUnit.get(u) || 0) + r.amount!);
    const k = r.route || '?';
    const x = byRoute.get(k) || { unit: u, n: 0, sum: 0 };
    x.n++;
    x.sum += r.amount!;
    byRoute.set(k, x);
  }
  // by department and by shot: dollars only (other units do not add up with them)
  const stillShot = new Map(view.shots.flatMap((s) => s.stills.map((x) => [x.id, s.id] as const)));
  const byDept = new Map<string, number>();
  const byShot = new Map<string, number>();
  for (const r of paid) {
    if (!money(r.unit || '')) continue;
    const [kind, target = ''] = String(r.request_id || '').split(':');
    const d = DEPT[kind] || 'Other';
    byDept.set(d, (byDept.get(d) || 0) + r.amount!);
    const shot = stillShot.get(target) || (view.shots.some((s) => s.id === target) ? target : null);
    if (shot) byShot.set(shot, (byShot.get(shot) || 0) + r.amount!);
  }
  const shots = [...byShot].sort((a, b) => b[1] - a[1]);
  const usdTotal = [...byUnit].filter(([u]) => money(u)).reduce((a, [, n]) => a + n, 0);
  const estimated = paid.some((r) => r.price_is_estimate && !r.confirmed);
  const name = (id: string) => view.routes.find((r) => r.id === id)?.name || id;

  return (
    <section className="rounded-lg border border-hairline bg-surface">
      <button type="button" onClick={() => setOpen(!open)} aria-expanded={open}
        className="flex w-full items-center gap-2 px-4 py-2.5 text-left text-[13px] font-semibold">
        {open ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
        Spend
        <span className="font-normal text-ink-muted">· what this version's requests cost, against its budget</span>
      </button>
      {open && (
        <div className="space-y-3 border-t border-hairline px-4 py-3 text-[12px]">
          {!rows && !err && <p className="text-ink-faint">Reading the journal…</p>}
          {err && <p className="text-ink-muted">{err}</p>}
          {rows && !err && (
            <>
              <div className="space-y-2">
                {[...byUnit].map(([u, n]) => {
                  const b = prod?.budgets?.[u];
                  const pct = b ? Math.min(100, (n / b) * 100) : null;
                  return (
                    <div key={u}>
                      <div className="flex items-baseline justify-between gap-2">
                        <span className="font-semibold capitalize">{account(u)}</span>
                        <span className="font-mono">
                          {fmt(u, n)}{b != null ? <span className="text-ink-muted"> of {fmt(u, b)}</span> : null}
                        </span>
                      </div>
                      {pct != null && (
                        <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-muted" title={`${Math.round(pct)}% of the budget`}>
                          <div className={cx('h-full rounded-full', pct >= 100 ? 'bg-cinnabar' : pct >= 85 ? 'bg-amber' : 'bg-leaf')} style={{ width: `${pct}%` }} />
                        </div>
                      )}
                    </div>
                  );
                })}
                {!byUnit.size && <p className="text-ink-muted">Nothing was paid for in this version.</p>}
              </div>
              {usdTotal > 0 && (
                <p className="text-ink-muted">
                  In all <b className="text-ink">${usdTotal.toFixed(2)}</b>
                  {prod?.budget_usd != null ? <> of a ${prod.budget_usd.toFixed(2)} budget</> : null}
                  {estimated ? ' · from the price list, not the providers\' bills' : ''}.
                </p>
              )}
              {byDept.size > 1 && (
                <p className="flex flex-wrap gap-x-3 gap-y-1">
                  {[...byDept].sort((a, b) => b[1] - a[1]).map(([d, n]) => (
                    <span key={d}>{d} <b className="font-mono font-normal text-ink">${n.toFixed(2)}</b></span>
                  ))}
                </p>
              )}
              {byRoute.size > 0 && (
                <table className="w-full text-left">
                  <thead className="text-[11px] text-ink-faint">
                    <tr><th className="py-1 font-normal">Model</th><th className="py-1 text-right font-normal">Requests</th><th className="py-1 text-right font-normal">Spent</th></tr>
                  </thead>
                  <tbody className="divide-y divide-hairline">
                    {[...byRoute].sort((a, b) => b[1].sum - a[1].sum).map(([id, x]) => (
                      <tr key={id}>
                        <td className="py-1">{name(id)}</td>
                        <td className="py-1 text-right font-mono">{x.n}</td>
                        <td className="py-1 text-right font-mono">{fmt(x.unit, x.sum)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
              {shots.length > 0 && (
                <details>
                  <summary className="cursor-pointer text-ink-muted">
                    By shot: the dearest {shots.slice(0, 3).map(([id, n]) => `${id} $${n.toFixed(2)}`).join(', ')}
                  </summary>
                  <div className="mt-1.5 grid gap-x-4 gap-y-0.5 font-mono text-[11px] sm:grid-cols-4">
                    {shots.map(([id, n]) => <span key={id} className="flex justify-between"><span>{id}</span><span>${n.toFixed(2)}</span></span>)}
                  </div>
                </details>
              )}
              {other.length > 0 && (
                <p className="text-ink-muted">
                  Not counted: {other.length} request{other.length === 1 ? '' : 's'} that failed or whose outcome is unknown
                  ({[...new Set(other.map((r) => r.state || 'unknown'))].join(', ')}).
                </p>
              )}
            </>
          )}
        </div>
      )}
    </section>
  );
}
