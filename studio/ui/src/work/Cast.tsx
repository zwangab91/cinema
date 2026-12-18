// Cast & Look (the art department): each character's reference sheet on the item card, with every key frame made
// from it side by side to check the face and costume stay the same; "Use another take" (earlier sheets), "Retake…"
// (a new sheet). Which shots should use the sheet is in Details. Then the film's look as written, with a note.
import { ChevronDown, ChevronRight, ImageOff, X } from 'lucide-react';
import { useEffect, useMemo, useRef, useState } from 'react';
import { media } from '../api';
import type { CastEdits, Character, FilmView, Still, StyleBlock } from '../types';
import { cx, setItem, usd, when } from '../util';
import { ColourScript } from './ColourScript';
import { Facts, ItemCard, statusOf } from './ItemCard';
import { Chip, Empty, NoteField, Prompt, Review, SectionTitle, UseTake, useMore } from './kit';
import { StepHead } from './Step';
import type { StageProps } from './stage';
import { TakeRefs } from './TakeRefs';
import { useTakesOnOpen } from './takes';

export function Cast(p: StageProps) {
  const { view, edits, editable, update, takes, item } = p;
  useTakesOnOpen(takes);
  const [zoom, setZoom] = useState<string | null>(null);
  const cards = useRef<Record<string, HTMLElement | null>>({});
  useEffect(() => {
    if (item) cards.current[item]?.scrollIntoView({ block: 'start', behavior: 'smooth' });
  }, [item]);
  useEffect(() => {
    if (!zoom) return;
    const on = (e: KeyboardEvent) => e.key === 'Escape' && setZoom(null);
    window.addEventListener('keydown', on);
    return () => window.removeEventListener('keydown', on);
  }, [zoom]);
  return (
    <div className="space-y-5">
      <StepHead step="cast" p={p} />
      {!view.cast.length && (
        <Empty>Each character's reference sheet and the frames made from it appear here; this version's record lists no cast.</Empty>
      )}
      {view.cast.map((c) => (
        <article key={c.id} ref={(el) => { cards.current[c.id] = el; }} className="scroll-mt-20">
          <CharacterCard c={c} p={p} onZoom={setZoom} />
        </article>
      ))}

      {(view.style.length > 0 || editable || edits.style.note || view.shots.length > 0) && (
        <section className="space-y-2">
          <SectionTitle>The look</SectionTitle>
          {view.shots.length > 0 && <ColourScript view={view} edits={edits} onShot={p.openShot} />}
          {view.style.filter((s) => !unsent(s)).map((s) => <StyleCard key={s.id} s={s} />)}
          {view.style.some(unsent) && (
            <details className="rounded-lg border border-dashed border-hairline bg-surface/60 p-3">
              <summary className="cursor-pointer text-[12px] font-semibold text-ink-muted">
                Written in film.py but not sent to any model ({view.style.filter(unsent).length})
              </summary>
              <div className="mt-2 space-y-2">{view.style.filter(unsent).map((s) => <StyleCard key={s.id} s={s} />)}</div>
            </details>
          )}
          <div className="rounded-lg border border-hairline bg-surface p-3">
            <NoteField label="Note on the look" value={edits.style.note} editable={editable} rows={2}
              placeholder="Palette, light, grain, what drifts from shot to shot…"
              onChange={(v) => update((x) => ({ ...x, style: v ? { note: v } : {} }))} />
          </div>
        </section>
      )}

      {zoom && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/85 p-6" onClick={() => setZoom(null)}>
          <button type="button" aria-label="Close" className="absolute right-4 top-4 rounded-full bg-white/10 p-2 text-white hover:bg-white/20">
            <X size={18} />
          </button>
          <img src={zoom} alt="" className="max-h-full max-w-full object-contain" />
        </div>
      )}
    </div>
  );
}

