// Step 03 · Key frames, and Step 04 · Clips: one row per shot, its inputs on the left (the text from 01 Story, the
// pictures it was sent with, the model) and what came back on the right; the prompt as it was sent under it. Or every
// key frame on one contact sheet, every clip in one grid. A picture opens the shot, where a take is picked or retaken.
import { ArrowRight, Film } from 'lucide-react';
import { useMemo, useState } from 'react';
import { media } from '../api';
import type { Edits, FilmView, Shot, Still, Verdict } from '../types';
import { clock, cx, usd, VERDICT_STYLE } from '../util';
import { Clips } from './Clips';
import { Frames } from './Frames';
import { Chip, Prompt, Tabs } from './kit';
import { shotLinks } from './Script';
import type { StageProps } from './stage';
import { StepHead } from './Step';
import { motionText } from './Story';

type Mode = 'rows' | 'grid';
const MODE = 'cinema.step.mode';
const FILTERS = ['all', 'noted', 'keep', 'fix', 'retake'] as const;
type Filter = (typeof FILTERS)[number];

function useMode(): [Mode, (m: Mode) => void] {
  const [m, set] = useState<Mode>(() => {
    try {
      return localStorage.getItem(MODE) === 'grid' ? 'grid' : 'rows';
    } catch {
      return 'rows';
    }
  });
  return [m, (x) => {
    set(x);
    try {
      localStorage.setItem(MODE, x);
    } catch { /* private mode */ }
  }];
}

const keep = (only: Filter, edits: Edits, s: Shot) => {
  const e = edits.shots[s.id];
  if (only === 'all') return true;
  if (only === 'noted') return !!(e?.note || e?.marks?.length);
  return e?.verdict === (only as Verdict);
};

function Toolbar({ mode, setMode, only, setOnly, n, what }: {
  mode: Mode; setMode: (m: Mode) => void; only: Filter; setOnly: (f: Filter) => void; n: number; what: string;
}) {
  return (
    <div className="flex flex-wrap items-center gap-2 text-[12px]">
      {FILTERS.map((k) => (
        <button key={k} type="button" onClick={() => setOnly(k)}
          className={cx('rounded-full border px-2.5 py-1', only === k ? 'border-ink bg-ink text-white' : 'border-hairline bg-surface text-ink-muted hover:bg-muted')}>
          {k === 'all' ? `All shots (${n})` : k === 'noted' ? 'With notes' : VERDICT_STYLE[k].label}
        </button>
      ))}
      <span className="ml-auto">
        <Tabs label="Show" items={[{ id: 'rows', label: 'With prompts' }, { id: 'grid', label: what }] as const} on={mode} onPick={setMode} />
      </span>
    </div>
  );
}

/** The model's name for a route id, as the routes list gives it. */
const routeName = (view: FilmView, id?: string) => (id ? view.routes.find((r) => r.id === id)?.name || id : null);

export function KeyFrames(p: StageProps) {
  const { view, edits, openShot } = p;
  const [mode, setMode] = useMode();
  const [only, setOnly] = useState<Filter>('all');
  const links = useMemo(() => shotLinks(view), [view]);
  const shots = view.shots.filter((s) => keep(only, edits, s));
  return (
    <div className="space-y-4">
      <StepHead step="frames" p={p} />
      <Toolbar mode={mode} setMode={setMode} only={only} setOnly={setOnly} n={view.shots.length} what="Contact sheet" />
      {mode === 'grid' ? <Frames view={view} edits={edits} onOpenShot={openShot} only={only} /> : (
        <div className="overflow-hidden rounded-lg border border-hairline bg-surface">
          {shots.map((s, i) => <FrameRow key={s.id} s={s} first={i === 0} p={p} cast={links[s.id]?.cast || []} />)}
          {!shots.length && <p className="p-8 text-center text-ink-faint">No shots match.</p>}
        </div>
      )}
    </div>
  );
}

