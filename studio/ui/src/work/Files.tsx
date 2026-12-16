// Files: the version's text files and what each one is for. First how they feed each other, step by step (what each
// step reads, what it makes, where its exact requests are kept); then every file, grouped by role (the source written
// by hand, the copies to read, what one step makes for the next, the ledger, the notes), each with who writes it and
// who reads it, opening as text. Then the pictures in the notes and the renders.
import { Download, FileText, Image as ImageIcon, LoaderCircle } from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import { api, media } from '../api';
import { bytes, cx, when } from '../util';
import type { Role, StepId } from './files';
import { PIPELINE, roleOf, ROLES, STEP_NAME, STEP_NUMBER } from './files';
import type { StageProps } from './stage';

export function Files(p: StageProps) {
  const { view, item, setItem, openStage } = p;
  const have = useMemo(() => new Set(view.records.map((r) => r.key)), [view.records]);
  const first = view.records.find((r) => r.key === 'film/film.py')?.key || view.records[0]?.key || null;
  const key = item && have.has(item) ? item : first;
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    if (!key) return;
    let alive = true;
    setBusy(true);
    setErr(null);
    api.record(view.area, view.film, key, view.version)
      .then((t) => {
        if (!alive) return;
        let shown = t;
        if (key.endsWith('.json')) {
          try {
            shown = JSON.stringify(JSON.parse(t), null, 2);
          } catch { /* as it is */ }
        }
        setText(shown);
      })
      .catch((e) => alive && setErr(String(e.message || e)))
      .finally(() => alive && setBusy(false));
    return () => {
      alive = false;
    };
  }, [key, view.area, view.film, view.version]);

  const groups = useMemo(() => {
    const by = new Map<Role, { key: string; bytes: number }[]>();
    for (const r of view.records) {
      const role = roleOf(r.key).role;
      by.set(role, [...(by.get(role) || []), r]);
    }
    return ROLES.filter((g) => by.has(g.id)).map((g) => ({ ...g, files: by.get(g.id)! }));
  }, [view.records]);
  const pick = (k: string) => {
    setItem(k);
    document.getElementById('file-text')?.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
  };
  const fileChip = (k: string) => (have.has(k)
    ? <button key={k} type="button" onClick={() => pick(k)} className="font-mono text-[11px] text-ink underline decoration-hairline underline-offset-2 hover:decoration-ink">{k}</button>
    : <span key={k} className="font-mono text-[11px] text-ink-faint">{k}</span>);
  const stepChip = (id: StepId) => (
    <button key={id} type="button" onClick={() => openStage(id)}
      className="rounded-full border border-hairline px-1.5 py-px text-[10.5px] text-ink-muted hover:border-ink-muted hover:text-ink">
      {STEP_NUMBER[id]} {STEP_NAME[id]}
    </button>
  );
  const role = key ? roleOf(key) : null;
  const m = view.meta;
  const images = view.notes.filter((n) => n.kind === 'image');

  return (
    <div className="space-y-6">
      <div className="border-b border-hairline pb-3">
        <h2 className="font-display text-2xl font-semibold tracking-tight">Files</h2>
        <p className="mt-0.5 max-w-3xl text-[13px] text-ink-muted">
          What each text file of version {view.version} is for: film.py is the source every step reads; the others are
          copies of it to read, what one step hands the next, or a record of what was sent to the models.
        </p>
      </div>

      <section>
        <h3 className="mb-2 text-[11px] font-semibold uppercase tracking-wide text-ink-faint">How the files feed each other</h3>
        <div className="overflow-x-auto rounded-lg border border-hairline bg-surface">
          <table className="w-full min-w-[760px] text-left text-[12px]">
            <thead className="border-b border-hairline text-[10.5px] uppercase tracking-wide text-ink-faint">
              <tr>
                <th className="px-3 py-2 font-semibold">Step</th>
                <th className="px-3 py-2 font-semibold">Made from</th>
                <th className="px-3 py-2 font-semibold">Model</th>
                <th className="px-3 py-2 font-semibold">Makes</th>
                <th className="px-3 py-2 font-semibold">Exact requests kept in</th>
              </tr>
            </thead>
            <tbody>
              {PIPELINE.map((s) => (
                <tr key={s.step} className="border-t border-hairline align-top first:border-t-0">
                  <td className="whitespace-nowrap px-3 py-2">{stepChip(s.step)}</td>
                  <td className="px-3 py-2">
                    <ul className="space-y-0.5">
                      {s.reads.map((r, i) => (
                        <li key={i}>
                          {r.what}{r.file && <> · {fileChip(r.file)}</>}
                          {r.from && r.from !== s.step && <span className="text-ink-faint"> ({STEP_NUMBER[r.from]})</span>}
                        </li>
                      ))}
                    </ul>
                  </td>
                  <td className="px-3 py-2 text-ink-muted">{s.model}</td>
                  <td className="px-3 py-2">
                    <ul className="space-y-0.5">{s.makes.map((x, i) => <li key={i}>{x.what}{x.file && <> · {fileChip(x.file)}</>}</li>)}</ul>
                  </td>
                  <td className="px-3 py-2">{s.sent.length ? <span className="flex flex-col gap-0.5">{s.sent.map(fileChip)}</span> : <span className="text-ink-faint">—</span>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <div className="grid gap-4 lg:grid-cols-[400px_minmax(0,1fr)]">
        <nav aria-label="Files" className="space-y-3">
          {groups.map((g) => (
            <section key={g.id}>
              <h3 className="text-[11px] font-semibold uppercase tracking-wide text-ink-faint">{g.title}</h3>
              {g.hint && <p className="mb-1 text-[11.5px] text-ink-faint">{g.hint}</p>}
              <div className="overflow-hidden rounded-lg border border-hairline bg-surface">
                {g.files.map((r, i) => {
                  const x = roleOf(r.key);
                  return (
                    <button key={r.key} type="button" onClick={() => pick(r.key)} aria-current={key === r.key ? 'true' : undefined}
                      className={cx('block w-full px-2.5 py-1.5 text-left', i > 0 && 'border-t border-hairline',
                        key === r.key ? 'bg-ink text-white' : 'hover:bg-canvas')}>
                      <span className="flex items-center gap-2 font-mono text-[11.5px]">
                        <FileText size={12} className="shrink-0 opacity-70" />
                        <span className="min-w-0 flex-1 truncate">{r.key}</span>
                        <span className="shrink-0 opacity-60">{bytes(r.bytes)}</span>
                      </span>
                      {x.what && <span className={cx('mt-0.5 line-clamp-2 block text-[11.5px]', key === r.key ? 'text-white/75' : 'text-ink-muted')}>{x.what}</span>}
                    </button>
                  );
                })}
              </div>
            </section>
          ))}
        </nav>
        <div id="file-text" className="min-w-0 scroll-mt-20 self-start rounded-lg border border-hairline bg-surface lg:sticky lg:top-[76px]">
          <div className="border-b border-hairline px-3 py-2">
            <div className="flex items-center justify-between gap-2 font-mono text-[12.5px] font-semibold">
              <span className="truncate">{key || 'Pick a file'}</span>
              {busy && <LoaderCircle size={14} className="animate-spin text-ink-faint" />}
            </div>
            {role?.what && <p className="mt-1 text-[12px] text-ink-muted">{role.what}</p>}
            {role && (role.made || role.read) && (
              <dl className="mt-1.5 grid grid-cols-[72px_minmax(0,1fr)] gap-x-2 gap-y-0.5 text-[11.5px]">
                {role.made && <><dt className="text-ink-faint">Written by</dt><dd>{role.made}</dd></>}
                {role.read && <><dt className="text-ink-faint">Read by</dt><dd>{role.read}</dd></>}
                {role.steps.length > 0 && <><dt className="text-ink-faint">Shown in</dt><dd className="flex flex-wrap gap-1">{role.steps.map(stepChip)}</dd></>}
              </dl>
            )}
          </div>
          {err && <p className="p-3 text-[12px] text-cinnabar">{err}</p>}
          {key && !err && (
            <pre className="max-h-[62vh] overflow-auto whitespace-pre-wrap break-words p-3 font-mono text-[11.5px] leading-relaxed">{text}</pre>
          )}
        </div>
      </div>

      <section className="rounded-lg border border-hairline bg-surface p-4 text-[13px]">
        <h3 className="mb-2 text-[11px] font-semibold uppercase tracking-wide text-ink-faint">This version</h3>
        <dl className="grid gap-x-8 gap-y-1.5 sm:grid-cols-2">
          <Row k="Version" v={`${view.version} of ${view.latest}${m.label ? ` · «${m.label}»` : ''}`} />
          <Row k="Saved" v={`${when(m.saved)} by ${m.by || '?'}`} />
          <Row k="What" v={m.what || ''} />
          {m.note && <Row k="Note" v={m.note} />}
          {m.parent && <Row k="Parent" v={m.parent} />}
          {m.restoredFrom && <Row k="Content from" v={`version ${m.restoredFrom}`} />}
          {m.basedOn && <Row k="Based on" v={`version ${m.basedOn}`} />}
          {m.commit && <Row k="Code" v={m.commit.slice(0, 12)} mono />}
          {m.session && <Row k="Session" v={m.session} mono />}
          <Row k="Holds" v={`${view.records.length} text files, ${m.files} pictures, clips and recordings, ${m.renders} renders · ${bytes(m.bytes)}`} />
        </dl>
      </section>
      {images.length > 0 && (
        <section>
          <h3 className="mb-2 text-[11px] font-semibold uppercase tracking-wide text-ink-faint">Pictures in the notes</h3>
          <div className="grid grid-cols-2 gap-2 md:grid-cols-4">
            {images.map((n) => (
              <a key={n.key} href={media(n.url || '')} target="_blank" rel="noreferrer"
                className="overflow-hidden rounded-md border border-hairline bg-surface">
                <img src={media(n.url || '')} alt={n.key} loading="lazy" className="aspect-video w-full object-cover" />
                <div className="flex items-center gap-1 truncate px-2 py-1 font-mono text-[10px] text-ink-muted">
                  <ImageIcon size={10} /> {n.key}
                </div>
              </a>
            ))}
          </div>
        </section>
      )}
      <section>
        <h3 className="mb-2 text-[11px] font-semibold uppercase tracking-wide text-ink-faint">Renders</h3>
        <div className="divide-y divide-hairline rounded-lg border border-hairline bg-surface">
          {view.renders.map((r) => (
            <a key={r.key} href={media(r.url)} target="_blank" rel="noreferrer"
              className="flex items-center gap-3 px-3 py-2 text-[12px] hover:bg-canvas">
              <Download size={13} className="text-ink-faint" />
              <span className="font-mono">{r.key}</span>
              <span className="ml-auto text-ink-faint">{bytes(r.bytes)}</span>
            </a>
          ))}
          {!view.renders.length && <p className="px-3 py-2 text-[12px] text-ink-faint">None.</p>}
        </div>
      </section>
    </div>
  );
}

function Row({ k, v, mono }: { k: string; v: string; mono?: boolean }) {
  return (
    <div className="flex gap-3">
      <dt className="w-24 shrink-0 text-ink-faint">{k}</dt>
      <dd className={cx('min-w-0 break-words', mono && 'font-mono text-[12px]')}>{v}</dd>
    </div>
  );
}
