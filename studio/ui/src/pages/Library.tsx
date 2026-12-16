// The Library (Paperwing's "Google Cloud Library"): every saved production, films then experiments, newest first, as
// cards with the folder, the title, a line of counts, and Open in Google Cloud, History, the Golden Master lock and
// Load. The same cards open over the Workspace with Browse.
import { LoaderCircle } from 'lucide-react';
import { useAsk } from '../ask';
import type { Me } from '../types';
import type { Route } from '../util';
import { LibraryHead, placeName, Productions, storeName, useLibrary } from './Cloud';

export function Library({ me, go }: { me: Me; go: (r: Route) => void }) {
  const { lib, cards, err, refresh } = useLibrary();
  const [ask, asking] = useAsk();
  return (
    <div className="mx-auto max-w-[1280px] space-y-5 px-6 py-8">
      {asking}
      <header>
        <h1 className="font-display text-4xl font-semibold tracking-tight">{placeName(me)} Library</h1>
        <p className="mt-1 font-mono text-[12px] text-ink-faint">{me.bucket ? 'Cloud Storage' : 'Store'} / {storeName(lib?.store ?? me.store)}</p>
        <p className="mt-2 max-w-2xl text-ink-muted">
          Every saved production. Load one to work through its pipeline step by step, from the story to the film; edits
          are synced{me.bucket ? ' to Google Cloud' : ''} as its next version, and every earlier version stays in its history.
        </p>
      </header>
      <LibraryHead me={me} lib={lib} onRefresh={refresh} busy={!lib && !err} />
      {err && <p className="p-10 text-center text-cinnabar">{err}</p>}
      {!lib && !err && <div className="flex justify-center p-16 text-ink-faint"><LoaderCircle className="animate-spin" /></div>}
      {lib && <Productions me={me} lib={lib} cards={cards} go={go} ask={ask} refresh={refresh} />}
    </div>
  );
}