function CharacterCard({ c, p, onZoom }: { c: Character; p: StageProps; onZoom: (url: string) => void }) {
  const { view, edits, editable, update, takes, openShot, openStage } = p;
  const e = edits.cast[c.id];
  const set = (patch: Partial<CastEdits>) => update((x) => setItem(x, 'cast', c.id, patch));
  const used = useMemo(() => framesUsing(view, c), [view, c]);
  const [frames, more] = useMore(used, 10);
  const [tagOpen, setTagOpen] = useState(false);
  const tagged = e?.shots ?? c.tagged ?? []; // the full list in effect: a change here replaces the version's
  const sheetKey = c.sheet?.key;
  const refs = takes.of(`image:REF_${c.id}`);
  const picked = e?.pick ? c.sheets.find((s) => s.key === e.pick) || refs.find((r) => r.key === e.pick) : undefined;
  const shown = picked || c.sheet;
  const isUsed = (key: string) => !e?.pick && key === sheetKey;
  const pick = (key: string | undefined) => set({ pick: key && key !== sheetKey ? key : undefined });
  const own = new Set([...(c.sheet ? [c.sheet.key, c.sheet.url] : []), ...c.sheets.flatMap((s) => [s.key, s.url])]);
  return (
    <ItemCard edits={edits} layout="side" sideClass="md:grid-cols-[220px_minmax(0,1fr)]" view={view} editable={editable} update={update}
      title={<>
        <span className="font-display text-lg font-semibold">{c.name || c.id}</span>
        <span className="font-mono text-[11px] text-ink-faint">{c.id}</span>
      </>}
      subtitle={c.description ? <p className="line-clamp-3 text-[12px] text-ink-muted">{c.description}</p> : null}
      media={shown ? (
        <button type="button" onClick={() => onZoom(media(shown.url))} className="paper-matte block w-full" aria-label={`Look at ${c.name}'s sheet`}>
          <img src={media(shown.url)} alt={`${c.name} reference sheet`} loading="lazy" className="aspect-square w-full object-contain" />
        </button>
      ) : (
        <div className="paper-matte flex aspect-square w-full flex-col items-center justify-center gap-1 p-4 text-center text-[12px] text-ink-faint">
          <ImageOff size={20} /> No sheet yet
        </div>
      )}
      take={shown && shown !== c.sheet ? <span className="font-mono">{shown.key.split('/').pop()}</span> : null}
      changed={!!e?.pick}
      status={statusOf(view, edits, ['sheet'], [c.id], e?.verdict)}
      retake={{ kind: 'sheet', target: c.id, prompt: c.sheet?.written || c.sheet?.prompt || c.description, route: c.sheet?.route }}
      extra={
        <div>
          <div className="mb-1.5 flex items-center justify-between text-[11px] text-ink-faint">
            <span>{used.length ? `Made from this sheet: ${c.shots.length} shot${c.shots.length === 1 ? '' : 's'}` : 'No key frame was made from this sheet yet.'}</span>
            {more}
          </div>
          {used.length > 0 && (
            <div className="grid gap-1.5" style={{ gridTemplateColumns: 'repeat(auto-fill, minmax(112px, 1fr))' }}>
              {frames.map(({ shot, still }) => (
                <button key={still.key} type="button" onClick={() => openShot(shot)} title={`Open shot ${shot}`}
                  className="overflow-hidden rounded border border-hairline bg-black text-left hover:border-ink-muted">
                  <img src={media(still.url)} alt={still.id} loading="lazy" className="aspect-video w-full object-cover" />
                  <span className="block bg-surface px-1 font-mono text-[11px] text-ink-muted">{still.id}</span>
                </button>
              ))}
            </div>
          )}
        </div>
      }
      others={() => (
        <div className="space-y-3">
          {c.sheets.length > 0 && (
            <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fill, minmax(150px, 1fr))' }}>
              {[...(c.sheet ? [c.sheet] : []), ...c.sheets].map((s) => (
                <div key={s.key} className={cx('overflow-hidden rounded-md border bg-surface', e?.pick === s.key ? 'border-leaf' : 'border-hairline')}>
                  <button type="button" onClick={() => onZoom(media(s.url))} className="paper-matte block w-full" aria-label={`Look at ${s.key}`}>
                    <img src={media(s.url)} alt={s.key} loading="lazy" className="aspect-square w-full object-contain" />
                  </button>
                  <div className="space-y-1 p-1.5">
                    <div className="truncate font-mono text-[11px] text-ink-muted">{s.key.split('/').pop()}</div>
                    <UseTake inUse={isUsed(s.key)} picked={e?.pick === s.key} editable={editable} onUse={() => pick(s.key)} onUndo={() => pick(undefined)} />
                  </div>
                </div>
              ))}
            </div>
          )}
          <div>
            <div className="mb-1 text-[11px] text-ink-faint">From other versions</div>
            <TakeRefs view={view} takes={takes} slots={[`image:REF_${c.id}`]} as="image" skip={own} inUse={isUsed} picked={e?.pick}
              editable={editable} onPick={pick} onZoom={onZoom} />
          </div>
        </div>
      )}
      details={() => (
        <>
          <Facts rows={[
            ['Voice', c.voice],
            ['Lines', c.lines.length ? (
              <button type="button" onClick={() => openStage('voice', c.lines[0])} className="underline hover:text-ink">
                {c.lines.length} in Sound
              </button>
            ) : null],
            ['Model', c.sheet?.route],
            ['Cost', c.sheet?.cost != null ? usd(c.sheet.cost) : null],
            ['Made', c.sheet?.asked ? when(c.sheet.asked) : null],
          ]} />
          {c.sheet && <Prompt label="Sheet prompt as sent" text={c.sheet.prompt || c.sheet.written} />}
          {c.sheet && (
            <div>
              <button type="button" onClick={() => setTagOpen(!tagOpen)} aria-expanded={tagOpen}
                className="inline-flex items-center gap-1 text-[12px] text-ink-muted hover:text-ink">
                {tagOpen ? <ChevronDown size={13} /> : <ChevronRight size={13} />}
                Shots that should use this sheet{tagged.length ? ` (${tagged.length} tagged${e?.shots ? ', changed here' : ''})` : ''}
              </button>
              {tagOpen && <TagShots view={view} uses={c.shots} fixed={c.taggedByFilm || []} tagged={tagged} editable={editable}
                onChange={(next) => set({ shots: sameSet(next, c.tagged || []) ? undefined : next })} />}
            </div>
          )}
          <Review label={`Note on ${c.name || c.id}`} verdict={e?.verdict} note={e?.note} editable={editable}
            onVerdict={(v) => set({ verdict: v })} onNote={(v) => set({ note: v })} placeholder="Face, age, costume, what drifts between frames…" />
        </>
      )}
    />
  );
}

