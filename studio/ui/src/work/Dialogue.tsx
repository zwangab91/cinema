// Sound › Dialogue: every spoken line, by act, each on the item card: the take in use (play it), whether the
// transcription heard it right, "Use another take" (this version's other takes and those of every other version) and
// "Retake…" (a new delivery). The homophones it is said as, the model and the parts in the cut are in Details.
import { useEffect, useMemo, useRef } from 'react';
import { media } from '../api';
import type { FilmView, ItemEdits, VoiceLine, VoiceTake } from '../types';
import { clock, setItem, shotAt, usd, when } from '../util';
import { Facts, ItemCard, statusOf } from './ItemCard';
import { Chip, Empty, Review, ShotThumb, UseTake } from './kit';
import type { StageProps } from './stage';
import { AudioTake, TakeRefs } from './TakeRefs';
import { reusedTake, takeFrom, useTakesOnOpen } from './takes';

/** Words heard wrong in the take in use (the transcription check), with no verdict to say otherwise. */
export const misheard = (l: VoiceLine) => !!(l.takes.find((t) => t.chosen) || l.takes[0])?.wrong;

export function Dialogue(p: StageProps) {
  const { view, item, takes } = p;
  useTakesOnOpen(takes);
  const rows = useRef<Record<string, HTMLDivElement | null>>({});
  useEffect(() => {
    if (item) rows.current[item]?.scrollIntoView({ block: 'start', behavior: 'smooth' });
  }, [item]);
  const groups = useMemo(() => byAct(view), [view]);
  if (!view.voice.length)
    return <Empty>Every spoken line and its takes appear here; this version's record has none (the voice of each shot is on its page).</Empty>;
  return (
    <div className="space-y-5">
      {groups.map((g) => (
        <section key={g.id} className="space-y-2">
          <div className="flex items-baseline gap-3">
            <h3 className="font-display text-lg font-semibold">{g.zh || g.en}</h3>
            {g.zh && g.en && <span className="text-[13px] text-ink-muted">{g.en}</span>}
          </div>
          {g.lines.map((l) => (
            <div key={l.id} ref={(el) => { rows.current[l.id] = el; }} className="scroll-mt-20">
              <LineCard l={l} p={p} />
            </div>
          ))}
        </section>
      ))}
    </div>
  );
}

function byAct(view: FilmView) {
  const shotAct = new Map(view.shots.map((s) => [s.id, s.act]));
  const startOf = (l: VoiceLine) => (l.parts.length ? Math.min(...l.parts.map((x) => x.t)) : Infinity);
  const actOf = (l: VoiceLine): string => {
    const x = l.parts.slice().sort((a, b) => a.t - b.t)[0];
    if (!x) return '';
    if (x.shot && shotAct.has(x.shot)) return shotAct.get(x.shot)!;
    return view.acts.find((a) => x.t >= a.start && x.t < a.end)?.id || '';
  };
  const sorted = view.voice.slice().sort((a, b) => startOf(a) - startOf(b) || (a.unit ?? 0) - (b.unit ?? 0) || a.id.localeCompare(b.id));
  const out = view.acts.map((a) => ({ id: a.id, zh: a.zh, en: a.en, lines: [] as VoiceLine[] }));
  const rest = { id: '', zh: '', en: 'Not in the cut', lines: [] as VoiceLine[] };
  for (const l of sorted) (out.find((g) => g.id === actOf(l)) || rest).lines.push(l);
  return [...out, rest].filter((g) => g.lines.length);
}

function heardBadge(t: VoiceTake | undefined) {
  if (!t || t.of == null) return null;
  return t.wrong
    ? <Chip tone="amber">{t.wrong} wrong syllable{t.wrong === 1 ? '' : 's'}</Chip>
    : <Chip tone="leaf">heard right</Chip>;
}

