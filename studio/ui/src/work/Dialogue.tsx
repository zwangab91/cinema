// Dialogue & ADR: every spoken line, by act. A row holds the line (Chinese, with the homophones it is said as), its
// English, speaker and delivery, and the take in use with the transcription check (words heard wrong, what was heard,
// the rate). Opened, it shows the line's other takes from this version and every other version, the parts cut from it
// (each a link to the Screening Room at its time), the verdict and note, and a retake request (ADR).
import { ChevronDown, ChevronRight, Mic, TriangleAlert } from 'lucide-react';
import { useEffect, useMemo, useRef, useState } from 'react';
import { media } from '../api';
import type { FilmView, ItemEdits, VoiceLine, VoiceTake } from '../types';
import { clock, cx, setItem, usd, VERDICT_STYLE, when } from '../util';
import { Chip, Empty, NoteField, PageHead, SectionTitle, UseTake, Verdicts } from './kit';
import { Retakes } from './Retake';
import type { StageProps } from './stage';
import { TakeRefs } from './TakeRefs';
import { useTakesOnOpen } from './takes';

type Filter = 'all' | 'fix' | 'noted' | 'asked' | 'picked';

/** A line to look at again: a verdict of fix or retake, or (with no verdict) words heard wrong in the take in use. */
export function lineToFix(l: VoiceLine, e: ItemEdits | undefined): boolean {
  if (e?.verdict) return e.verdict !== 'keep';
  const t = l.takes.find((x) => x.chosen);
  return !!t?.wrong;
}

export function Dialogue({ view, edits, editable, update, takes, item, setItem: setRouteItem, openShot, filmAt }: StageProps) {
  useTakesOnOpen(takes);
  const [open, setOpen] = useState<string | null>(item);
  const [only, setOnly] = useState<Filter>('all');
  const rows = useRef<Record<string, HTMLDivElement | null>>({});
  useEffect(() => {
    if (item) rows.current[item]?.scrollIntoView({ block: 'start', behavior: 'smooth' });
  }, [item]);

  const groups = useMemo(() => byAct(view), [view]);
  const lines = view.voice;
  const asked = new Set(edits.asks.filter((a) => a.kind === 'speech' && !a.done).map((a) => a.target));
  const keep = (l: VoiceLine) => {
    const e = edits.voice[l.id];
    if (only === 'fix') return lineToFix(l, e);
    if (only === 'noted') return !!e?.note;
    if (only === 'asked') return asked.has(l.id);
    if (only === 'picked') return !!e?.pick;
    return true;
  };
  const count = (f: Filter) => lines.filter((l) => {
    const e = edits.voice[l.id];
    return f === 'fix' ? lineToFix(l, e) : f === 'noted' ? !!e?.note : f === 'asked' ? asked.has(l.id) : f === 'picked' ? !!e?.pick : true;
  }).length;
  const toggle = (id: string) => {
    const next = open === id ? null : id;
    setOpen(next);
    setRouteItem(next);
  };

  return (
    <div className="space-y-4">
      <PageHead title="Dialogue & ADR"
        hint="Every spoken line and its takes from every voice model. Use a take, or request a retake (ADR) with a new delivery; the Render Queue runs them." />
      {!lines.length ? (
        <Empty>
          This version's view has no voice lines (the record of its takes is missing, or the server is older). The parts heard
          in each shot are on the shot's page.
        </Empty>
      ) : (
        <>
          <div className="flex flex-wrap items-center gap-2 text-[12px]">
            {(['all', 'fix', 'noted', 'picked', 'asked'] as Filter[]).map((k) => (
              <button key={k} type="button" aria-pressed={only === k} onClick={() => setOnly(k)}
                className={cx('rounded-full border px-2.5 py-1', only === k ? 'border-ink bg-ink text-white' : 'border-hairline bg-surface text-ink-muted hover:bg-muted')}>
                {{ all: 'All', fix: 'To fix', noted: 'With notes', picked: 'Take changed', asked: 'Retake requested' }[k]} ({count(k)})
              </button>
            ))}
          </div>
          {groups.map((g) => {
            const shown = g.lines.filter(keep);
            if (!shown.length) return null;
            return (
              <section key={g.id}>
                <div className="mb-1.5 flex items-baseline gap-3">
                  <h3 className="font-display text-lg font-semibold">{g.zh || g.en}</h3>
                  {g.zh && g.en && <span className="text-[13px] text-ink-muted">{g.en}</span>}
                  <span className="ml-auto font-mono text-[11px] text-ink-faint">{shown.length} line{shown.length === 1 ? '' : 's'}</span>
                </div>
                <div className="overflow-hidden rounded-lg border border-hairline bg-surface">
                  {shown.map((l, i) => (
                    <div key={l.id} ref={(el) => { rows.current[l.id] = el; }} className={cx(i > 0 && 'border-t border-hairline', 'scroll-mt-20')}>
                      <LineRow view={view} l={l} e={edits.voice[l.id]} open={open === l.id} onToggle={() => toggle(l.id)}
                        asked={asked.has(l.id)} />
                      {open === l.id && (
                        <LineDetail view={view} l={l} p={{ edits, editable, update, takes, openShot, filmAt }} />
                      )}
                    </div>
                  ))}
                </div>
              </section>
            );
          })}
        </>
      )}
    </div>
  );
}

