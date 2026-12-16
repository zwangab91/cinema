// Sound › Music: the score's cues on the cut (with the dialogue under them), then each cue by act on the item card: the
// take in use (play it alone, or with the picture), its rating, "Use another take" and "Retake…"; mood, prompt, tempo,
// fades, level and the other ratings are in Details. "With picture" plays the render muted with the take placed at the
// cue's span, its fades and level (set it there while listening), and the voice parts in that span, in step.
import { Clapperboard, FileSpreadsheet, Music2, X } from 'lucide-react';
import { useEffect, useMemo, useRef, useState } from 'react';
import { media } from '../api';
import type { Cue, CueEdits, CueTake, Edits, FilmView, Media } from '../types';
import { clock, cx, setItem, usd, VERDICT_STYLE, when } from '../util';
import { Facts, ItemCard, statusOf } from './ItemCard';
import { Chip, Empty, Prompt, Review, ShotThumb, UseTake } from './kit';
import type { StageProps } from './stage';
import { AudioTake, TakeRefs } from './TakeRefs';
import { reusedTake, takeFrom, useTakesOnOpen, type Takes } from './takes';

interface Span { id: string; t0: number; t1: number; fin: number; fout: number }
interface Part { key: string; url: string; t: number; dur: number; id: string }
interface Heard { cue: string; key: string; url: string; label: string }

const fmt = (n: number) => (Number.isInteger(n) ? String(n) : n.toFixed(2));
const db = (g: number) => `${g > 0 ? '+' : g < 0 ? '−' : ''}${fmt(Math.abs(g))} dB`;

/** SMPTE-style timecode, hours:minutes:seconds:frames, as cue sheets write it. */
function tc(t: number, fps: number): string {
  const f = Math.max(0, Math.round(t * fps));
  const s = Math.floor(f / fps);
  const p = (n: number) => String(n).padStart(2, '0');
  return `${p(Math.floor(s / 3600))}:${p(Math.floor(s / 60) % 60)}:${p(s % 60)}:${p(f % fps)}`;
}

/** The music cue sheet: one row per cue with the take in use (picked here, else chosen), where it plays, and what made it.
 *  Use is BI (background instrumental) for every cue, the usual code for score; change it in the spreadsheet where a cue
 *  is a main or end title. */
