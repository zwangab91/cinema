// Music & Mix: the score's cues on the film's timeline (with the dialogue under them), and a card per cue: its mood,
// the prompt as sent, tempo and key, its span and fades, its level, and its takes from every music model with their
// automatic ratings. A take plays alone, or is auditioned against the picture: the render muted, the take placed at the
// cue's span with its fades and level, and the voice parts in that span, kept in step with the video.
import { ChevronDown, ChevronRight, Clapperboard, Music2, RotateCcw, X } from 'lucide-react';
import { useEffect, useMemo, useRef, useState } from 'react';
import { media } from '../api';
import type { Cue, CueEdits, CueTake, FilmView, Media } from '../types';
import { clock, cx, setItem, usd, VERDICT_STYLE } from '../util';
import { Chip, Empty, NoteField, PageHead, Prompt, SectionTitle, UseTake, Verdicts } from './kit';
import { Retakes } from './Retake';
import type { StageProps } from './stage';
import { TakeRefs } from './TakeRefs';
import { useTakesOnOpen } from './takes';
import type { Takes } from './takes';

interface Span { id: string; t0: number; t1: number; fin: number; fout: number }
interface Part { key: string; url: string; t: number; dur: number; id: string }
interface Heard { cue: string; key: string; url: string; label: string }

const fmt = (n: number) => (Number.isInteger(n) ? String(n) : n.toFixed(2));
const db = (g: number) => `${g > 0 ? '+' : g < 0 ? '−' : ''}${fmt(Math.abs(g))} dB`;

/** The voice parts of the cut: from the lines (voice) when the view has them, else from the shots. */
function voiceParts(view: FilmView): Part[] {
  const seen = new Set<string>();
  const out: Part[] = [];
  const add = (p: Part) => {
    if (seen.has(p.key)) return;
    seen.add(p.key);
    out.push(p);
  };
  if (view.voice.length) for (const l of view.voice) for (const p of l.parts) add({ key: p.key, url: p.url, t: p.t, dur: p.dur, id: p.id });
  else for (const s of view.shots) for (const v of s.voice) add({ key: v.key, url: v.url, t: v.t, dur: v.dur, id: v.id });
  return out.sort((a, b) => a.t - b.t);
}

export function Music(p: StageProps) {
  const { view, edits, takes, item, setItem: setRouteItem } = p;
  useTakesOnOpen(takes);
  const spans: Span[] = view.cues.length
    ? view.cues.map((c) => ({ id: c.id, t0: c.t0, t1: c.t1, fin: c.fin, fout: c.fout }))
    : view.music.map((m) => ({ id: m.id, t0: m.t0, t1: m.t1, fin: 0, fout: 0 }));
  const parts = useMemo(() => voiceParts(view), [view]);
  const [sel, setSel] = useState<string | null>(item || null);
  const [heard, setHeard] = useState<Heard | null>(null);
  const [head, setHead] = useState<number | null>(null);
  const [seek, setSeek] = useState<{ t: number; n: number } | null>(null);
  const cards = useRef<Record<string, HTMLElement | null>>({});
  const panel = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (item) cards.current[item]?.scrollIntoView({ block: 'start', behavior: 'smooth' });
  }, [item]);
  const select = (id: string | null) => {
    setSel(id);
    setRouteItem(id);
  };
  const audition = (h: Heard) => {
    setHeard(h);
    setSel(h.cue);
    setTimeout(() => panel.current?.scrollIntoView({ block: 'start', behavior: 'smooth' }), 0);
  };
  const hc = heard ? view.cues.find((c) => c.id === heard.cue) : undefined;
  return (
    <div className="space-y-4">
      <PageHead title="Music & Mix"
        hint="The score's cues on the cut. Play a take alone, or audition it with the picture; use a take, set the cue's level, or request a retake.">
        <span className="text-[12px] text-ink-muted">{spans.length} cue{spans.length === 1 ? '' : 's'}</span>
      </PageHead>
      {spans.length > 0 && (
        <CueLane view={view} spans={spans} parts={parts} edits={edits.cues} sel={sel} head={head}
          onCue={(id) => {
            select(id);
            cards.current[id]?.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
          }}
          onSeek={(t) => (heard ? setSeek({ t, n: Date.now() }) : undefined)} />
      )}
      <div ref={panel} className="scroll-mt-20">
        {heard && hc && (
          <Audition key={`${heard.cue}:${heard.key}`} view={view} cue={hc} heard={heard} gain={edits.cues[hc.id]?.gain ?? hc.gain}
            parts={parts} seek={seek} onTime={setHead} onClose={() => {
              setHeard(null);
              setHead(null);
            }} />
        )}
      </div>
      {!view.cues.length ? (
        <Empty>
          {spans.length
            ? "This version's view has the cues' places but not their takes, prompts or levels (the score's records are missing, or the server is older)."
            : "This version's view has no score cues."}
        </Empty>
      ) : (
        <div className="space-y-2">
          {view.cues.map((c) => (
            <article key={c.id} ref={(el) => { cards.current[c.id] = el; }} className="scroll-mt-20">
              <CueCard c={c} p={p} open={sel === c.id} onToggle={() => select(sel === c.id ? null : c.id)} heard={heard}
                onAudition={audition} takes={takes} />
            </article>
          ))}
        </div>
      )}
    </div>
  );
}

