// 01 Story › Screenplay: the screenplay (film/screenplay.md) as it reads, each shot's heading opening the shot and its time
// playing the film there, with the lines, cues and cast in that shot one click away; or the breakdown: one row per shot
// with its cast, line, atmosphere, ambience, effects and music, as a breakdown sheet lists them, and as CSV.
import { Download } from 'lucide-react';
import { Fragment, useEffect, useMemo, useState, type ReactNode } from 'react';
import { api } from '../api';
import type { FilmView, Shot } from '../types';
import { clock, cx } from '../util';
import { Empty } from './kit';
import type { StageProps } from './stage';

interface Links { lines: { id: string; speaker: string }[]; cues: string[]; cast: { id: string; name: string }[] }

/** What each shot holds: the lines heard in it, the cues that start in it (or play over its start), its cast. */
export function shotLinks(view: FilmView): Record<string, Links> {
  const out: Record<string, Links> = {};
  const inShot = (s: Shot, t: number) => t >= s.start - 1e-3 && t < s.start + s.dur - 1e-3;
  for (const s of view.shots) {
    const lines = view.voice.filter((l) => l.parts.some((x) => (x.shot ? x.shot === s.id : inShot(s, x.t)))).map((l) => ({ id: l.id, speaker: l.speaker }));
    const cues = view.cues.filter((c) => inShot(s, c.t0) || (c.t0 <= s.start && c.t1 > s.start)).map((c) => c.id);
    const cast = view.cast
      .filter((c) => c.shots.includes(s.id) || (c.tagged || []).includes(s.id) || c.lines.some((id) => lines.some((l) => l.id === id)))
      .map((c) => ({ id: c.id, name: c.name }));
    out[s.id] = { lines, cues, cast };
  }
  return out;
}

const effectNames = (s: Shot) => [...new Set(s.effects.map((e) => (Array.isArray(e) ? String(e[0]) : String(e))))];
const plain = (x: string) => x.replace(/_/g, ' ');

