// Every film and experiment in the bucket, newest first: its latest version, its draft, its lock.
import { CircleDot, Clapperboard, FlaskConical, GitBranch, LoaderCircle, Lock } from 'lucide-react';
import { useEffect, useState } from 'react';
import { api } from '../api';
import type { Library as Lib, LibraryRow } from '../types';
import type { Route } from '../util';
import { bytes, clock, cx, when } from '../util';

export function Library({ go }: { go: (r: Route) => void }) {
  const [lib, setLib] = useState<Lib | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    api.library().then(setLib).catch((e) => setErr(e.message));
  }, []);
  if (err) return <p className="p-10 text-center text-cinnabar">{err}</p>;
  if (!lib)
    return (
      <div className="flex justify-center p-16 text-ink-faint">
        <LoaderCircle className="animate-spin" />
      </div>
    );
  return (
    <div className="mx-auto max-w-[1280px] space-y-10 px-6 py-8">
      <header>
        <h1 className="font-display text-4xl font-semibold tracking-tight">The films</h1>
        <p className="mt-2 max-w-2xl text-ink-muted">
          Every saved version of every film and experiment. Open one to watch it scene by scene and frame by frame, write
          notes on its shots, and save the notes as the film's next version.
        </p>
      </header>
      <Section title="Films" icon={Clapperboard} rows={lib.films} go={go} />
      <Section title="Experiments" icon={FlaskConical} rows={lib.experiments} go={go} />
    </div>
  );
}

function Section({ title, icon: Icon, rows, go }: { title: string; icon: typeof Clapperboard; rows: LibraryRow[]; go: (r: Route) => void }) {
  return (
    <section>
      <h2 className="mb-3 flex items-center gap-2 font-display text-2xl font-semibold">
        <Icon size={20} className="text-cinnabar" /> {title}
        <span className="font-sans text-[13px] font-normal text-ink-faint">{rows.length}</span>
      </h2>
      {!rows.length && <p className="text-ink-faint">None yet.</p>}
      <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
        {rows.map((r) => (
          <article key={`${r.area}/${r.film}`}
            className={cx('flex flex-col rounded-lg border bg-surface p-4 transition-shadow hover:shadow-sm',
              r.draft ? 'border-amber/40' : 'border-hairline')}>
            <div className="flex items-start justify-between gap-2">
              <button type="button" onClick={() => go({ page: 'film', area: r.area, film: r.film, version: null, stage: 'screening', shot: null, t: null })}
                className="min-w-0 text-left">
                <h3 className="truncate font-mono text-[14px] font-semibold hover:text-cinnabar">{r.film}</h3>
              </button>
              <div className="flex shrink-0 items-center gap-1">
                {r.locked && <span title="Golden Master" className="rounded-full bg-ink p-1 text-white"><Lock size={10} /></span>}
                <span className="rounded-full bg-muted px-2 py-0.5 font-mono text-[11px] text-ink-muted">v{r.latest.version}</span>
              </div>
            </div>
            {r.latest.label && <p className="mt-1 text-[13px] font-semibold">«{r.latest.label}»</p>}
            <p className="mt-1 line-clamp-2 text-[13px] text-ink-muted">{r.latest.what}</p>
            <p className="mt-2 font-mono text-[11px] text-ink-faint">
              {when(r.latest.saved)} · {r.latest.by}
              {r.latest.shots ? ` · ${r.latest.shots} shots` : ''}
              {r.latest.seconds ? ` · ${clock(r.latest.seconds)}` : ''} · {bytes(r.latest.bytes)}
            </p>
            {r.origin && (
              <p className="mt-1 inline-flex items-center gap-1 font-mono text-[11px] text-ink-faint">
                <GitBranch size={11} /> from {r.origin.area}/{r.origin.film}@{r.origin.version}
              </p>
            )}
            {r.draft && (
              <p className="mt-2 inline-flex items-center gap-1.5 text-[12px] text-amber">
                <CircleDot size={12} /> Unsaved notes{r.draft.stale ? ' (a newer version was saved since)' : ''}: {r.draft.what}
              </p>
            )}
            <div className="mt-auto flex gap-2 pt-3">
              <button type="button" onClick={() => go({ page: 'film', area: r.area, film: r.film, version: null, stage: 'screening', shot: null, t: null })}
                className="rounded-md bg-ink px-3 py-1.5 text-[12px] font-semibold text-white hover:bg-black">
                Open
              </button>
              <button type="button" onClick={() => go({ page: 'versions', area: r.area, film: r.film })}
                className="rounded-md border border-hairline px-3 py-1.5 text-[12px] font-semibold hover:bg-muted">
                {r.versions} version{r.versions > 1 ? 's' : ''}
              </button>
            </div>
          </article>
        ))}
      </div>
    </section>
  );
}
