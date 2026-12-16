// Subtitles: the film's subtitle file (film/subtitles.srt) as a list, each title checked against common timed-text
// limits (reading speed, time on screen, characters a line), with a jump to that moment and a download whose long
// English lines are broken in two, as subtitle deliveries expect.
import { Download } from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import { api } from '../api';
import { clock, cx } from '../util';
import { Chip, Empty } from './kit';
import type { StageProps } from './stage';

interface Title { n: number; t0: number; t1: number; lines: string[] }

const CJK = /[㐀-鿿豈-﫿]/;
// common limits (as in widely used timed-text style guides): reading speed in characters a second, characters a line,
// and how long a title stays on screen
const LIMIT = { cjkCps: 9, latinCps: 20, cjkLine: 16, latinLine: 42, minDur: 5 / 6, maxDur: 7 };

export function parseSrt(text: string): Title[] {
  const at = (s: string) => {
    const m = s.trim().match(/^(\d+):(\d\d):(\d\d)[,.](\d{1,3})$/);
    return m ? +m[1] * 3600 + +m[2] * 60 + +m[3] + +m[4].padEnd(3, '0') / 1000 : NaN;
  };
  const out: Title[] = [];
  for (const block of text.replace(/\r/g, '').split(/\n\s*\n/)) {
    const rows = block.split('\n').filter((x) => x.trim() !== '');
    const i = rows.findIndex((r) => r.includes('-->'));
    if (i < 0) continue;
    const [a, b] = rows[i].split('-->');
    const t0 = at(a), t1 = at(b.trim().split(/\s/)[0]);
    if (isNaN(t0) || isNaN(t1)) continue;
    out.push({ n: out.length + 1, t0, t1, lines: rows.slice(i + 1) });
  }
  return out;
}

const LEADS = new Set(['and', 'but', 'or', 'nor', 'so', 'yet', 'to', 'of', 'in', 'on', 'at', 'from', 'with', 'by', 'for', 'when', 'who', 'that', 'which', 'as', 'like', 'than']);

/** An English line longer than a line may be, broken in two as subtitlers do: near the middle, after punctuation where
 *  there is some, else before a conjunction or preposition, both halves within the limit where they can be. */
export function breakLine(l: string, max = LIMIT.latinLine): string[] {
  if (l.length <= max || CJK.test(l)) return [l];
  let best = -1;
  let cost = Infinity;
  for (let i = 1; i < l.length - 1; i++) {
    if (l[i] !== ' ') continue;
    const a = l.slice(0, i).trimEnd();
    const b = l.slice(i + 1).trimStart();
    let c = Math.abs(a.length - b.length) / 2;
    if (/[,;:—–-]$/.test(a)) c -= 12;
    else if (LEADS.has(b.split(' ')[0].toLowerCase())) c -= 6;
    if (Math.min(a.length, b.length) < 12) c += 8; // no stub of a line
    if (a.length > max || b.length > max) c += 100;
    if (/^[—–-]/.test(b)) c += 50; // never start a line with a dash
    if (c < cost) {
      cost = c;
      best = i;
    }
  }
  return best < 0 ? [l] : [l.slice(0, best).trimEnd(), l.slice(best + 1).trimStart()];
}

/** The subtitle file as delivered: numbered from 1, long English lines broken in two. */
export function toSrt(titles: Title[]): string {
  const ts = (t: number) => {
    const ms = Math.round(t * 1000);
    const p = (n: number, w = 2) => String(n).padStart(w, '0');
    return `${p(Math.floor(ms / 3600000))}:${p(Math.floor(ms / 60000) % 60)}:${p(Math.floor(ms / 1000) % 60)},${p(ms % 1000, 3)}`;
  };
  return titles.map((t, i) => [i + 1, `${ts(t.t0)} --> ${ts(t.t1)}`, ...t.lines.flatMap((l) => breakLine(l))].join('\n')).join('\n\n') + '\n';
}