function byAct(view: FilmView) {
  const shotAct = new Map(view.shots.map((s) => [s.id, s.act]));
  const startOf = (l: VoiceLine) => (l.parts.length ? Math.min(...l.parts.map((p) => p.t)) : Infinity);
  const actOf = (l: VoiceLine): string => {
    const p = l.parts.slice().sort((a, b) => a.t - b.t)[0];
    if (!p) return '';
    if (p.shot && shotAct.has(p.shot)) return shotAct.get(p.shot)!;
    return view.acts.find((a) => p.t >= a.start && p.t < a.end)?.id || '';
  };
  const sorted = view.voice.slice().sort((a, b) => startOf(a) - startOf(b) || (a.unit ?? 0) - (b.unit ?? 0) || a.id.localeCompare(b.id));
  const out = view.acts.map((a) => ({ id: a.id, zh: a.zh, en: a.en, lines: [] as VoiceLine[] }));
  const rest = { id: '', zh: '', en: 'Not placed in the cut', lines: [] as VoiceLine[] };
  for (const l of sorted) (out.find((g) => g.id === actOf(l)) || rest).lines.push(l);
  return [...out, rest].filter((g) => g.lines.length);
}

/** The take a line uses: the one picked, else the one this version's parts were cut from. */
const inUse = (l: VoiceLine, e: ItemEdits | undefined): VoiceTake | undefined =>
  (e?.pick && l.takes.find((t) => t.key === e.pick)) || l.takes.find((t) => t.chosen) || l.takes[0];

