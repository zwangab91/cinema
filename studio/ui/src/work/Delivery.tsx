// Delivery: what to hand over (the deliverables, each where it is made or downloaded), and the check (QC) of the
// render's picture and sound against common delivery specs. The sound is decoded in this browser at 24 kHz and
// measured as BS.1770 / EBU R128 do (loudness.ts); nothing is uploaded.
import { ArrowRight, Check, ChevronDown, ChevronRight, Download, LoaderCircle, X } from 'lucide-react';
import { useState } from 'react';
import { media } from '../api';
import { measure, SPECS, verdict, type Loudness } from '../loudness';
import type { FilmView } from '../types';
import type { Stage } from '../util';
import { bytes, clock, cx } from '../util';

const RATE = 24000;

export function Delivery({ view, openStage }: { view: FilmView; openStage: (stage: Stage, item?: string | null) => void }) {
  const renders = view.renders.filter((r) => r.kind === 'video' || /\.(mp4|mov|webm)$/i.test(r.key));
  const [open, setOpen] = useState(false);
  const [pick, setPick] = useState(renders[0]?.key || '');
  const [state, setState] = useState<'idle' | 'busy' | 'done' | 'error'>('idle');
  const [l, setL] = useState<Loudness | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const r = renders.find((x) => x.key === pick);

  const run = async () => {
    if (!r) return;
    setState('busy');
    setErr(null);
    try {
      const buf = await (await fetch(media(r.url))).arrayBuffer();
      const ctx = new OfflineAudioContext(2, RATE, RATE);
      const audio = await ctx.decodeAudioData(buf);
      const ch = Array.from({ length: Math.min(2, audio.numberOfChannels) }, (_, i) => audio.getChannelData(i));
      setL(measure(ch, audio.sampleRate));
      setState('done');
    } catch (e) {
      setErr(`Could not read the render's sound here (${(e as Error).message || 'unknown error'}).`);
      setState('error');
    }
  };

  const [w, h] = view.size || [0, 0];
  return (
    <section className="rounded-lg border border-hairline bg-surface">
      <button type="button" onClick={() => setOpen(!open)} aria-expanded={open}
        className="flex w-full items-center gap-2 px-4 py-2.5 text-left text-[13px] font-semibold">
        {open ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
        Delivery
        <span className="font-normal text-ink-muted">· what to hand over, and the render's loudness against delivery specs</span>
      </button>
      {open && (
        <div className="space-y-3 border-t border-hairline px-4 py-3 text-[12px]">
          <Deliverables view={view} openStage={openStage} />
          <div className="text-[11px] font-semibold uppercase tracking-wide text-ink-faint">Loudness check</div>
          {!renders.length ? <p className="text-ink-muted">This version has no render to check.</p> : (
            <>
              <div className="flex flex-wrap items-center gap-2">
                {renders.length > 1 && (
                  <select value={pick} onChange={(e) => { setPick(e.target.value); setState('idle'); setL(null); }} aria-label="Render"
                    className="max-w-full rounded-md border border-hairline bg-surface px-2 py-1 font-mono text-[11px]">
                    {renders.map((x) => <option key={x.key} value={x.key}>{x.name || x.key}</option>)}
                  </select>
                )}
                <button type="button" onClick={run} disabled={state === 'busy'}
                  className="inline-flex items-center gap-1.5 rounded-md bg-ink px-3 py-1 text-[12px] font-semibold text-white hover:bg-black disabled:opacity-40">
                  {state === 'busy' && <LoaderCircle size={13} className="animate-spin" />}
                  {state === 'busy' ? 'Measuring…' : l ? 'Measure again' : 'Measure loudness'}
                </button>
                <span className="text-ink-faint">
                  {w && h ? `${w}×${h}` : ''}{view.fps ? ` · ${view.fps} fps` : ''}{view.duration ? ` · ${clock(view.duration)}` : ''}
                  {r?.bytes ? ` · ${bytes(r.bytes)}` : ''}
                </span>
              </div>
              {err && <p className="text-cinnabar">{err}</p>}
              {l && (
                <>
                  <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                    <Stat label="Loudness" value={l.integrated != null ? `${l.integrated.toFixed(1)} LUFS` : '—'} />
                    <Stat label="Range" value={l.range != null ? `${l.range.toFixed(1)} LU` : '—'} />
                    <Stat label="Highest sample" value={l.peak != null ? `${l.peak.toFixed(1)} dBFS` : '—'} />
                    <Stat label="Loudest 3 s" value={l.shortTermMax != null ? `${l.shortTermMax.toFixed(1)} LUFS` : '—'} />
                  </div>
                  <table className="w-full text-left">
                    <thead className="text-[11px] text-ink-faint">
                      <tr><th className="py-1 font-normal">Spec</th><th className="py-1 font-normal">Loudness</th><th className="py-1 font-normal">Peak</th></tr>
                    </thead>
                    <tbody className="divide-y divide-hairline">
                      {SPECS.map((s) => {
                        const v = verdict(l, s);
                        return (
                          <tr key={s.id} title={s.note}>
                            <td className="py-1">{s.name}</td>
                            <td className="py-1"><Pass ok={v.loud} text={`${s.target} ±${s.tolerance} LUFS`} /></td>
                            <td className="py-1"><Pass ok={v.peak} text={`≤ ${s.maxPeak} dB`} /></td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                  <p className="text-[11px] text-ink-faint">
                    Measured in this browser at 24 kHz, so the highest sample can read a little low and is not true peak.
                    Netflix measures the dialogue only; this is the whole mix, so read that row as a guide.
                  </p>
                </>
              )}
            </>
          )}
        </div>
      )}
    </section>
  );
}

/** The usual hand-over, each made where its department works: a link to download it, or to the place it is made. */
function Deliverables({ view, openStage }: { view: FilmView; openStage: (stage: Stage, item?: string | null) => void }) {
  const master = view.renders.find((r) => r.kind === 'video' || /\.(mp4|mov|webm)$/i.test(r.key));
  const rows: { what: string; file: string; note: string; go: () => void; where: string; href?: string }[] = [
    { what: 'Picture and sound master', file: master ? master.name || master.key : '—', note: master?.bytes ? bytes(master.bytes) : 'no render in this version',
      go: () => openStage('screening'), where: '06 Watch', href: master ? media(master.url) : undefined },
    { what: 'Subtitles', file: '.srt', note: 'checked against reading speed and line length, lines broken to fit',
      go: () => openStage('subtitles'), where: '05 Sound › Subtitles' },
    { what: 'Music cue sheet', file: '.csv', note: `${view.cues.length} cue${view.cues.length === 1 ? '' : 's'}, with the model and the terms of each`,
      go: () => openStage('score'), where: '05 Sound › Music' },
    { what: 'Edit decision list', file: '.edl, .otio', note: 'the cut for an editor\'s tools', go: () => openStage('screening'), where: '06 Watch › Tracks › Export' },
    { what: 'Colour grades', file: '.ccc', note: 'ASC CDL, one per graded shot', go: () => openStage('cast'), where: '02 Cast & Look › The look' },
    { what: 'Script breakdown', file: '.csv', note: 'shot by shot: cast, lines, cues, sound', go: () => openStage('script'), where: '01 Story › Screenplay' },
  ];
  return (
    <div>
      <div className="mb-1 text-[11px] font-semibold uppercase tracking-wide text-ink-faint">Deliverables</div>
      <table className="w-full text-left">
        <tbody className="divide-y divide-hairline">
          {rows.map((r) => (
            <tr key={r.what}>
              <td className="py-1.5 pr-2 font-semibold">{r.what}</td>
              <td className="py-1.5 pr-2 font-mono text-[11px] text-ink-muted">{r.file}</td>
              <td className="hidden py-1.5 pr-2 text-ink-faint sm:table-cell">{r.note}</td>
              <td className="py-1.5 text-right">
                {r.href && (
                  <a href={r.href} download className="mr-2 inline-flex items-center gap-1 text-ink-muted hover:text-cinnabar">
                    <Download size={12} /> Download
                  </a>
                )}
                <button type="button" onClick={r.go} className="inline-flex items-center gap-1 whitespace-nowrap text-ink-muted hover:text-cinnabar">
                  {r.where} <ArrowRight size={12} />
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-md border border-hairline bg-canvas px-2.5 py-1.5">
      <div className="text-[10px] uppercase tracking-wide text-ink-faint">{label}</div>
      <div className="font-mono text-[13px]">{value}</div>
    </div>
  );
}

function Pass({ ok, text }: { ok: boolean | null; text: string }) {
  return (
    <span className={cx('inline-flex items-center gap-1 font-mono text-[11px]', ok == null ? 'text-ink-faint' : ok ? 'text-leaf' : 'text-cinnabar')}>
      {ok == null ? '—' : ok ? <Check size={12} /> : <X size={12} />} {text}
    </span>
  );
}