function CueLane({ view, spans, parts, edits, sel, head, onCue, onSeek }: {
  view: FilmView; spans: Span[]; parts: Part[]; edits: Record<string, CueEdits>; sel: string | null; head: number | null;
  onCue: (id: string) => void; onSeek: (t: number) => void;
}) {
  const D = Math.max(view.duration, ...spans.map((s) => s.t1), 0.001);
  const pct = (x: number) => `${(Math.min(Math.max(x, 0), D) / D) * 100}%`;
  const ticks: number[] = [];
  const every = D > 600 ? 60 : D > 240 ? 30 : 10;
  for (let x = 0; x <= D; x += every) ticks.push(x);
  return (
    <div className="overflow-x-auto rounded-lg border border-hairline bg-surface">
      <div className="relative min-w-[720px] select-none">
        <div className="relative h-5 cursor-pointer border-b border-hairline bg-canvas"
          onClick={(e) => {
            const r = e.currentTarget.getBoundingClientRect();
            onSeek(((e.clientX - r.left) / r.width) * D);
          }}>
          {ticks.map((x) => (
            <span key={x} className="absolute top-0 h-full border-l border-hairline pl-1 font-mono text-[9px] leading-5 text-ink-faint" style={{ left: pct(x) }}>
              {clock(x).replace(/\.0$/, '')}
            </span>
          ))}
        </div>
        <div className="relative h-6 border-b border-hairline">
          {view.acts.map((a, i) => (
            <div key={a.id} title={`${a.zh} ${a.en}`}
              className={cx('absolute top-0 h-full truncate border-r border-white px-1.5 text-[10px] leading-6', i % 2 ? 'bg-muted text-ink-muted' : 'bg-[#E9E5DC] text-ink')}
              style={{ left: pct(a.start), width: pct(a.end - a.start) }}>
              {a.zh || a.en}
            </div>
          ))}
        </div>
        <div className="relative h-[58px] border-b border-hairline">
          {spans.map((s, i) => {
            const w = Math.max(s.t1 - s.t0, 0.001);
            const fi = Math.min(50, (s.fin / w) * 100);
            const fo = Math.min(50, (s.fout / w) * 100);
            const e = edits[s.id];
            const on = sel === s.id;
            const col = on ? '#18181B' : '#B7791F';
            return (
              <button key={s.id} type="button" onClick={() => onCue(s.id)} aria-pressed={on}
                title={`${s.id} · ${clock(s.t0)}–${clock(s.t1)}${s.fin ? ` · fade in ${fmt(s.fin)} s` : ''}${s.fout ? ` · fade out ${fmt(s.fout)} s` : ''}`}
                className={cx('absolute h-[24px] overflow-hidden rounded-[3px] border text-left text-[10px] font-semibold',
                  on ? 'border-ink text-white' : 'border-amber/40 text-ink')}
                style={{
                  left: pct(s.t0), width: `calc(${pct(w)} - 1px)`, top: i % 2 ? 30 : 4,
                  background: `linear-gradient(to right, ${col}22 0%, ${col}${on ? 'ee' : '40'} ${fi}%, ${col}${on ? 'ee' : '40'} ${100 - fo}%, ${col}22 100%)`,
                }}>
                <span className="px-1 leading-[22px]">{s.id}</span>
                {(e?.pick || e?.gain != null) && <span className="absolute right-0.5 top-0.5 h-1.5 w-1.5 rounded-full bg-leaf" />}
                {e?.verdict && <span className={cx('absolute bottom-0 left-0 right-0 h-[3px]', VERDICT_STYLE[e.verdict].dot)} />}
              </button>
            );
          })}
        </div>
        <div className="relative h-4" title="Dialogue">
          {parts.map((p) => (
            <span key={p.key} title={`${p.id} · ${clock(p.t)}`} className="absolute top-1 h-2 rounded-sm bg-ink-muted/50"
              style={{ left: pct(p.t), width: pct(p.dur) }} />
          ))}
          <span className="pointer-events-none absolute left-1 top-0 text-[9px] leading-4 text-ink-faint">dialogue</span>
        </div>
        {head != null && (
          <div className="pointer-events-none absolute top-0 bottom-0 z-10 w-px bg-cinnabar" style={{ left: pct(head) }}>
            <div className="-ml-[4px] h-2 w-[9px] rounded-b-sm bg-cinnabar" />
          </div>
        )}
      </div>
    </div>
  );
}