function LineRow({ view, l, e, open, onToggle, asked }: {
  view: FilmView; l: VoiceLine; e: ItemEdits | undefined; open: boolean; onToggle: () => void; asked: boolean;
}) {
  const t = inUse(l, e);
  const v = e?.verdict ? VERDICT_STYLE[e.verdict] : null;
  const speaker = view.cast.find((c) => c.id === l.speaker);
  return (
    <div className={cx('grid items-center gap-x-3 gap-y-1.5 px-3 py-2 sm:grid-cols-[120px_minmax(0,1fr)_minmax(200px,280px)_auto]', open && 'bg-canvas')}>
      <button type="button" onClick={onToggle} aria-expanded={open} className="flex items-center gap-1 text-left">
        {open ? <ChevronDown size={14} className="shrink-0 text-ink-faint" /> : <ChevronRight size={14} className="shrink-0 text-ink-faint" />}
        <span className="min-w-0">
          <span className="block font-mono text-[12px] font-semibold">{l.id}</span>
          <span className="block truncate text-[11px] text-ink-muted">{speaker?.name || l.speaker}{l.kind === 'poem' ? ' · poem' : ''}</span>
        </span>
      </button>
      <button type="button" onClick={onToggle} className="min-w-0 text-left">
        {l.text && <span className="block font-display text-[15px] leading-snug">{l.text}</span>}
        {l.say && l.say !== l.text && <span className="block text-[11px] text-ink-faint">said as {l.say}</span>}
        {l.en && <span className="block truncate text-[12px] text-ink-muted">{l.en}</span>}
        {l.delivery && <span className="block truncate text-[11px] italic text-ink-faint">{l.delivery}</span>}
      </button>
      <div className="min-w-0">
        {t ? (
          <>
            <audio controls preload="none" src={media(t.url)} className="h-8 w-full" aria-label={`Play ${t.take}`} />
            <WhisperLine t={t} />
          </>
        ) : (
          <span className="text-[12px] text-ink-faint">No take in this version</span>
        )}
      </div>
      <div className="flex flex-wrap items-center justify-end gap-1">
        {e?.pick && <Chip tone="leaf">take changed</Chip>}
        {asked && <Chip tone="amber">retake requested</Chip>}
        {v && <span className={cx('rounded-full border px-2 py-0.5 text-[11px] font-semibold', v.chip)}>{v.label}</span>}
        {!v && t?.wrong ? <span title="Words heard wrong in the take in use"><TriangleAlert size={14} className="text-amber" /></span> : null}
      </div>
    </div>
  );
}

function WhisperLine({ t }: { t: VoiceTake }) {
  const bits: string[] = [];
  if (t.of != null) bits.push(`${t.wrong ?? 0}/${t.of} words wrong`);
  if (t.rate != null) bits.push(`${t.rate.toFixed(1)} chars/s`);
  if (t.tempo != null && t.tempo !== 1) bits.push(`tempo ×${t.tempo.toFixed(2)}`);
  if (!bits.length && !t.heard) return null;
  return (
    <div className="mt-0.5 text-[11px] leading-snug text-ink-faint" title={t.heard ? `heard: ${t.heard}` : undefined}>
      <span className={cx(t.wrong ? 'text-amber' : '')}>{bits.join(' · ')}</span>
      {t.heard && <span className="block truncate">heard: {t.heard}</span>}
    </div>
  );
}

