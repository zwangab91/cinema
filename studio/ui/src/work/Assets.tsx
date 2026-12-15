// Assets: Cast & Look. A card per character: the reference sheet (the asset that keeps a face and costume the same
// from frame to frame), what it was made from, every key frame that used it side by side to check consistency, earlier
// sheets, and a request for a new sheet with the shots to tag with it. Then the look of the film as text, with a note.
import { ChevronDown, ChevronRight, ImageOff, Palette, Tags, Users, X } from 'lucide-react';
import { useEffect, useMemo, useRef, useState } from 'react';
import { media } from '../api';
import type { CastEdits, Character, FilmView, Still } from '../types';
import { cx, setItem, usd } from '../util';
import { Chip, Empty, NoteField, PageHead, Prompt, SectionTitle, UseTake, useMore, Verdicts } from './kit';
import { Retakes } from './Retake';
import type { StageProps } from './stage';
import { TakeRefs } from './TakeRefs';
import { useTakesOnOpen } from './takes';

export function Assets(p: StageProps) {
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
  const cast = view.cast;
  const bare = cast.filter((c) => !c.sheet);
  return (
    <div className="space-y-5">
      <PageHead title="Assets: Cast & Look"
        hint="Each character's reference sheet keeps the face and costume the same across key frames. Compare every frame that used it, use an earlier sheet, or request a new one and tag the shots that should use it." />
      <section className="space-y-3">
        <SectionTitle right={cast.length ? (
          <span className="text-[12px] text-ink-muted">
            {cast.length - bare.length}/{cast.length} with a sheet{bare.length ? ` · without: ${bare.map((c) => c.name || c.id).join(', ')}` : ''}
          </span>
        ) : null}>
          <span className="inline-flex items-center gap-1"><Users size={12} /> Cast</span>
        </SectionTitle>
        {!cast.length && (
          <Empty>This version's view lists no cast (the film's records have none, or the server is older).</Empty>
        )}
        {cast.map((c) => (
          <article key={c.id} ref={(el) => { cards.current[c.id] = el; }} className="scroll-mt-20">
            <CharacterCard c={c} p={p} onZoom={setZoom} />
          </article>
        ))}
      </section>

      <section className="space-y-2">
        <SectionTitle><span className="inline-flex items-center gap-1"><Palette size={12} /> The look</span></SectionTitle>
        {!view.style.length && <p className="text-[13px] text-ink-faint">No look text in this version's view.</p>}
        <div className="grid gap-3 lg:grid-cols-2">
          {view.style.map((s) => (
            <div key={s.id} className="rounded-lg border border-hairline bg-surface p-3">
              <div className="mb-1 flex items-center gap-2">
                <span className="text-[13px] font-semibold">{s.label}</span>
                <Chip title={{ film: 'from film.py', code: 'from the pipeline’s code', note: 'from the notes' }[s.source]}>{s.source}</Chip>
              </div>
              <Prompt label="As written" text={s.text} />
            </div>
          ))}
        </div>
        <div className="rounded-lg border border-hairline bg-surface p-3">
          <NoteField label="Note on the look" value={edits.style.note} editable={editable} rows={3}
            placeholder="Palette, light, grain, what drifts from shot to shot…"
            onChange={(v) => update((x) => ({ ...x, style: v ? { note: v } : {} }))} />
        </div>
      </section>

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
  const [frames, more] = useMore(used, 12);
  const [tagOpen, setTagOpen] = useState(false);
  const sheetKey = c.sheet?.key;
  const isUsed = (key: string) => (e?.pick ? false : key === sheetKey);
  const pick = (key: string | undefined) => set({ pick: key && key !== sheetKey ? key : undefined });
  const own = new Set([...(sheetKey ? [sheetKey] : []), ...c.sheets.map((s) => s.key)]);
  const tagged = e?.shots || [];
  const asked = edits.asks.some((a) => a.kind === 'sheet' && a.target === c.id && !a.done);
  return (
    <div className="overflow-hidden rounded-lg border border-hairline bg-surface">
      <div className="grid gap-0 md:grid-cols-[240px_minmax(0,1fr)]">
        <div className="paper-matte flex items-center justify-center border-b border-hairline md:border-b-0 md:border-r">
          {c.sheet ? (
            <button type="button" onClick={() => onZoom(media(c.sheet!.url))} className="block w-full" aria-label={`Look at ${c.name}'s sheet`}>
              <img src={media(c.sheet.url)} alt={`${c.name} reference sheet`} loading="lazy" className="aspect-square w-full object-contain" />
            </button>
          ) : (
            <div className="flex aspect-square w-full flex-col items-center justify-center gap-1 p-4 text-center text-[12px] text-ink-faint">
              <ImageOff size={20} />
              No sheet: its key frames are made from the words alone.
            </div>
          )}
        </div>
        <div className="min-w-0 space-y-3 p-3">
          <div className="flex flex-wrap items-baseline gap-2">
            <h3 className="font-display text-xl font-semibold">{c.name || c.id}</h3>
            <span className="font-mono text-[11px] text-ink-faint">{c.id}</span>
            {c.voice && <Chip title="The provider voice">voice {c.voice}</Chip>}
            {c.lines.length > 0 && (
              <button type="button" onClick={() => openStage('voice', c.lines[0])}
                className="rounded-full border border-hairline px-2 py-0.5 text-[11px] text-ink-muted hover:border-ink-muted hover:text-ink">
                speaks {c.lines.length} line{c.lines.length === 1 ? '' : 's'}
              </button>
            )}
            {c.sheet?.route && <Chip>{c.sheet.route}</Chip>}
            {c.sheet?.cost != null && <Chip>{usd(c.sheet.cost)}</Chip>}
            {e?.pick && <Chip tone="leaf">sheet changed</Chip>}
            {asked && <Chip tone="amber">new sheet requested</Chip>}
            {tagged.length > 0 && <Chip tone="amber">+{tagged.length} shots tagged</Chip>}
          </div>
          {c.description && <p className="text-[13px] text-ink-muted">{c.description}</p>}
          {c.sheet && <Prompt label="Sheet prompt as sent" text={c.sheet.prompt || c.sheet.written} clamp={2} />}

          <div>
            <SectionTitle right={more}>Used in {c.shots.length} shot{c.shots.length === 1 ? '' : 's'}</SectionTitle>
            {!used.length && <p className="text-[12px] text-ink-faint">No key frame in this version was made with this sheet.</p>}
            <div className="grid gap-1.5" style={{ gridTemplateColumns: 'repeat(auto-fill, minmax(120px, 1fr))' }}>
              {frames.map(({ shot, still }) => (
                <button key={still.key} type="button" onClick={() => openShot(shot)} title={`Open shot ${shot}`}
                  className="group overflow-hidden rounded border border-hairline bg-black text-left hover:border-ink-muted">
                  <img src={media(still.url)} alt={still.id} loading="lazy" className="aspect-video w-full object-cover" />
                  <span className="block bg-surface px-1 font-mono text-[10px] text-ink-muted group-hover:text-ink">{still.id}</span>
                </button>
              ))}
            </div>
          </div>

          <div className="grid gap-3 xl:grid-cols-2">
            <div className="space-y-2">
              <div>
                <div className="mb-1 text-[11px] font-semibold uppercase tracking-wide text-ink-faint">Verdict on the sheet</div>
                <Verdicts value={e?.verdict} editable={editable} onChange={(v) => set({ verdict: v })} small />
              </div>
              <NoteField label={`Note on ${c.name || c.id}`} value={e?.note} editable={editable} onChange={(v) => set({ note: v })}
                placeholder="Face, age, costume, what drifts between frames…" />
            </div>
            <div className="space-y-2">
              <Retakes view={view} edits={edits} update={update} editable={editable} kind="sheet" target={c.id}
                prompt={c.sheet?.prompt || c.sheet?.written || c.description} route={c.sheet?.route}
                label={c.sheet ? 'Request a new sheet' : 'Request a sheet'} />
              <button type="button" onClick={() => setTagOpen(!tagOpen)} aria-expanded={tagOpen}
                className="inline-flex items-center gap-1 text-[12px] text-ink-muted hover:text-ink">
                {tagOpen ? <ChevronDown size={13} /> : <ChevronRight size={13} />}
                <Tags size={13} /> Tag shots with this sheet{tagged.length ? ` (${tagged.length} tagged)` : ''}
              </button>
              {tagOpen && <TagShots view={view} uses={c.shots} tagged={tagged} editable={editable} onChange={(s) => set({ shots: s })} />}
            </div>
          </div>

          <details className="group">
            <summary className="cursor-pointer text-[12px] text-ink-muted hover:text-ink">
              Earlier sheets ({c.sheets.length} in this version, and any from other versions)
            </summary>
            <div className="mt-2 space-y-3">
              {c.sheets.length > 0 && (
                <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fill, minmax(160px, 1fr))' }}>
                  {c.sheets.map((s) => (
                    <div key={s.key} className={cx('overflow-hidden rounded-md border bg-surface', e?.pick === s.key ? 'border-leaf' : 'border-hairline')}>
                      <button type="button" onClick={() => onZoom(media(s.url))} className="block w-full bg-black" aria-label={`Look at ${s.key}`}>
                        <img src={media(s.url)} alt={s.key} loading="lazy" className="aspect-square w-full object-contain" />
                      </button>
                      <div className="space-y-1 p-1.5 text-[11px] text-ink-muted">
                        <div className="truncate font-mono">{s.frame || s.key.split('/').pop()}{s.route ? ` · ${s.route}` : ''}</div>
                        <UseTake inUse={isUsed(s.key)} picked={e?.pick === s.key} editable={editable} onUse={() => pick(s.key)} onUndo={() => pick(undefined)} />
                      </div>
                    </div>
                  ))}
                </div>
              )}
              <TakeRefs view={view} takes={takes} slots={[`image:REF_${c.id}`]} as="image" skip={own} inUse={isUsed}
                picked={e?.pick} editable={editable} onPick={pick} onZoom={onZoom} />
            </div>
          </details>
        </div>
      </div>
    </div>
  );
}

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

