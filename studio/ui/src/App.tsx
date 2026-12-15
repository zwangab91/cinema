import { LogOut } from 'lucide-react';
import { useEffect, useState } from 'react';
import { api } from './api';
import { Library } from './pages/Library';
import { Versions } from './pages/Versions';
import { Workspace } from './pages/Workspace';
import type { Me } from './types';
import { cx, useRoute } from './util';

export function App() {
  const [me, setMe] = useState<Me | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [route, go] = useRoute();
  useEffect(() => {
    api.me().then(setMe).catch((e) => setErr(e.message));
  }, []);

  const film = route.page !== 'library' ? route : null;
  const nav = [
    { label: 'Library', on: route.page === 'library', go: () => go({ page: 'library' }) },
    ...(film
      ? [
          { label: 'Versions', on: route.page === 'versions', go: () => go({ page: 'versions', area: film.area, film: film.film }) },
          {
            label: 'Workspace',
            on: route.page === 'film',
            go: () => go({ page: 'film', area: film.area, film: film.film, version: null, stage: 'screening', shot: null, t: null }),
          },
        ]
      : []),
  ];

  return (
    <div className="min-h-screen">
      <header className="sticky top-0 z-30 border-b border-hairline bg-canvas/95 backdrop-blur-sm">
        <div className="mx-auto flex h-14 max-w-[1600px] items-center gap-8 px-4 lg:px-6">
          <button type="button" onClick={() => go({ page: 'library' })} className="flex shrink-0 items-center gap-2 font-display text-xl font-semibold tracking-tight">
            <span className="inline-flex h-7 w-7 items-center justify-center rounded-md bg-cinnabar text-[15px] text-white">影</span>
            Cinema Studio
          </button>
          <nav className="flex items-center gap-6">
            {nav.map((n) => (
              <button key={n.label} type="button" onClick={n.go}
                className={cx('relative py-4 text-[13px] font-medium', n.on ? 'text-ink' : 'text-ink-muted hover:text-ink')}>
                {n.label}
                {n.on && <span className="absolute inset-x-0 bottom-0 h-0.5 rounded bg-cinnabar" />}
              </button>
            ))}
            {film && <span className="hidden truncate font-mono text-[12px] text-ink-faint md:inline">{film.area}/{film.film}</span>}
          </nav>
          <div className="ml-auto flex items-center gap-3 text-[12px] text-ink-muted">
            {me?.demo && <span className="rounded-full bg-amber/15 px-2 py-0.5 text-amber">demo: saves stay in this browser</span>}
            {me && (
              <span className="rounded-full bg-muted px-2 py-0.5">
                {me.canEdit ? 'can edit' : me.role === 'view' || me.role === 'read' ? 'view only' : me.canRead ? 'read-only' : 'signed out'}
              </span>
            )}
            {me?.signIn && me.role && (
              <button type="button" title="Sign out" className="rounded p-1 hover:bg-muted"
                onClick={() => api.logout().then(() => location.reload())}>
                <LogOut size={15} />
              </button>
            )}
          </div>
        </div>
      </header>
      {err && <p className="p-10 text-center text-cinnabar">{err}</p>}
      {me && !me.canRead && <SignIn me={me} onIn={setMe} />}
      {me?.canRead && route.page === 'library' && <Library go={go} />}
      {me?.canRead && route.page === 'versions' && <Versions me={me} area={route.area} film={route.film} go={go} />}
      {me?.canRead && route.page === 'film' && (
        <Workspace key={`${route.area}/${route.film}/${route.version ?? 'edit'}`} me={me} area={route.area} film={route.film}
          version={route.version} stage={route.stage} shot={route.shot} t={route.t} go={go} />
      )}
    </div>
  );
}

function SignIn({ me, onIn }: { me: Me; onIn: (m: Me) => void }) {
  const [pw, setPw] = useState('');
  const [err, setErr] = useState<string | null>(null);
  if (!me.signIn) return <p className="mx-auto max-w-lg p-10 text-center text-ink-muted">{me.readOnly}</p>;
  return (
    <form className="mx-auto mt-[12vh] max-w-sm rounded-2xl border border-hairline bg-surface p-7"
      onSubmit={(e) => {
        e.preventDefault();
        setErr(null);
        api.login(pw).then((r) => onIn(r.me)).catch((x) => setErr(x.message));
      }}>
      <h1 className="font-display text-2xl font-semibold">Sign in</h1>
      <p className="mb-4 mt-1 text-[13px] text-ink-muted">The studio password edits; the view password only looks.</p>
      <input type="password" autoFocus value={pw} onChange={(e) => setPw(e.target.value)} placeholder="Password"
        className="w-full rounded-lg border border-hairline px-3 py-2 outline-none focus:border-ink-muted" />
      <button type="submit" className="mt-3 w-full rounded-lg bg-ink py-2 font-semibold text-white">Sign in</button>
      {err && <p className="mt-2 text-[13px] text-cinnabar">{err}</p>}
    </form>
  );
}