/** The breakdown sheet as CSV: one row per shot. */
export function breakdownCsv(view: FilmView, links: Record<string, Links>): string {
  const rows: string[][] = [['Shot', 'Act', 'In', 'Seconds', 'Cast', 'Line', 'Atmosphere', 'Ambience', 'Effects', 'Music', 'Camera']];
  for (const s of view.shots) {
    const k = links[s.id];
    rows.push([s.id, s.act, clock(s.start), s.dur.toFixed(1), k.cast.map((c) => c.name).join('; '), k.lines.map((l) => `${l.id} (${l.speaker})`).join('; '),
      s.atmosphere.map(plain).join('; '), s.ambience.map(plain).join('; '), effectNames(s).map(plain).join('; '), k.cues.join('; '), s.camera || '']);
  }
  const cell = (v: string) => (/[",\n]/.test(v) ? `"${v.replace(/"/g, '""')}"` : v);
  return '﻿' + rows.map((r) => r.map(cell).join(',')).join('\r\n') + '\r\n';
}

/** **bold** and *italic* in a line of the screenplay, as React nodes (no HTML is read from the record). */
function inline(text: string): ReactNode[] {
  const out: ReactNode[] = [];
  const re = /\*\*([^*]+)\*\*|\*([^*]+)\*/g;
  let at = 0;
  let m: RegExpExecArray | null;
  while ((m = re.exec(text))) {
    if (m.index > at) out.push(text.slice(at, m.index));
    out.push(m[1] ? <b key={m.index}>{m[1]}</b> : <i key={m.index} className="text-ink-muted">{m[2]}</i>);
    at = m.index + m[0].length;
  }
  if (at < text.length) out.push(text.slice(at));
  return out;
}

interface Block { kind: 'title' | 'act' | 'shot' | 'quote' | 'para'; text: string; shot?: string }

export function parseScreenplay(md: string): Block[] {
  const out: Block[] = [];
  let para: string[] = [];
  let quote: string[] = [];
  const flush = () => {
    if (para.length) out.push({ kind: 'para', text: para.join('\n') });
    if (quote.length) out.push({ kind: 'quote', text: quote.join('\n') });
    para = [];
    quote = [];
  };
  for (const raw of md.replace(/\r/g, '').split('\n')) {
    const l = raw.replace(/\s+$/, '');
    if (!l.trim()) { flush(); continue; }
    const h = l.match(/^(#{1,3})\s+(.*)$/);
    if (h) {
      flush();
      const shot = h[1] === '###' ? h[2].split('·')[0].trim() : undefined;
      out.push({ kind: h[1] === '#' ? 'title' : h[1] === '##' ? 'act' : 'shot', text: h[2], shot });
      continue;
    }
    if (l.startsWith('>')) {
      if (para.length) { out.push({ kind: 'para', text: para.join('\n') }); para = []; }
      quote.push(l.replace(/^>\s?/, ''));
    } else {
      if (quote.length) { out.push({ kind: 'quote', text: quote.join('\n') }); quote = []; }
      para.push(l);
    }
  }
  flush();
  return out;
}

export function Script(p: StageProps) {
  const { view, openShot, filmAt, openStage } = p;
  const [md, setMd] = useState<string | null>(null);
  const [err, setErr] = useState(false);
  const [mode, setMode] = useState<'script' | 'breakdown'>('script');
  useEffect(() => {
    let alive = true;
    setMd(null);
    setErr(false);
    api.record(view.area, view.film, 'film/screenplay.md', view.version)
      .then((t) => alive && setMd(t))
      .catch(() => alive && setErr(true));
    return () => {
      alive = false;
    };
  }, [view.area, view.film, view.version]);
  const links = useMemo(() => shotLinks(view), [view]);
  const blocks = useMemo(() => (md ? parseScreenplay(md) : []), [md]);
  const byId = useMemo(() => Object.fromEntries(view.shots.map((s) => [s.id, s])), [view.shots]);
  const chip = 'rounded-full border border-hairline px-2 py-0.5 text-[11px] hover:bg-muted';
  const download = () => {
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([breakdownCsv(view, links)], { type: 'text/csv' }));
    a.download = `${view.film}-v${view.version}-breakdown.csv`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  };
  const tally = (pick: (s: Shot) => string[]) => {
    const n: Record<string, number> = {};
    for (const s of view.shots) for (const x of pick(s)) n[x] = (n[x] || 0) + 1;
    return Object.entries(n).sort((a, b) => b[1] - a[1]);
  };

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        {(['script', 'breakdown'] as const).map((m) => (
          <button key={m} type="button" aria-pressed={mode === m} onClick={() => setMode(m)}
            className={cx('rounded-full border px-3 py-1 text-[12px]', mode === m ? 'border-ink bg-ink text-white' : 'border-hairline hover:bg-muted')}>
            {m === 'script' ? 'Screenplay' : 'Breakdown'}
          </button>
        ))}
        {mode === 'breakdown' && (
          <button type="button" onClick={download}
            className="ml-auto inline-flex items-center gap-1 rounded-md border border-hairline bg-surface px-2 py-1 text-[11px] font-semibold hover:bg-muted">
            <Download size={12} /> Breakdown (.csv)
          </button>
        )}
      </div>

      {mode === 'script' && (err ? <Empty>This version keeps no screenplay.</Empty> : !md ? (
        <p className="text-[12px] text-ink-faint">Reading the screenplay…</p>
      ) : (
        <article className="mx-auto max-w-[760px] space-y-2.5 rounded-lg border border-hairline bg-surface px-6 py-5 text-[14px] leading-relaxed">
          {blocks.map((b, i) => {
            if (b.kind === 'title') return <h3 key={i} className="font-display text-2xl font-semibold">{b.text}</h3>;
            if (b.kind === 'act') return <h4 key={i} className="pt-4 font-display text-lg font-semibold">{b.text}</h4>;
            if (b.kind === 'quote') return (
              <blockquote key={i} className="border-l-2 border-cinnabar/60 pl-3">
                {b.text.split('\n').map((l, j) => <p key={j}>{inline(l)}</p>)}
              </blockquote>
            );
            if (b.kind === 'para') return <p key={i}>{b.text.split('\n').map((l, j) => <Fragment key={j}>{j > 0 && <br />}{inline(l)}</Fragment>)}</p>;
            const s = b.shot ? byId[b.shot] : undefined;
            const k = s ? links[s.id] : undefined;
            return (
              <div key={i} className="flex flex-wrap items-center gap-1.5 border-t border-hairline pt-3">
                {s ? (
                  <>
                    <button type="button" onClick={() => openShot(s.id)} className="font-mono text-[13px] font-semibold hover:text-cinnabar" title="Open the shot">{s.id}</button>
                    <button type="button" onClick={() => filmAt(s.start)} className="font-mono text-[12px] text-ink-muted hover:text-cinnabar" title="Watch from here">
                      {clock(s.start)} · {s.dur.toFixed(1)} s
                    </button>
                    {k?.lines.map((l) => (
                      <button key={l.id} type="button" className={chip} onClick={() => openStage('voice', l.id)} title="This line in Sound">Line {l.id}</button>
                    ))}
                    {k?.cues.map((c) => (
                      <button key={c} type="button" className={chip} onClick={() => openStage('score', c)} title="This cue in Sound">♪ {c}</button>
                    ))}
                    {k?.cast.map((c) => (
                      <button key={c.id} type="button" className={chip} onClick={() => openStage('cast', c.id)} title="In Cast & Look">{c.name}</button>
                    ))}
                  </>
                ) : <span className="font-mono text-[13px] font-semibold">{b.text}</span>}
              </div>
            );
          })}
        </article>
      ))}

      {mode === 'breakdown' && (
        <div className="space-y-3">
          <div className="grid gap-2 sm:grid-cols-3">
            {([['Atmosphere', (s: Shot) => s.atmosphere], ['Ambience', (s: Shot) => s.ambience], ['Effects', effectNames]] as const).map(([label, pick]) => (
              <div key={label} className="rounded-lg border border-hairline bg-surface p-2.5">
                <div className="mb-1 text-[11px] font-semibold uppercase tracking-wide text-ink-muted">{label}</div>
                <div className="flex flex-wrap gap-1">
                  {tally(pick).map(([x, n]) => <span key={x} className="rounded bg-muted px-1.5 py-0.5 text-[11px]">{plain(x)} <span className="text-ink-faint">×{n}</span></span>)}
                </div>
              </div>
            ))}
          </div>
          <div className="overflow-x-auto rounded-lg border border-hairline bg-surface">
            <table className="w-full min-w-[860px] text-left text-[12px]">
              <thead className="border-b border-hairline text-[11px] text-ink-muted">
                <tr>{['Shot', 'In', 'Cast', 'Line', 'Atmosphere', 'Ambience', 'Effects', 'Music'].map((h) => <th key={h} className="px-2 py-1.5 font-semibold">{h}</th>)}</tr>
              </thead>
              <tbody className="divide-y divide-hairline">
                {view.shots.map((s) => {
                  const k = links[s.id];
                  return (
                    <tr key={s.id} className="align-top">
                      <td className="px-2 py-1"><button type="button" onClick={() => openShot(s.id)} className="font-mono font-semibold hover:text-cinnabar">{s.id}</button></td>
                      <td className="px-2 py-1 font-mono text-ink-muted">{clock(s.start)}</td>
                      <td className="px-2 py-1">{k.cast.map((c) => c.name).join(', ')}</td>
                      <td className="px-2 py-1">{k.lines.map((l) => l.id).join(', ')}</td>
                      <td className="px-2 py-1 text-ink-muted">{s.atmosphere.map(plain).join(', ')}</td>
                      <td className="px-2 py-1 text-ink-muted">{s.ambience.map(plain).join(', ')}</td>
                      <td className="px-2 py-1 text-ink-muted">{effectNames(s).map(plain).join(', ')}</td>
                      <td className="px-2 py-1">{k.cues.join(', ')}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