function CueCard({ c, p, open, onToggle, heard, onAudition, takes }: {
  c: Cue; p: StageProps; open: boolean; onToggle: () => void; heard: Heard | null; onAudition: (h: Heard) => void; takes: Takes;
}) {
  const { view, edits, editable, update } = p;
  const e = edits.cues[c.id];
  const set = (patch: Partial<CueEdits>) => update((x) => setItem(x, 'cues', c.id, patch));
  const chosen = c.takes.find((t) => t.chosen) || c.takes[0];
  const isUsed = (key: string) => (e?.pick ? false : chosen?.key === key);
  const pick = (key: string | undefined) => set({ pick: key && key !== chosen?.key ? key : undefined });
  const refs = takes.of(`music:${c.id}`);
  const using: (Media & { take?: string }) | undefined =
    (e?.pick && (c.takes.find((t) => t.key === e.pick) || refs.find((r) => r.key === e.pick))) || chosen;
  const gain = e?.gain ?? c.gain;
  const v = e?.verdict ? VERDICT_STYLE[e.verdict] : null;
  const asked = edits.asks.some((a) => a.kind === 'music' && a.target === c.id && !a.done);
  const hear = (t: Media & { take?: string }) =>
    onAudition({ cue: c.id, key: t.key, url: t.url, label: t.take || t.key.split('/').pop() || t.key });
  const own = new Set(c.takes.map((t) => t.key));
  return (
    <div className={cx('overflow-hidden rounded-lg border bg-surface', open ? 'border-ink-muted' : 'border-hairline')}>
      <div className="grid items-center gap-x-3 gap-y-1.5 px-3 py-2 md:grid-cols-[minmax(0,1fr)_minmax(200px,260px)_auto]">
        <button type="button" onClick={onToggle} aria-expanded={open} className="flex min-w-0 items-start gap-1.5 text-left">
          {open ? <ChevronDown size={14} className="mt-1 shrink-0 text-ink-faint" /> : <ChevronRight size={14} className="mt-1 shrink-0 text-ink-faint" />}
          <span className="min-w-0">
            <span className="flex flex-wrap items-baseline gap-x-2">
              <span className="font-mono text-[13px] font-semibold">{c.id}</span>
              {c.mood && <span className="truncate text-[13px]">{c.mood}</span>}
            </span>
            <span className="block font-mono text-[11px] text-ink-muted">
              {clock(c.t0)}–{clock(c.t1)} · {fmt(c.length || c.t1 - c.t0)} s{c.bpm ? ` · ${c.bpm} bpm` : ''}{c.key ? ` · ${c.key}` : ''} · {db(gain)}
              {c.fin || c.fout ? ` · fades ${fmt(c.fin)}/${fmt(c.fout)} s` : ''}
            </span>
          </span>
        </button>
        <div className="min-w-0">
          {using ? (
            <audio controls preload="none" src={media(using.url)} className="h-8 w-full" aria-label={`Play ${c.id} alone`} />
          ) : (
            <span className="text-[12px] text-ink-faint">No take</span>
          )}
        </div>
        <div className="flex flex-wrap items-center justify-end gap-1">
          {e?.pick && <Chip tone="leaf">take changed</Chip>}
          {e?.gain != null && <Chip tone="leaf">level {db(e.gain)}</Chip>}
          {asked && <Chip tone="amber">retake requested</Chip>}
          {v && <span className={cx('rounded-full border px-2 py-0.5 text-[11px] font-semibold', v.chip)}>{v.label}</span>}
          {using && (
            <button type="button" onClick={() => hear(using)}
              className={cx('inline-flex items-center gap-1 rounded-md px-2 py-1 text-[11px] font-semibold',
                heard?.cue === c.id && heard.key === using.key ? 'bg-cinnabar text-white' : 'bg-ink text-white hover:bg-black')}>
              <Clapperboard size={12} /> Audition with picture
            </button>
          )}
        </div>
      </div>
      {open && (
        <div className="grid gap-4 border-t border-hairline bg-canvas px-3 pb-4 pt-3 lg:grid-cols-[minmax(0,1fr)_320px]">
          <div className="min-w-0 space-y-4">
            <div className="rounded-md border border-hairline bg-surface p-3">
              <Prompt label="Prompt as sent" text={c.prompt} />
            </div>
            <section>
              <SectionTitle>Takes of this version ({c.takes.length})</SectionTitle>
              {!c.takes.length && <p className="text-[12px] text-ink-faint">None recorded.</p>}
              <ul className="divide-y divide-hairline rounded-md border border-hairline bg-surface">
                {c.takes.map((t) => (
                  <li key={t.key} className={cx('grid items-center gap-2 px-2 py-1.5 sm:grid-cols-[minmax(0,1fr)_220px_auto]', e?.pick === t.key && 'bg-leaf/5')}>
                    <TakeInfo t={t} />
                    <audio controls preload="none" src={media(t.url)} className="h-8 w-full" aria-label={`Play ${t.take} alone`} />
                    <div className="flex flex-wrap items-center justify-end gap-1">
                      <button type="button" onClick={() => hear(t)} title="Audition with picture"
                        className="inline-flex items-center gap-1 rounded-md border border-hairline px-1.5 py-0.5 text-[11px] hover:bg-muted">
                        <Clapperboard size={11} /> with picture
                      </button>
                      <UseTake inUse={isUsed(t.key)} picked={e?.pick === t.key} editable={editable} onUse={() => pick(t.key)} onUndo={() => pick(undefined)} />
                    </div>
                  </li>
                ))}
              </ul>
            </section>
            <section>
              <SectionTitle>Takes from other versions</SectionTitle>
              <TakeRefs view={view} takes={takes} slots={[`music:${c.id}`]} as="audio" skip={own} inUse={isUsed} picked={e?.pick}
                editable={editable} onPick={pick} />
              {refs.some((r) => !own.has(r.key)) && (
                <div className="mt-1.5 flex flex-wrap items-center gap-1 text-[11px] text-ink-muted">
                  <span>Audition with picture:</span>
                  {refs.filter((r) => !own.has(r.key)).slice(0, 12).map((r) => (
                    <button key={r.key} type="button" onClick={() => hear(r)} className="rounded border border-hairline bg-surface px-1.5 py-0.5 font-mono hover:bg-muted">
                      {r.take || r.key.split('/').pop()} v{r.version}
                    </button>
                  ))}
                </div>
              )}
            </section>
          </div>
          <aside className="space-y-3">
            <div className="space-y-3 rounded-md border border-hairline bg-surface p-3">
              <div>
                <div className="mb-1 flex items-center justify-between text-[11px] font-semibold uppercase tracking-wide text-ink-faint">
                  <span>Level</span>
                  <span className="font-mono normal-case text-ink">{db(gain)}</span>
                </div>
                <input type="range" min={-24} max={12} step={0.5} value={gain} disabled={!editable} aria-label={`Level of ${c.id} in dB`}
                  onChange={(ev) => {
                    const g = Number(ev.target.value);
                    set({ gain: g === c.gain ? undefined : g });
                  }} className="w-full" />
                <div className="flex justify-between text-[10px] text-ink-faint">
                  <span>−24 dB</span>
                  {e?.gain != null && editable ? (
                    <button type="button" onClick={() => set({ gain: undefined })} className="inline-flex items-center gap-0.5 hover:text-ink">
                      <RotateCcw size={10} /> back to {db(c.gain)}
                    </button>
                  ) : <span>this version: {db(c.gain)}</span>}
                  <span>+12 dB</span>
                </div>
              </div>
              <div>
                <div className="mb-1 text-[11px] font-semibold uppercase tracking-wide text-ink-faint">Verdict</div>
                <Verdicts value={e?.verdict} editable={editable} onChange={(x) => set({ verdict: x })} />
              </div>
              <NoteField label={`Note on ${c.id}`} value={e?.note} editable={editable} onChange={(x) => set({ note: x })}
                placeholder="Too busy under the line, the wrong mood, the cut point…" />
            </div>
            <Retakes view={view} edits={edits} update={update} editable={editable} kind="music" target={c.id} prompt={c.prompt}
              route={chosen?.route} label="Request a retake of this cue" />
          </aside>
        </div>
      )}
    </div>
  );
}