const sameSet = (a: string[], b: string[]) => a.length === b.length && a.every((x) => b.includes(x));

/** The key frames made with a character's sheet: those whose references name it, else the shots' first frames. */
function framesUsing(view: FilmView, c: Character): { shot: string; still: Still }[] {
  const ref = `REF_${c.id}`;
  const out: { shot: string; still: Still }[] = [];
  for (const id of c.shots) {
    const s = view.shots.find((x) => x.id === id);
    if (!s) continue;
    const named = s.stills.filter((st) => st.references?.some((r) => r.includes(ref)));
    for (const st of named.length ? named : s.stills.slice(0, 1)) out.push({ shot: id, still: st });
  }
  return out;
}

function TagShots({ view, uses, fixed, tagged, editable, onChange }: {
  view: FilmView; uses: string[]; fixed: string[]; tagged: string[]; editable: boolean; onChange: (s: string[]) => void;
}) {
  const using = new Set(uses);
  const pinned = new Set(fixed); // tagged in the film's own source (film.py): not untagged from here
  const on = new Set(tagged);
  const flip = (id: string) => {
    const next = new Set(on);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    onChange(view.shots.map((s) => s.id).filter((x) => next.has(x)));
  };
  return (
    <div className="mt-1.5 space-y-1.5 rounded-md border border-hairline bg-surface p-2">
      <p className="text-[11px] text-ink-faint">
        <Chip tone="ink">dark</Chip> made from the sheet already; <Chip tone="amber">amber</Chip> tagged: the sheet joins their key
        frames' references the next time they are retaken. Click to tag or untag{fixed.length ? ' (those the film itself tags stay)' : ''}.
      </p>
      {view.acts.map((a) => (
        <div key={a.id}>
          <div className="text-[11px] text-ink-faint">{a.zh || a.en}</div>
          <div className="flex flex-wrap gap-1">
            {a.shots.map((id) => (
              <button key={id} type="button" disabled={!editable || using.has(id) || pinned.has(id)} aria-pressed={on.has(id) || using.has(id)} onClick={() => flip(id)}
                title={pinned.has(id) ? 'Tagged by the film itself' : undefined}
                className={cx('rounded px-1.5 py-0.5 font-mono text-[11px]',
                  using.has(id) ? 'bg-ink text-canvas' : on.has(id) ? 'bg-amber text-canvas' : 'bg-muted text-ink-muted hover:text-ink')}>
                {id}
              </button>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}

const unsent = (s: StyleBlock) => !!s.use && s.use.startsWith('Not sent');

/** One text of the look: what it is, which prompt it goes into, the text. */
function StyleCard({ s }: { s: StyleBlock }) {
  return (
    <div className="rounded-lg border border-hairline bg-surface p-3">
      <div className="flex flex-wrap items-baseline gap-x-2">
        <span className="text-[13px] font-semibold">{s.label}</span>
        <span className="font-mono text-[11px] text-ink-faint">
          {s.source === 'code' ? `studio/stills.py ${s.id}` : s.source === 'film' ? `film.py ${s.id}` : s.id}{s.fixed ? ' · set in fixes.json' : ''}
        </span>
      </div>
      {s.use && <p className={cx('mb-1 text-[12px]', unsent(s) ? 'text-ink-faint' : 'text-leaf')}>{s.use}</p>}
      <Prompt label="As written" text={s.text} clamp={2} />
    </div>
  );
}