function LineDetail({ view, l, p }: {
  view: FilmView; l: VoiceLine;
  p: Pick<StageProps, 'edits' | 'editable' | 'update' | 'takes' | 'openShot' | 'filmAt'>;
}) {
  const { edits, editable, update, takes, openShot, filmAt } = p;
  const e = edits.voice[l.id];
  const set = (patch: Partial<ItemEdits>) => update((x) => setItem(x, 'voice', l.id, patch));
  const used = inUse(l, undefined);
  const isUsed = (key: string) => (e?.pick ? false : used?.key === key);
  const pick = (key: string | undefined) => set({ pick: key && key !== used?.key ? key : undefined });
  const own = new Set(l.takes.map((t) => t.key));
  const speaker = view.cast.find((c) => c.id === l.speaker);
  return (
    <div className="grid gap-4 border-t border-hairline bg-canvas px-3 pb-4 pt-3 lg:grid-cols-[minmax(0,1fr)_320px]">
      <div className="min-w-0 space-y-4">
        <div className="rounded-md border border-hairline bg-surface p-3 text-[13px]">
          {l.text && <p className="font-display text-xl">{l.text}</p>}
          {l.say && l.say !== l.text && (
            <p className="mt-0.5 text-[12px] text-ink-muted">Said as (homophones for the voice model): <span className="font-display">{l.say}</span></p>
          )}
          {l.en && <p className="mt-1 text-ink-muted">{l.en}</p>}
          <dl className="mt-2 grid gap-x-6 gap-y-0.5 text-[12px] sm:grid-cols-2">
            <div className="flex gap-2"><dt className="text-ink-faint">Speaker</dt><dd>{speaker?.name || l.speaker}{speaker?.voice ? ` · voice ${speaker.voice}` : ''}</dd></div>
            {l.delivery && <div className="flex gap-2"><dt className="text-ink-faint">Delivery</dt><dd>{l.delivery}</dd></div>}
            {l.unit != null && <div className="flex gap-2"><dt className="text-ink-faint">Unit</dt><dd>{l.unit}</dd></div>}
          </dl>
          {l.parts.length > 0 && (
            <div className="mt-2 flex flex-wrap items-center gap-1.5 text-[11px]">
              <span className="text-ink-faint">Parts in the cut:</span>
              {l.parts.map((pt) => (
                <span key={pt.key} className="inline-flex items-center gap-1 rounded border border-hairline bg-canvas px-1.5 py-0.5 font-mono">
                  <button type="button" onClick={() => filmAt(pt.t)} className="hover:text-cinnabar" title="Open the Screening Room at this part">
                    {pt.id} · {clock(pt.t)}
                  </button>
                  {pt.shot && (
                    <button type="button" onClick={() => openShot(pt.shot!)} className="text-ink-muted hover:text-cinnabar" title={`Open shot ${pt.shot}`}>
                      {pt.shot}
                    </button>
                  )}
                </span>
              ))}
            </div>
          )}
        </div>

        <section>
          <SectionTitle>Takes of this version ({l.takes.length})</SectionTitle>
          {!l.takes.length && <p className="text-[12px] text-ink-faint">None recorded.</p>}
          <ul className="divide-y divide-hairline rounded-md border border-hairline bg-surface">
            {l.takes.map((t) => (
              <li key={t.key} className={cx('grid items-center gap-2 px-2 py-1.5 sm:grid-cols-[minmax(0,1fr)_240px_auto]', e?.pick === t.key && 'bg-leaf/5')}>
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-1">
                    <span className="font-mono text-[11px] font-semibold">{t.take}</span>
                    {t.route && <Chip>{t.route}</Chip>}
                    {t.voice && <Chip>{t.voice}</Chip>}
                    {t.from && <Chip title="Made in another version or film">{t.from}</Chip>}
                    {t.cost != null && <Chip>{usd(t.cost)}</Chip>}
                    {t.asked && <span className="text-[10px] text-ink-faint">{when(t.asked)}</span>}
                  </div>
                  {t.delivery && <p className="truncate text-[11px] italic text-ink-faint">{t.delivery}</p>}
                  <WhisperLine t={t} />
                </div>
                <audio controls preload="none" src={media(t.url)} className="h-8 w-full" aria-label={`Play ${t.take}`} />
                <UseTake inUse={isUsed(t.key)} picked={e?.pick === t.key} editable={editable} onUse={() => pick(t.key)} onUndo={() => pick(undefined)} />
              </li>
            ))}
          </ul>
        </section>

        <section>
          <SectionTitle>Takes from other versions</SectionTitle>
          <TakeRefs view={view} takes={takes} slots={[`speech:${l.id}`]} as="audio" skip={own} inUse={isUsed}
            picked={e?.pick} editable={editable} onPick={pick} />
        </section>
      </div>

      <aside className="space-y-3">
        <div className="space-y-3 rounded-md border border-hairline bg-surface p-3">
          <div>
            <div className="mb-1 text-[11px] font-semibold uppercase tracking-wide text-ink-faint">Verdict</div>
            <Verdicts value={e?.verdict} editable={editable} onChange={(v) => set({ verdict: v })} />
          </div>
          <NoteField label={`Note on ${l.id}`} value={e?.note} editable={editable} onChange={(v) => set({ note: v })}
            placeholder="Tone, a word said wrong, the pause…" />
        </div>
        <div>
          <div className="mb-1.5 flex items-center gap-1 text-[11px] font-semibold uppercase tracking-wide text-ink-faint">
            <Mic size={12} /> ADR
          </div>
          <Retakes view={view} edits={edits} update={update} editable={editable} kind="speech" target={l.id}
            delivery={l.delivery} route={used?.route} label="Request a retake of this line" />
          {!editable && !edits.asks.some((a) => a.kind === 'speech' && a.target === l.id) && (
            <p className="text-[12px] text-ink-faint">No retake requested.</p>
          )}
        </div>
      </aside>
    </div>
  );
}