function TakeInfo({ t }: { t: CueTake }) {
  const rate = ([['score', t.score], ['mood', t.mood], ['fit', t.cueFit], ['chinese', t.chinese]] as [string, number | undefined][])
    .filter(([, n]) => n != null);
  return (
    <div className="min-w-0">
      <div className="flex flex-wrap items-center gap-1">
        <span className="font-mono text-[11px] font-semibold">{t.take}</span>
        {t.route && <Chip>{t.route}</Chip>}
        {t.from && <Chip title="Made in another version or film">{t.from}</Chip>}
        {t.cost != null && <Chip>{usd(t.cost)}</Chip>}
        {rate.map(([k, n]) => <Chip key={k} title="Automatic rating">{k} {fmt(n!)}</Chip>)}
      </div>
      {t.feels && <p className="mt-0.5 truncate text-[11px] italic text-ink-muted" title={t.feels}>{t.feels}</p>}
      {!!t.hears?.length && (
        <p className="mt-0.5 truncate text-[11px] text-ink-faint" title={t.hears.join(', ')}>hears: {t.hears.slice(0, 8).join(', ')}</p>
      )}
    </div>
  );
}

// ---------------------------------------------------------------- the audition
/** The level at film time x: the fades of the cue's span (linear), times its gain (a browser plays at most full level). */
function level(x: number, c: Cue, gainDb: number): number {
  if (x < c.t0 || x >= c.t1) return 0;
  const fin = c.fin > 0 ? Math.min(1, (x - c.t0) / c.fin) : 1;
  const fout = c.fout > 0 ? Math.min(1, (c.t1 - x) / c.fout) : 1;
  return Math.max(0, Math.min(1, Math.min(fin, fout) * 10 ** (gainDb / 20)));
}