function LineCard({ l, p }: { l: VoiceLine; p: StageProps }) {
  const { view, edits, editable, update, takes, openShot, filmAt } = p;
  const e = edits.voice[l.id];
  const set = (patch: Partial<ItemEdits>) => update((x) => setItem(x, 'voice', l.id, patch));
  const chosen = l.takes.find((t) => t.chosen) || l.takes[0];
  const refs = takes.of(`speech:${l.id}`);
  // a version that reused another version's lines has no takes of its own: the take that version chose is the one in use
  const inherited = l.takes.length ? undefined : reusedTake(refs);
  const newest = l.takes.length || inherited ? undefined : refs[0]; // none chosen where they were made: the newest, named as such
  const used = chosen?.key ?? inherited?.key;
  const picked = e?.pick ? l.takes.find((t) => t.key === e.pick) || refs.find((r) => r.key === e.pick) : undefined;
  const shown = picked || chosen || inherited || newest;
  const shownName = shown ? ('take' in shown && shown.take) || shown.key.split('/').pop() : '';
  const pick = (key: string | undefined) => set({ pick: key && key !== used ? key : undefined });
  const isUsed = (key: string) => !e?.pick && key === used;
  const speaker = view.cast.find((c) => c.id === l.speaker);
  const own = new Set(l.takes.flatMap((t) => [t.key, t.url]));
  // the shots it is heard over, in the order of the cut
  const heardIn = [...new Set(l.parts.slice().sort((a, b) => a.t - b.t)
    .map((x) => x.shot || shotAt(view.shots, x.t)?.id).filter((x): x is string => !!x))];
  return (
    <ItemCard edits={edits} layout="row" view={view} editable={editable} update={update}
      thumb={<ShotThumb view={view} ids={heardIn} onOpen={openShot} />}
      title={<>
        <span className="font-mono text-[12px] font-semibold">{l.id}</span>
        <span className="text-[12px] text-ink-muted">{speaker?.name || l.speaker}</span>
      </>}
      subtitle={<>
        {l.text && <p className="font-display text-[15px] leading-snug">{l.text}</p>}
        {l.en && <p className="text-[12px] text-ink-muted">{l.en}</p>}
      </>}
      media={shown
        ? <audio controls preload="none" src={media(shown.url)} className="h-8 w-full" aria-label={`Play ${l.id}`} />
        : <p className="text-[12px] text-ink-faint">No take yet.</p>}
      take={shown ? <span className="font-mono">{shownName}{shown === inherited && inherited ? <span className="font-sans"> · chosen in {takeFrom(view, inherited)}</span> : null}{shown === newest && newest ? <span className="font-sans"> · from {takeFrom(view, newest)}, which chose none</span> : null}</span> : null}
      badge={shown === chosen ? heardBadge(chosen) : null}
      changed={!!e?.pick}
      status={statusOf(view, edits, ['speech'], [l.id], e?.verdict, misheard(l) || (!shown && (takes.state === 'ready' || takes.state === 'error')))}
      retake={{ kind: 'speech', target: l.id, delivery: l.delivery || chosen?.delivery, route: chosen?.route ?? inherited?.route }}
      others={() => (
        <div className="space-y-3">
          {l.takes.length > 0 && (
            <ul className="divide-y divide-hairline rounded-md border border-hairline bg-surface">
              {l.takes.map((t) => (
                <AudioTake key={t.key} name={t.take} url={t.url} picked={e?.pick === t.key}
                  note={t.of != null ? (t.wrong ? `${t.wrong} wrong` : 'heard right') : undefined}
                  use={<UseTake inUse={isUsed(t.key)} picked={e?.pick === t.key} editable={editable} onUse={() => pick(t.key)} onUndo={() => pick(undefined)} />} />
              ))}
            </ul>
          )}
          <div>
            <div className="mb-1 text-[11px] text-ink-faint">From other versions</div>
            <TakeRefs view={view} takes={takes} slots={[`speech:${l.id}`]} as="audio" skip={own} inUse={isUsed} picked={e?.pick}
              editable={editable} onPick={pick} />
          </div>
        </div>
      )}
      details={() => (
        <>
          <Facts rows={[
            ['Said as', l.say && l.say !== l.text ? <span className="font-display">{l.say}</span> : null],
            ['Delivery', l.delivery],
            ['Heard', chosen?.heard],
            ['Checked', chosen?.of != null ? `${chosen.wrong ?? 0} of ${chosen.of} syllables wrong` : null],
            ['Speed', chosen?.rate != null ? `${chosen.rate.toFixed(1)} syllables/s${chosen.tempo && chosen.tempo !== 1 ? ` · tempo ×${chosen.tempo.toFixed(2)}` : ''}` : null],
            ['Model', chosen?.route ?? inherited?.route],
            ['Voice', chosen?.voice || speaker?.voice],
            ['Cost', chosen?.cost != null ? usd(chosen.cost) : null],
            ['Made', chosen?.asked ? when(chosen.asked) : null],
            ['From', chosen?.from],
          ]} />
          {l.parts.length > 0 && (
            <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
              <span className="text-ink-faint">In the cut:</span>
              {l.parts.map((x) => (
                <span key={x.key} className="inline-flex items-center gap-1 rounded border border-hairline bg-surface px-1.5 py-0.5 font-mono">
                  <button type="button" onClick={() => filmAt(x.t)} className="hover:text-cinnabar" title="Watch it here">{clock(x.t)}</button>
                  {x.shot && <button type="button" onClick={() => openShot(x.shot!)} className="text-ink-muted hover:text-cinnabar">{x.shot}</button>}
                </span>
              ))}
            </div>
          )}
          <Review label={`Note on ${l.id}`} verdict={e?.verdict} note={e?.note} editable={editable}
            onVerdict={(v) => set({ verdict: v })} onNote={(v) => set({ note: v })} placeholder="Tone, a word said wrong, the pause…" />
        </>
      )}
    />
  );
}