export function cueSheet(view: FilmView, edits: Edits, takes: Takes): string {
  const fps = view.fps || 24;
  const rows: (string | number)[][] = [['Cue', 'Title / mood', 'In', 'Out', 'Duration', 'Use', 'Take', 'Model', 'Rights', 'Notes']];
  for (const c of view.cues) {
    const e = edits.cues[c.id];
    const refs = takes.of(`music:${c.id}`);
    const chosen = c.takes.find((t) => t.chosen) || c.takes[0] || (c.takes.length ? undefined : reusedTake(refs));
    const key = e?.pick || chosen?.key;
    const own = c.takes.find((t) => t.key === key);
    const ref = refs.find((r) => r.key === key);
    const route = own?.route || ref?.route;
    const model = view.routes.find((r) => r.id === route)?.name || route || '';
    const dur = Math.round(c.t1 - c.t0);
    rows.push([c.id, c.mood || '', tc(c.t0, fps), tc(c.t1, fps), `${Math.floor(dur / 60)}:${String(dur % 60).padStart(2, '0')}`, 'BI',
      key ? (own?.take || key.split('/').pop() || key) : '', model, model ? `Generated with ${model}: see its terms of use` : '', e?.note || '']);
  }
  const cell = (v: string | number) => (/[",\n]/.test(String(v)) ? `"${String(v).replace(/"/g, '""')}"` : String(v));
  return '\ufeff' + rows.map((r) => r.map(cell).join(',')).join('\r\n') + '\r\n';
}

function saveText(name: string, text: string, type: string) {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([text], { type }));
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

/** The voice parts of the cut: from the lines (voice) when the view has them, else from the shots. */
function voiceParts(view: FilmView): Part[] {
  const seen = new Set<string>();
  const out: Part[] = [];
  const add = (x: Part) => {
    if (seen.has(x.key)) return;
    seen.add(x.key);
    out.push(x);
  };
  if (view.voice.length) for (const l of view.voice) for (const x of l.parts) add({ key: x.key, url: x.url, t: x.t, dur: x.dur, id: x.id });
  else for (const s of view.shots) for (const v of s.voice) add({ key: v.key, url: v.url, t: v.t, dur: v.dur, id: v.id });
  return out.sort((a, b) => a.t - b.t);
}

export function Music(p: StageProps) {
  const { view, edits, editable, update, takes, item } = p;
  useTakesOnOpen(takes);
  const spans: Span[] = view.cues.length
    ? view.cues.map((c) => ({ id: c.id, t0: c.t0, t1: c.t1, fin: c.fin, fout: c.fout }))
    : view.music.map((m) => ({ id: m.id, t0: m.t0, t1: m.t1, fin: 0, fout: 0 }));
  const parts = useMemo(() => voiceParts(view), [view]);
  const [heard, setHeard] = useState<Heard | null>(null);
  const [head, setHead] = useState<number | null>(null);
  const [seek, setSeek] = useState<{ t: number; n: number } | null>(null);
  const cards = useRef<Record<string, HTMLElement | null>>({});
  const panel = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (item) cards.current[item]?.scrollIntoView({ block: 'start', behavior: 'smooth' });
  }, [item]);
  const audition = (h: Heard) => {
    setHeard(h);
    setTimeout(() => panel.current?.scrollIntoView({ block: 'start', behavior: 'smooth' }), 0);
  };
  const groups = useMemo(() => view.acts
    .map((a) => ({ a, cues: view.cues.filter((c) => c.t0 >= a.start && c.t0 < a.end) }))
    .concat([{ a: { id: '', zh: '', en: 'After the last act', start: 0, end: 0, shots: [] }, cues: view.cues.filter((c) => !view.acts.some((a) => c.t0 >= a.start && c.t0 < a.end)) }])
    .filter((g) => g.cues.length), [view]);
  const hc = heard ? view.cues.find((c) => c.id === heard.cue) : undefined;
  if (!spans.length) return <Empty>The score's cues and their takes appear here; this version's record has none.</Empty>;
  return (
    <div className="space-y-4">
      {view.cues.length > 0 && (
        <div className="flex justify-end">
          <button type="button" title="One row per cue: in, out, duration, use, the take in use and the model that made it"
            onClick={() => saveText(`${view.film}-v${view.version}-cue-sheet.csv`, cueSheet(view, edits, takes), 'text/csv')}
            className="inline-flex items-center gap-1 rounded-md border border-hairline bg-surface px-2 py-1 text-[11px] font-semibold hover:bg-muted">
            <FileSpreadsheet size={12} /> Cue sheet (.csv)
          </button>
        </div>
      )}
      <CueLane view={view} spans={spans} parts={parts} edits={edits.cues} sel={heard?.cue || item} head={head}
        onCue={(id) => cards.current[id]?.scrollIntoView({ block: 'start', behavior: 'smooth' })}
        onSeek={(t) => (heard ? setSeek({ t, n: Date.now() }) : undefined)} />
      <div ref={panel} className="scroll-mt-20">
        {heard && hc && (
          <Audition key={`${heard.cue}:${heard.key}`} view={view} cue={hc} heard={heard} edits={edits} editable={editable} update={update}
            parts={parts} seek={seek} onTime={setHead} onClose={() => {
              setHeard(null);
              setHead(null);
            }} />
        )}
      </div>
      {!view.cues.length && (
        <Empty>The cues' places are known but not their takes (this version's score record is missing).</Empty>
      )}
      {groups.map(({ a, cues }) => (
        <section key={a.id || 'after'} className="space-y-2">
          <div className="flex items-baseline gap-3">
            <h3 className="font-display text-lg font-semibold">{a.zh || a.en}</h3>
            {a.zh && a.en && <span className="text-[13px] text-ink-muted">{a.en}</span>}
          </div>
          {cues.map((c) => (
            <article key={c.id} ref={(el) => { cards.current[c.id] = el; }} className="scroll-mt-20">
              <CueCard c={c} p={p} heard={heard} onAudition={audition} />
            </article>
          ))}
        </section>
      ))}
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
              className={cx('absolute top-0 h-full truncate border-r border-canvas px-1.5 text-[11px] leading-6', i % 2 ? 'bg-muted text-ink-muted' : 'bg-lane text-ink')}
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
            const col = on ? '#E8E8E6' : '#E8AA45';
            return (
              <button key={s.id} type="button" onClick={() => onCue(s.id)} aria-pressed={on}
                title={`${s.id} · ${clock(s.t0)}–${clock(s.t1)}${s.fin ? ` · fade in ${fmt(s.fin)} s` : ''}${s.fout ? ` · fade out ${fmt(s.fout)} s` : ''}`}
                className={cx('absolute h-[24px] overflow-hidden rounded-[3px] border text-left text-[11px] font-semibold',
                  on ? 'border-ink text-canvas' : 'border-amber/40 text-ink')}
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

function CueCard({ c, p, heard, onAudition }: { c: Cue; p: StageProps; heard: Heard | null; onAudition: (h: Heard) => void }) {
  const { view, edits, editable, update, takes, openShot } = p;
  const e = edits.cues[c.id];
  // the shots it plays over, from the one it starts in
  const under = view.shots.filter((s) => s.start + s.dur > c.t0 + 1e-3 && s.start < c.t1 - 1e-3).map((s) => s.id);
  const set = (patch: Partial<CueEdits>) => update((x) => setItem(x, 'cues', c.id, patch));
  const chosen = c.takes.find((t) => t.chosen) || c.takes[0];
  const refs = takes.of(`music:${c.id}`);
  // a version that reused another version's score has no takes of its own: show the take that version chose
  const inherited = c.takes.length ? undefined : reusedTake(refs);
  const newest = c.takes.length || inherited ? undefined : refs[0]; // none chosen where they were made: the newest, named as such
  const used = chosen?.key ?? inherited?.key;
  const picked: (Media & { take?: string }) | undefined =
    e?.pick ? c.takes.find((t) => t.key === e.pick) || refs.find((r) => r.key === e.pick) : undefined;
  const shown = picked || chosen || inherited || newest;
  const name = (t: Media & { take?: string }) => t.take || t.key.split('/').pop() || t.key;
  const pick = (key: string | undefined) => set({ pick: key && key !== used ? key : undefined });
  const isUsed = (key: string) => !e?.pick && key === used;
  const gain = e?.gain ?? c.gain;
  const hear = (t: Media & { take?: string }) => onAudition({ cue: c.id, key: t.key, url: t.url, label: name(t) });
  const own = new Set(c.takes.flatMap((t) => [t.key, t.url]));
  const on = (t: Media) => heard?.cue === c.id && heard.key === t.key;
  const withPicture = (t: Media & { take?: string }, small = false) => (
    <button type="button" onClick={() => hear(t)} aria-label={`Play ${name(t)} with the picture`}
      className={cx('inline-flex shrink-0 items-center gap-1 rounded-md font-semibold', small ? 'border border-hairline px-1.5 py-0.5 text-[11px] hover:bg-muted' : 'px-2 py-1 text-[12px]',
        !small && (on(t) ? 'bg-cinnabar text-white' : 'bg-ink text-canvas hover:bg-white'))}>
      <Clapperboard size={small ? 11 : 13} /> With picture
    </button>
  );
  return (
    <ItemCard edits={edits} layout="row" view={view} editable={editable} update={update}
      thumb={<ShotThumb view={view} ids={under} onOpen={openShot} />}
      title={<>
        <span className="font-mono text-[13px] font-semibold">{c.id}</span>
        {c.mood && <span className="text-[13px]">{c.mood}</span>}
      </>}
      subtitle={<span className="font-mono text-[11px] text-ink-muted">{clock(c.t0)}–{clock(c.t1)}</span>}
      media={shown ? (
        <div className="flex items-center gap-2">
          <audio controls preload="none" src={media(shown.url)} className="h-8 min-w-0 flex-1" aria-label={`Play ${c.id} alone`} />
          {withPicture(shown)}
        </div>
      ) : <p className="text-[12px] text-ink-faint">No take yet.</p>}
      take={shown ? <span className="font-mono">{name(shown)}{shown === inherited && inherited ? <span className="font-sans"> · chosen in {takeFrom(view, inherited)}</span> : null}{shown === newest && newest ? <span className="font-sans"> · from {takeFrom(view, newest)}, which chose none</span> : null}</span> : null}
      badge={shown === chosen && chosen?.score != null ? <Chip>rated {fmt(chosen.score)}</Chip> : null}
      changed={!!e?.pick}
      status={statusOf(view, edits, ['music'], [c.id], e?.verdict)}
      retake={{ kind: 'music', target: c.id, prompt: c.prompt, route: chosen?.route ?? inherited?.route }}
      others={() => (
        <div className="space-y-3">
          {c.takes.length > 0 && (
            <ul className="divide-y divide-hairline rounded-md border border-hairline bg-surface">
              {c.takes.map((t) => (
                <AudioTake key={t.key} name={t.take} url={t.url} picked={e?.pick === t.key}
                  note={t.score != null ? `rated ${fmt(t.score)}` : undefined} extra={withPicture(t, true)}
                  use={<UseTake inUse={isUsed(t.key)} picked={e?.pick === t.key} editable={editable} onUse={() => pick(t.key)} onUndo={() => pick(undefined)} />} />
              ))}
            </ul>
          )}
          <div>
            <div className="mb-1 text-[11px] text-ink-faint">From other versions</div>
            <TakeRefs view={view} takes={takes} slots={[`music:${c.id}`]} as="audio" skip={own} inUse={isUsed} picked={e?.pick}
              editable={editable} onPick={pick} extra={(r) => withPicture(r, true)} />
          </div>
        </div>
      )}
      details={() => (
        <>
          <Facts rows={[
            ['Mood', c.mood],
            ['Span', `${clock(c.t0)}–${clock(c.t1)} · ${fmt(c.length || c.t1 - c.t0)} s`],
            ['Fades', c.fin || c.fout ? `${fmt(c.fin)} s in, ${fmt(c.fout)} s out` : null],
            ['Level', `${db(gain)}${e?.gain != null ? ` (this version: ${db(c.gain)})` : ''} · set it while playing with picture`],
            ['Tempo', c.bpm ? `${c.bpm} bpm` : null],
            ['Key', c.key],
            ['Ratings', chosen ? ratings(chosen) : null],
            ['Feels', chosen?.feels],
            ['Hears', chosen?.hears?.length ? chosen.hears.join(', ') : null],
            ['Model', chosen?.route ?? inherited?.route],
            ['Cost', chosen?.cost != null ? usd(chosen.cost) : null],
            ['Made', chosen?.asked ? when(chosen.asked) : null],
            ['From', chosen?.from],
          ]} />
          <Prompt label="Prompt as sent" text={c.prompt} />
          <Review label={`Note on ${c.id}`} verdict={e?.verdict} note={e?.note} editable={editable}
            onVerdict={(v) => set({ verdict: v })} onNote={(v) => set({ note: v })} placeholder="Too busy under the line, the wrong mood, the cut point…" />
        </>
      )}
    />
  );
}

function ratings(t: CueTake): string | null {
  const r = ([['overall', t.score], ['mood', t.mood], ['fit to the cue', t.cueFit], ['Chinese colour', t.chinese]] as [string, number | undefined][])
    .filter(([, n]) => n != null)
    .map(([k, n]) => `${k} ${fmt(n!)}`);
  return r.length ? r.join(' · ') : null;
}

// ---------------------------------------------------------------- the audition
/** The level at film time x: the fades of the cue's span (linear), times its gain (a browser plays at most full level). */
function level(x: number, c: Cue, gainDb: number): number {
  if (x < c.t0 || x >= c.t1) return 0;
  const fin = c.fin > 0 ? Math.min(1, (x - c.t0) / c.fin) : 1;
  const fout = c.fout > 0 ? Math.min(1, (c.t1 - x) / c.fout) : 1;
  return Math.max(0, Math.min(1, Math.min(fin, fout) * 10 ** (gainDb / 20)));
}

function Audition({ view, cue, heard, edits, editable, update, parts, seek, onTime, onClose }: {
  view: FilmView; cue: Cue; heard: Heard; edits: Edits; editable: boolean; update: (fn: (e: Edits) => Edits) => void;
  parts: Part[]; seek: { t: number; n: number } | null; onTime: (t: number) => void; onClose: () => void;
}) {
  const render = view.renders.find((r) => r.kind === 'video');
  const changed = edits.cues[cue.id]?.gain;
  const gain = changed ?? cue.gain;
  const setGain = (g: number | undefined) => update((x) => setItem(x, 'cues', cue.id, { gain: g === cue.gain ? undefined : g }));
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
        <h3 className="font-display text-lg font-semibold">{cue.id} with picture · {heard.label}</h3>
        <span className="font-mono text-[11px] text-ink-muted">{clock(cue.t0)}–{clock(cue.t1)}</span>
        <button type="button" onClick={onClose} aria-label="Close" className="ml-auto rounded p-1 text-ink-faint hover:bg-muted hover:text-ink">
          <X size={16} />
        </button>
      </div>
      <p className="text-[12px] text-ink-muted">
        You hear this take with its fades and level, and the dialogue; ambience and effects are not in this audition.
      </p>
      {render ? (
        <div className="grid gap-3 lg:grid-cols-[minmax(0,1fr)_220px]">
          <video ref={vid} src={media(render.url)} muted controls playsInline preload="metadata"
            className="aspect-video w-full rounded-md bg-black" aria-label="The film, muted" />
          <div className="space-y-2 text-[12px]">
            <div>
              <div className="mb-0.5 flex items-center justify-between">
                <span className="font-semibold">Level</span>
                <span className="font-mono">{db(gain)}</span>
              </div>
              <input type="range" min={-24} max={12} step={0.5} value={gain} disabled={!editable} aria-label={`Level of ${cue.id} in dB`}
                onChange={(e) => setGain(Number(e.target.value))} className="w-full" />
              {changed != null && editable && (
                <button type="button" onClick={() => setGain(undefined)} className="text-[11px] text-ink-muted underline hover:text-ink">
                  back to {db(cue.gain)}
                </button>
              )}
              {gain > 0 && <p className="text-[11px] text-ink-faint">Above 0 dB is heard at 0 dB here.</p>}
            </div>
            <button type="button" onClick={() => goto(cue.t0 - 1)} className="w-full rounded-md border border-hairline px-2 py-1.5 text-left hover:bg-muted">
              From the start ({clock(cue.t0)})
            </button>
            <button type="button" onClick={() => goto(cue.t1 - Math.max(6, cue.fout + 2))} className="w-full rounded-md border border-hairline px-2 py-1.5 text-left hover:bg-muted">
              The end and its fade
            </button>
            <div className="flex gap-3">
              <label className="flex items-center gap-1.5"><input type="checkbox" checked={music} onChange={(e) => setMusic(e.target.checked)} /> Music</label>
              <label className="flex items-center gap-1.5"><input type="checkbox" checked={voice} onChange={(e) => setVoice(e.target.checked)} /> Dialogue</label>
            </div>
          </div>
        </div>
      ) : (
        <div className="space-y-1">
          <p className="text-[12px] text-ink-faint">This version has no render to play it against; the take alone:</p>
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