function TagShots({ view, uses, tagged, editable, onChange }: {
  view: FilmView; uses: string[]; tagged: string[]; editable: boolean; onChange: (s: string[]) => void;
}) {
  const using = new Set(uses);
  const on = new Set(tagged);
  const flip = (id: string) => {
    const next = new Set(on);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    onChange(view.shots.map((s) => s.id).filter((x) => next.has(x)));
  };
  return (
    <div className="space-y-1.5 rounded-md border border-hairline bg-canvas p-2">
      <p className="text-[11px] text-ink-faint">
        Dark: already made with the sheet. Tagged shots get the sheet among their key frame's references when the request runs.
      </p>
      {view.acts.map((a) => (
        <div key={a.id}>
          <div className="text-[10px] text-ink-faint">{a.zh || a.en}</div>
          <div className="flex flex-wrap gap-1">
            {a.shots.map((id) => (
              <button key={id} type="button" disabled={!editable || using.has(id)} aria-pressed={on.has(id)} onClick={() => flip(id)}
                title={using.has(id) ? `${id} already uses the sheet` : on.has(id) ? `Untag ${id}` : `Tag ${id}`}
                className={cx('rounded px-1.5 py-0.5 font-mono text-[10.5px]',
                  using.has(id) ? 'bg-ink-muted text-white' : on.has(id) ? 'bg-amber text-white' : 'bg-surface text-ink-muted hover:text-ink',
                  !editable && !using.has(id) && 'opacity-60')}>
                {id}
              </button>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}