function FrameRow({ s, first, p, cast }: { s: Shot; first: boolean; p: StageProps; cast: { id: string; name: string }[] }) {
  const { view, edits, openShot, openStage } = p;
  const e = edits.shots[s.id];
  const main = s.stills[0];
  const written = e?.still_prompt || s.prompts?.still || main?.written;
  // the pictures the frame was sent with: as recorded, else the sheets of the cast tagged in the shot
  const refs = main?.references?.length ? main.references : cast.map((c) => `REF_${c.id}`);
  const recorded = !!main?.references?.length;
  return (
    <Row first={first} s={s} verdict={e?.verdict} onOpen={() => openShot(s.id)}
      inputs={(
        <>
          <Text label="Picture text" from="01 Story" text={written} edited={!!e?.still_prompt}
            empty={s.prompts?.reuses ? `Uses the key frame of ${s.prompts.reuses}` : 'Not written'} />
          {refs.length > 0 && (
            <div className="flex flex-wrap items-center gap-1.5 text-[11px] text-ink-faint">
              <span>{recorded ? 'Sent with' : 'Sheets of the cast in it'}</span>
              {refs.map((r) => <RefThumb key={r} id={r} view={view} onOpen={(c) => openStage('cast', c)} />)}
            </div>
          )}
          <Model view={view} still={main} />
        </>
      )}
      output={main ? (
        <div className="space-y-1">
          <button type="button" onClick={() => openShot(s.id)} className="block w-full overflow-hidden rounded bg-black" title={`Open shot ${s.id}`}>
            <img src={media(main.url)} alt={main.id} loading="lazy" className="aspect-video w-full object-cover" />
          </button>
          {s.stills.length > 1 && (
            <div className="flex gap-1">
              {s.stills.slice(1).map((x) => (
                <img key={x.key} src={media(x.url)} alt={x.id} title={`${x.id}: a second pose`} loading="lazy" className="aspect-video w-16 rounded object-cover" />
              ))}
              <span className="self-center text-[10.5px] text-ink-faint">second pose</span>
            </div>
          )}
          {main.reused && <p className="text-[11px] text-ink-faint">the key frame of {main.reused}</p>}
        </div>
      ) : <Missing what="No key frame in this version" />}
      sent={main?.prompt && main.prompt !== written ? <Prompt label="Sent to the model, whole" text={main.prompt} clamp={2} /> : null}
    />
  );
}

export function ClipsStep(p: StageProps) {
  const { view, edits, openShot } = p;
  const [mode, setMode] = useMode();
  const [only, setOnly] = useState<Filter>('all');
  const shots = view.shots.filter((s) => keep(only, edits, s));
  return (
    <div className="space-y-4">
      <StepHead step="clips" p={p} />
      <Toolbar mode={mode} setMode={setMode} only={only} setOnly={setOnly} n={view.shots.length} what="Grid" />
      {mode === 'grid' ? <Clips view={view} edits={edits} onOpenShot={openShot} only={(s) => keep(only, edits, s)} /> : (
        <div className="overflow-hidden rounded-lg border border-hairline bg-surface">
          {shots.map((s, i) => <ClipRow key={s.id} s={s} first={i === 0} p={p} />)}
          {!shots.length && <p className="p-8 text-center text-ink-faint">No shots match.</p>}
        </div>
      )}
    </div>
  );
}

function ClipRow({ s, first, p }: { s: Shot; first: boolean; p: StageProps }) {
  const { view, edits, openShot, openStage } = p;
  const e = edits.shots[s.id];
  const c = s.clip;
  const start = (c?.startFrame && s.stills.find((x) => x.id === c.startFrame)) || s.stills[0];
  const written = e?.video_prompt || motionText(view, s.prompts?.video || c?.written);
  const [play, setPlay] = useState(false);
  return (
    <Row first={first} s={s} verdict={e?.verdict} onOpen={() => openShot(s.id)}
      inputs={(
        <>
          <div className="flex items-start gap-2">
            {start ? (
              <button type="button" onClick={() => openStage('frames')} title="03 Key frames" className="shrink-0">
                <img src={media(start.url)} alt={start.id} loading="lazy" className="aspect-video w-24 rounded object-cover" />
              </button>
            ) : <span className="flex aspect-video w-24 shrink-0 items-center justify-center rounded bg-muted text-[10px] text-ink-faint">no key frame</span>}
            <div className="min-w-0 text-[11px] text-ink-faint">
              First frame{start ? `: ${start.id}` : ''} <span className="whitespace-nowrap">(03 Key frames)</span>
              <div>Length {c?.seconds ? `${c.seconds} s asked, ` : ''}{s.dur.toFixed(1)} s in the cut <span className="whitespace-nowrap">(05 Sound)</span></div>
            </div>
          </div>
          <Text label="Motion text" from="01 Story" text={written} edited={!!e?.video_prompt} empty="Not written" />
          {s.camera && <div className="text-[11px] text-ink-faint">Camera: <span className="text-ink-muted">{s.camera}</span></div>}
          <Model view={view} still={c} />
        </>
      )}
      output={c ? (
        <div className="relative overflow-hidden rounded bg-black">
          {play
            ? <video src={media(c.url)} autoPlay controls playsInline className="aspect-video w-full" onEnded={() => setPlay(false)} />
            : (
              <button type="button" onClick={() => setPlay(true)} aria-label={`Play the clip of ${s.id}`} className="group block w-full">
                {start ? <img src={media(start.url)} alt="" loading="lazy" className="aspect-video w-full object-cover opacity-90 group-hover:opacity-100" />
                  : <span className="block aspect-video" />}
                <span className="absolute bottom-1.5 right-1.5 inline-flex items-center gap-1 rounded bg-black/70 px-1.5 py-0.5 text-[11px] text-white">
                  <Film size={11} /> Play
                </span>
              </button>
            )}
        </div>
      ) : <Missing what="No clip in this version" />}
      sent={c?.prompt && c.prompt !== c.written ? <Prompt label="Sent to the model, whole" text={c.prompt} clamp={2} /> : null}
    />
  );
}

