// The version itself: who saved it and why, its records as text (screenplay, shot list, timeline, prompts, the
// journal of model requests), its notes and pictures, and its renders.
import { Download, FileText, Image as ImageIcon, LoaderCircle } from 'lucide-react';
import { useEffect, useState } from 'react';
import { api, media } from '../api';
import type { FilmView } from '../types';
import { bytes, cx, when } from '../util';

export function Records({ view }: { view: FilmView }) {
  const [key, setKey] = useState<string | null>(view.records.find((r) => r.key === 'notes/CHANGES.md')?.key || null);
  const [text, setText] = useState<string>('');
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
  const m = view.meta;
  const images = view.notes.filter((n) => n.kind === 'image');
  return (
    <div className="space-y-5">
      <section className="rounded-lg border border-hairline bg-surface p-4 text-[13px]">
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
          <Row k="Holds" v={`${view.records.length} records, ${m.files} files, ${m.renders} renders · ${bytes(m.bytes)}`} />
        </dl>
      </section>
      <div className="grid gap-4 lg:grid-cols-[260px_minmax(0,1fr)]">
        <nav className="max-h-[70vh] overflow-auto rounded-lg border border-hairline bg-surface p-1">
          {view.records.map((r) => (
            <button key={r.key} type="button" onClick={() => setKey(r.key)}
              className={cx('flex w-full items-center gap-2 rounded px-2 py-1.5 text-left font-mono text-[11.5px]',
                key === r.key ? 'bg-ink text-white' : 'text-ink-muted hover:bg-muted')}>
              <FileText size={12} className="shrink-0" />
              <span className="min-w-0 flex-1 truncate">{r.key}</span>
              <span className="shrink-0 opacity-60">{bytes(r.bytes)}</span>
            </button>
          ))}
        </nav>
        <div className="min-w-0 rounded-lg border border-hairline bg-surface">
          <div className="flex items-center justify-between border-b border-hairline px-3 py-2 font-mono text-[12px]">
            <span>{key || 'Pick a record'}</span>
            {busy && <LoaderCircle size={14} className="animate-spin text-ink-faint" />}
          </div>
          {err && <p className="p-3 text-[12px] text-cinnabar">{err}</p>}
          {key && !err && (
            <pre className="max-h-[66vh] overflow-auto whitespace-pre-wrap break-words p-3 font-mono text-[11.5px] leading-relaxed">{text}</pre>
          )}
        </div>
      </div>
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