function Audition({ view, cue, heard, gain, parts, seek, onTime, onClose }: {
  view: FilmView; cue: Cue; heard: Heard; gain: number; parts: Part[]; seek: { t: number; n: number } | null;
  onTime: (t: number) => void; onClose: () => void;
}) {
  const render = view.renders.find((r) => r.kind === 'video');
  const vid = useRef<HTMLVideoElement>(null);
  const mus = useRef<HTMLAudioElement>(null);
  const vox = useRef<Record<string, HTMLAudioElement | null>>({});
  const [music, setMusic] = useState(true);
  const [voice, setVoice] = useState(true);
  const inSpan = useMemo(() => parts.filter((p) => p.t < cue.t1 && p.t + p.dur > cue.t0), [parts, cue]);
  const live = useRef({ gain, music, voice });
  live.current = { gain, music, voice };

  // keep the take and the voice parts in step with the picture
  useEffect(() => {
    const v = vid.current;
    if (!v) return;
    let raf = 0;
    const place = (el: HTMLAudioElement | null, at: number, from: number, to: number, vol: number) => {
      if (!el) return;
      const x = v.currentTime;
      const want = x - at;
      const inside = x >= from && x < to && (!Number.isFinite(el.duration) || want < el.duration);
      el.volume = vol;
      el.playbackRate = v.playbackRate;
      if (inside && !v.paused) {
        if (Math.abs(el.currentTime - want) > 0.15) el.currentTime = Math.max(0, want);
        if (el.paused) el.play().catch(() => undefined);
      } else {
        if (!el.paused) el.pause();
        if (inside && Math.abs(el.currentTime - want) > 0.05) el.currentTime = Math.max(0, want);
      }
    };
    const sync = () => {
      const x = v.currentTime;
      const { gain: g, music: m, voice: s } = live.current;
      place(mus.current, cue.t0, cue.t0, cue.t1, m ? level(x, cue, g) : 0);
      for (const p of inSpan) place(vox.current[p.key], p.t, p.t, p.t + p.dur, s ? 1 : 0);
    };
    const loop = () => {
      sync();
      if (!v.paused) raf = requestAnimationFrame(loop);
    };
    const onPlay = () => {
      cancelAnimationFrame(raf);
      raf = requestAnimationFrame(loop);
    };
    const onStop = () => {
      cancelAnimationFrame(raf);
      sync();
    };
    const onTick = () => onTime(v.currentTime);
    const start = () => {
      if (v.currentTime < 0.01) v.currentTime = Math.max(0, cue.t0 - 1);
    };
    v.addEventListener('play', onPlay);
    v.addEventListener('pause', onStop);
    v.addEventListener('seeked', onStop);
    v.addEventListener('ratechange', onStop);
    v.addEventListener('ended', onStop);
    v.addEventListener('timeupdate', onTick);
    if (v.readyState >= 1) start();
    else v.addEventListener('loadedmetadata', start, { once: true });
    return () => {
      cancelAnimationFrame(raf);
      v.removeEventListener('play', onPlay);
      v.removeEventListener('pause', onStop);
      v.removeEventListener('seeked', onStop);
      v.removeEventListener('ratechange', onStop);
      v.removeEventListener('ended', onStop);
      v.removeEventListener('timeupdate', onTick);
      v.removeEventListener('loadedmetadata', start);
      mus.current?.pause();
      Object.values(vox.current).forEach((a) => a?.pause());
    };
  }, [cue, inSpan, onTime]);

  // a seek asked from the lane
  useEffect(() => {
    if (seek && vid.current) vid.current.currentTime = seek.t;
  }, [seek]);
  // a change of level or of what is heard applies at once, also while paused
  useEffect(() => {
    const v = vid.current;
    if (!v) return;
    if (mus.current) mus.current.volume = music ? level(v.currentTime, cue, gain) : 0;
    for (const p of inSpan) {
      const el = vox.current[p.key];
      if (el) el.volume = voice ? 1 : 0;
    }
  }, [gain, music, voice, cue, inSpan]);

  const goto = (t: number) => {
    if (vid.current) vid.current.currentTime = Math.max(0, t);
  };
  return (
    <section className="space-y-2 rounded-lg border border-ink-muted bg-surface p-3" aria-label={`Audition of ${heard.label} with picture`}>
      <div className="flex flex-wrap items-center gap-2">
        <Music2 size={15} className="text-cinnabar" />
        <h3 className="font-display text-lg font-semibold">Audition: {cue.id} · {heard.label}</h3>
        <span className="font-mono text-[11px] text-ink-muted">{clock(cue.t0)}–{clock(cue.t1)} · {db(gain)}</span>
        <button type="button" onClick={onClose} aria-label="Close the audition" className="ml-auto rounded p-1 text-ink-faint hover:bg-muted hover:text-ink">
          <X size={16} />
        </button>
      </div>
      <p className="rounded-md bg-amber/10 px-2.5 py-1.5 text-[12px] text-[#7a5212]">
        Not the final mix: ambience and effects are not in this audition. The picture is muted; you hear this take placed at the
        cue's span with its fades ({fmt(cue.fin)} s in, {fmt(cue.fout)} s out) and level, and the {inSpan.length} voice part
        {inSpan.length === 1 ? '' : 's'} in that span.{gain > 0 ? ' A level above 0 dB is heard at 0 dB here.' : ''}
      </p>
      {render ? (
        <div className="grid gap-3 lg:grid-cols-[minmax(0,1fr)_220px]">
          <video ref={vid} src={media(render.url)} muted controls playsInline preload="metadata"
            className="aspect-video w-full rounded-md bg-black" aria-label="The film, muted" />
          <div className="space-y-2 text-[12px]">
            <button type="button" onClick={() => goto(cue.t0 - 1)} className="w-full rounded-md border border-hairline px-2 py-1.5 text-left hover:bg-muted">
              From the cue's start ({clock(cue.t0)})
            </button>
            <button type="button" onClick={() => goto(cue.t1 - Math.max(6, cue.fout + 2))} className="w-full rounded-md border border-hairline px-2 py-1.5 text-left hover:bg-muted">
              Its last seconds and fade out
            </button>
            <label className="flex items-center gap-2"><input type="checkbox" checked={music} onChange={(e) => setMusic(e.target.checked)} /> Music</label>
            <label className="flex items-center gap-2"><input type="checkbox" checked={voice} onChange={(e) => setVoice(e.target.checked)} /> Voice</label>
            <p className="text-[11px] text-ink-faint">Use the video's own controls (or Tab to them) to play, pause and seek; the sound follows.</p>
          </div>
        </div>
      ) : (
        <div className="space-y-1">
          <p className="text-[12px] text-ink-faint">This version has no render to audition against; the take alone:</p>
          <audio controls preload="none" src={media(heard.url)} className="w-full" aria-label={`Play ${heard.label}`} />
        </div>
      )}
      {render && (
        <>
          <audio ref={mus} src={media(heard.url)} preload="auto" className="hidden" />
          {inSpan.map((p) => (
            <audio key={p.key} ref={(el) => { vox.current[p.key] = el; }} src={media(p.url)} preload="auto" className="hidden" />
          ))}
        </>
      )}
    </section>
  );
}
