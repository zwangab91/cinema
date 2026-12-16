import { CircleHelp, LogOut } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { api } from './api';
import { Library } from './pages/Library';
import { Versions } from './pages/Versions';
import { Workspace } from './pages/Workspace';
import type { Me } from './types';
import { cx, useRoute } from './util';
import { KEYS } from './work/player';

export function App() {
  const [me, setMe] = useState<Me | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [route, go] = useRoute();
  useEffect(() => {
    api.me().then(setMe).catch((e) => setErr(e.message));
  }, []);

  useEffect(() => {
    window.scrollTo(0, 0);
  }, [route.page]);

  const film = route.page !== 'library' ? route : null;
  const nav = [
    { label: 'Library', on: route.page === 'library', go: () => go({ page: 'library' }) },
    ...(film
      ? [
          { label: 'History', on: route.page === 'versions', go: () => go({ page: 'versions', area: film.area, film: film.film }) },
          {
            label: 'Pipeline',
            on: route.page === 'film',
            go: () => go({ page: 'film', area: film.area, film: film.film, version: null, stage: 'story', shot: null, t: null }),
          },
        ]
      : []),
  ];

  return (
    <div className="min-h-screen">
      <header className="sticky top-0 z-30 border-b border-hairline bg-[#171717]">
        <div className="mx-auto flex h-12 max-w-[1600px] items-center gap-6 px-4 lg:px-6">
          <button type="button" onClick={() => go({ page: 'library' })} className="flex shrink-0 items-center gap-2">
            <span className="font-poem inline-flex h-6 w-6 items-center justify-center rounded-[4px] bg-cinnabar text-[13px] font-semibold text-white">影</span>
            <span className="font-display text-[16px] font-semibold">Cinema Studio</span>
          </button>
          <nav className="flex h-full items-stretch gap-1">
            {nav.map((n) => (
              <button key={n.label} type="button" onClick={n.go} aria-current={n.on ? 'page' : undefined}
                className={cx('relative px-2.5 text-[13px] font-medium', n.on ? 'text-ink' : 'text-ink-muted hover:text-ink')}>
                {n.label}
                {n.on && <span className="absolute inset-x-2.5 bottom-0 h-0.5 bg-ink" />}
              </button>
            ))}
          </nav>
          <div className="ml-auto flex items-center gap-2 text-[12px] text-ink-muted">
            {film && <Shortcuts />}
            {me?.demo && <span className="rounded-md border border-amber/30 px-2 py-0.5 text-amber">Demo: edits stay in this browser</span>}
            {me && (
              <span className="rounded-md border border-hairline px-2 py-0.5">
                {me.canEdit ? 'Can edit' : me.role === 'view' || me.role === 'read' ? 'View only' : me.canRead ? 'Read-only' : 'Signed out'}
              </span>
            )}
            {me?.signIn && me.role && (
              <button type="button" title="Sign out" aria-label="Sign out" className="rounded-md p-1.5 hover:bg-muted hover:text-ink"
                onClick={() => api.logout().then(() => location.reload())}>
                <LogOut size={15} />
              </button>
            )}
          </div>
        </div>
      </header>
      {err && <p className="p-10 text-center text-cinnabar">{err}</p>}
      {me && !me.canRead && <SignIn me={me} onIn={setMe} />}
      {me?.canRead && route.page === 'library' && <Library me={me} go={go} />}
      {me?.canRead && route.page === 'versions' && <Versions me={me} area={route.area} film={route.film} go={go} />}
      {me?.canRead && route.page === 'film' && (
        <Workspace key={`${route.area}/${route.film}/${route.version ?? 'edit'}`} me={me} area={route.area} film={route.film}
          version={route.version} stage={route.stage} shot={route.shot} t={route.t} item={route.item ?? null} go={go} />
      )}
    </div>
  );
}

function SignIn({ me, onIn }: { me: Me; onIn: (m: Me) => void }) {
  const [pw, setPw] = useState('');
  const [err, setErr] = useState<string | null>(null);
  if (!me.signIn) return <p className="mx-auto max-w-lg p-10 text-center text-ink-muted">{me.readOnly}</p>;
  return (
    <form className="mx-auto mt-[12vh] max-w-sm rounded-xl border border-hairline bg-surface p-7"
      onSubmit={(e) => {
        e.preventDefault();
        setErr(null);
        api.login(pw).then((r) => onIn(r.me)).catch((x) => setErr(x.message));
      }}>
      <h1 className="font-display text-2xl font-semibold">Sign in</h1>
      <p className="mb-4 mt-1 text-[13px] text-ink-muted">The studio password edits; the view password only looks.</p>
      <input type="password" autoFocus value={pw} onChange={(e) => setPw(e.target.value)} placeholder="Password"
        className="w-full rounded-lg border border-hairline bg-canvas px-3 py-2 outline-none focus:border-ink-muted" />
      <button type="submit" className="mt-3 w-full rounded-lg bg-ink py-2 font-semibold text-canvas">Sign in</button>
      {err && <p className="mt-2 text-[13px] text-cinnabar">{err}</p>}
    </form>
  );
}

/** The "?" in the header: the keyboard shortcuts (they are not listed on the pages). */
function Shortcuts() {
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const key = (e: KeyboardEvent) => e.key === 'Escape' && setOpen(false);
    const click = (e: MouseEvent) => box.current && !box.current.contains(e.target as Node) && setOpen(false);
    window.addEventListener('keydown', key);
    window.addEventListener('mousedown', click);
    return () => {
      window.removeEventListener('keydown', key);
      window.removeEventListener('mousedown', click);
    };
  }, [open]);
  return (
    <div ref={box} className="relative">
      <button type="button" aria-label="Keyboard shortcuts" aria-expanded={open} title="Keyboard shortcuts" onClick={() => setOpen(!open)}
        className="rounded p-1 hover:bg-muted hover:text-ink">
        <CircleHelp size={16} />
      </button>
      {open && (
        <div role="dialog" aria-label="Keyboard shortcuts"
          className="absolute right-0 top-9 z-40 w-72 rounded-lg border border-hairline bg-surface p-3 text-[12px] text-ink shadow-xl">
          <div className="mb-2 font-semibold">Keys when watching a film or a clip</div>
          <dl className="space-y-1">
            {KEYS.map(([k, what]) => (
              <div key={k} className="flex gap-3">
                <dt className="w-24 shrink-0 font-mono text-ink-muted">{k}</dt>
                <dd>{what}</dd>
              </div>
            ))}
          </dl>
          <p className="mt-2 text-[11px] text-ink-faint">They do nothing while you type in a box.</p>
        </div>
      )}
    </div>
  );
}