function Row({ s, first, verdict, onOpen, inputs, output, sent }: {
  s: Shot; first: boolean; verdict?: Verdict; onOpen: () => void; inputs: React.ReactNode; output: React.ReactNode; sent: React.ReactNode;
}) {
  const v = verdict ? VERDICT_STYLE[verdict] : null;
  return (
    <div className={cx('p-3', !first && 'border-t border-hairline')}>
      <div className="mb-1.5 flex flex-wrap items-baseline gap-x-2">
        <button type="button" onClick={onOpen} className="font-mono text-[13px] font-semibold hover:text-cinnabar">{s.id}</button>
        <span className="font-mono text-[11px] text-ink-faint">{clock(s.start)} · {s.dur.toFixed(1)} s</span>
        <span className="min-w-0 truncate text-[12px] text-ink-muted">{s.line.zh || s.line.en || ''}</span>
        {v && <span className={cx('ml-auto rounded-full border px-2 py-0.5 text-[11px] font-semibold', v.chip)}>{v.label}</span>}
      </div>
      <div className="grid gap-3 md:grid-cols-[minmax(0,1fr)_20px_minmax(220px,300px)] md:items-start">
        <div className="min-w-0 space-y-1.5">{inputs}</div>
        <ArrowRight size={16} className="mt-10 hidden text-ink-faint md:block" />
        <div>{output}</div>
      </div>
      {sent && <div className="mt-2 rounded-md bg-canvas p-2">{sent}</div>}
    </div>
  );
}

function Text({ label, from, text, edited, empty }: { label: string; from: string; text?: string | null; edited: boolean; empty: string }) {
  return (
    <div className="text-[12.5px]">
      <div className="text-[10px] font-semibold uppercase tracking-wide text-ink-faint">{label} <span className="font-normal normal-case">· {from}</span></div>
      {text ? <p className="line-clamp-3 text-ink" title={text}>{text}</p> : <p className="text-ink-faint">{empty}</p>}
      {edited && <span className="text-[11px] text-amber">rewritten here: used by the next retake</span>}
    </div>
  );
}

function Model({ view, still }: { view: FilmView; still?: Pick<Still, 'route' | 'cost' | 'asked'> | null }) {
  const name = routeName(view, still?.route);
  if (!name) return null;
  return (
    <div className="flex flex-wrap items-center gap-1.5 text-[11px] text-ink-faint">
      Model <Chip>{name}</Chip>
      {still?.cost != null && <span>{usd(still.cost)}</span>}
    </div>
  );
}

function RefThumb({ id, view, onOpen }: { id: string; view: FilmView; onOpen: (cast: string) => void }) {
  const c = view.cast.find((x) => x.sheet?.id === id || `REF_${x.id}` === id);
  if (c?.sheet)
    return (
      <button type="button" onClick={() => onOpen(c.id)} title={`${c.name}'s sheet (02 Cast & Look)`}
        className="inline-flex items-center gap-1 rounded border border-hairline bg-canvas py-px pl-px pr-1.5 hover:border-ink-muted">
        <img src={media(c.sheet.url)} alt="" loading="lazy" className="h-5 w-5 rounded-sm object-cover" />
        <span className="text-ink-muted">{c.name}</span>
      </button>
    );
  const shot = view.shots.find((s) => s.stills.some((x) => x.id === id));
  const st = shot?.stills.find((x) => x.id === id);
  if (st)
    return (
      <span title={`${id}: edited from this key frame`} className="inline-flex items-center gap-1 rounded border border-hairline bg-canvas py-px pl-px pr-1.5">
        <img src={media(st.url)} alt="" loading="lazy" className="h-5 w-8 rounded-sm object-cover" />
        <span className="font-mono text-ink-muted">{id}</span>
      </span>
    );
  return <Chip>{id}</Chip>;
}

function Missing({ what }: { what: string }) {
  return <div className="flex aspect-video items-center justify-center rounded border border-dashed border-hairline text-[11px] text-ink-faint">{what}</div>;
}