/** What a title breaks: too fast to read, too short or long on screen, a line too long. */
export function problems(t: Title): string[] {
  const dur = t.t1 - t.t0;
  const out: string[] = [];
  const cjk = t.lines.filter((l) => CJK.test(l));
  const latin = t.lines.filter((l) => !CJK.test(l));
  const count = (ls: string[], cj: boolean) => ls.join('').replace(cj ? /[\s\p{P}]/gu : /\s+/g, cj ? '' : ' ').trim().length;
  if (dur > 0 && cjk.length && count(cjk, true) / dur > LIMIT.cjkCps) out.push(`Chinese too fast (${(count(cjk, true) / dur).toFixed(1)} chars/s)`);
  if (dur > 0 && latin.length && count(latin, false) / dur > LIMIT.latinCps) out.push(`English too fast (${(count(latin, false) / dur).toFixed(1)} chars/s)`);
  if (dur < LIMIT.minDur) out.push(`on screen ${dur.toFixed(2)} s`);
  if (dur > LIMIT.maxDur) out.push(`on screen ${dur.toFixed(1)} s`);
  if (cjk.some((l) => l.replace(/\s/g, '').length > LIMIT.cjkLine)) out.push(`Chinese line over ${LIMIT.cjkLine} characters`);
  if (latin.some((l) => breakLine(l).some((x) => x.length > LIMIT.latinLine))) out.push(`English too long for two lines`);
  return out;
}

export function Subtitles(p: StageProps) {
  const { view } = p;
  const [text, setText] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [only, setOnly] = useState(false);
  useEffect(() => {
    let alive = true;
    api.record(view.area, view.film, 'film/subtitles.srt', view.version)
      .then((t) => alive && setText(t))
      .catch(() => alive && setErr('This version keeps no subtitle file.'));
    return () => {
      alive = false;
    };
  }, [view.area, view.film, view.version]);
  const titles = useMemo(() => (text ? parseSrt(text) : []), [text]);
  const flagged = titles.filter((t) => problems(t).length);
  const shown = only ? flagged : titles;
  const download = () => {
    if (!titles.length) return;
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([toSrt(titles)], { type: 'text/plain' }));
    a.download = `${view.film}-v${view.version}.srt`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  };

  if (err) return <Empty>{err}</Empty>;
  if (!text) return <p className="text-[12px] text-ink-faint">Reading the subtitles…</p>;
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2 text-[12px]">
        <span className="text-ink-muted">
          {titles.length} titles{flagged.length ? <> · <b className="text-cinnabar">{flagged.length} to look at</b></> : ' · all within the usual limits'}
        </span>
        {flagged.length > 0 && (
          <button type="button" aria-pressed={only} onClick={() => setOnly(!only)}
            className={cx('rounded-full border px-2.5 py-0.5 text-[11px]', only ? 'border-ink bg-ink text-canvas' : 'border-hairline hover:bg-muted')}>
            Only those
          </button>
        )}
        <button type="button" onClick={download} title={`English lines over ${LIMIT.latinLine} characters are broken in two`}
          className="ml-auto inline-flex items-center gap-1 rounded-md border border-hairline bg-surface px-2 py-1 text-[11px] font-semibold hover:bg-muted">
          <Download size={12} /> .srt
        </button>
      </div>
      <ul className="divide-y divide-hairline rounded-lg border border-hairline bg-surface">
        {shown.map((t) => {
          const bad = problems(t);
          return (
            <li key={t.n} className="grid grid-cols-[88px_minmax(0,1fr)] gap-3 px-3 py-2">
              <button type="button" onClick={() => p.filmAt(t.t0)} title="Watch from here"
                className="self-start text-left font-mono text-[11px] text-ink-muted hover:text-cinnabar">
                {clock(t.t0)}<br />{(t.t1 - t.t0).toFixed(1)} s
              </button>
              <div className="min-w-0 space-y-0.5">
                {t.lines.map((l, i) => (
                  <p key={i} className={cx('text-[13px] leading-snug', CJK.test(l) ? 'font-display' : 'text-ink-muted')}>{l}</p>
                ))}
                {bad.length > 0 && <div className="flex flex-wrap gap-1 pt-0.5">{bad.map((b) => <Chip key={b} tone="amber">{b}</Chip>)}</div>}
              </div>
            </li>
          );
        })}
      </ul>
      <p className="text-[11px] text-ink-faint">
        Checked against common timed-text limits: Chinese up to {LIMIT.cjkCps} and English up to {LIMIT.latinCps} characters a second,
        a Chinese line up to {LIMIT.cjkLine} characters, English up to two lines of {LIMIT.latinLine} (the download breaks longer lines
        in two), {LIMIT.minDur.toFixed(2)}–{LIMIT.maxDur} s on screen.
      </p>
    </div>
  );
}
