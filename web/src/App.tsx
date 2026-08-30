import { useCallback, useEffect, useState } from 'react';
import Header from './components/Header';
import UnlockGate from './components/UnlockGate';
import HomePage from './components/HomePage';
import CommitmentsPage from './components/CommitmentsPage';
import GoalsPage from './components/GoalsPage';
import ImportPage from './components/ImportPage';
import SettingsPage from './components/SettingsPage';
import { useVault, type VaultStatus } from './state/VaultContext';

type PageId = 'home' | 'commitments' | 'goals' | 'import' | 'settings';

const PAGES: { id: PageId; label: string }[] = [
  { id: 'home', label: 'reality' },
  { id: 'commitments', label: 'commitments' },
  { id: 'goals', label: 'goals' },
  { id: 'import', label: 'import' },
  { id: 'settings', label: 'settings' },
];

function currentHash(): { route: string; page: PageId } {
  const cleaned = window.location.hash.replace(/^#\/?/, '');
  const base = cleaned.split('?')[0];
  const page = PAGES.some((p) => p.id === base) ? (base as PageId) : 'home';
  return { route: base, page };
}

export default function App() {
  const vault = useVault();
  const [hash, setHash] = useState(currentHash);
  const unlocked = vault.status === 'unlocked';

  useEffect(() => {
    const onHash = () => setHash(currentHash());
    window.addEventListener('hashchange', onHash);
    return () => window.removeEventListener('hashchange', onHash);
  }, []);

  const navigate = useCallback((id: PageId, query = '') => {
    window.location.hash = `#/${id}${query}`;
    setHash(currentHash());
  }, []);

  const activePage = unlocked ? hash.page : 'home';
  const activeRoute = unlocked ? hash.route : '';

  return (
    <div className="flex min-h-full flex-col bg-white">
      <Header />
      {unlocked && (
        <nav className="border-0 border-b border-slate-200 bg-white">
          <div className="mx-auto flex max-w-3xl items-center gap-5 px-4">
            {PAGES.map((p) => {
              const active = p.id === activePage;
              return (
                <a
                  key={p.id}
                  href={`#/${p.id}`}
                  className={
                    active
                      ? 'border-0 border-b-2 border-emerald-600 py-2 text-[13px] font-medium text-emerald-700'
                      : 'border-0 border-b-2 border-transparent py-2 text-[13px] text-slate-500 hover:text-slate-900'
                  }
                >
                  {p.label}
                </a>
              );
            })}
          </div>
        </nav>
      )}
      <main className="mx-auto w-full max-w-3xl flex-1 px-4 py-6">
        {unlocked ? (
          <>
            {activePage === 'home' && <HomePage onNavigate={navigate} />}
            {activePage === 'commitments' && <CommitmentsPage />}
            {activePage === 'goals' && <GoalsPage route={activeRoute} />}
            {activePage === 'import' && <ImportPage />}
            {activePage === 'settings' && <SettingsPage />}
            {activePage !== 'settings' && (
              <LockStrip status={vault.status} onLock={() => vault.lock()} />
            )}
          </>
        ) : (
          <UnlockGate mode={vault.status} error={vault.error} />
        )}
      </main>
    </div>
  );
}

function LockStrip({ status, onLock }: { status: VaultStatus; onLock: () => void }) {
  const [confirming, setConfirming] = useState(false);

  const arm = () => {
    setConfirming(true);
    window.setTimeout(() => setConfirming(false), 4000);
  };

  return (
    <footer className="mt-12 border-0 border-t border-slate-200 pt-3">
      <div className="flex items-center justify-between">
        <span className="text-[12px] text-slate-400">
          unlocked in this tab // ur data never leaves this disk
        </span>
        {confirming ? (
          <span className="text-[12px] text-slate-500">
            sure?{' '}
            <button type="button" className="btn-ghost" onClick={onLock}>
              lock now
            </button>
            <span className="mx-1 text-slate-300">/</span>
            <button type="button" className="btn-ghost" onClick={() => setConfirming(false)}>
              no
            </button>
          </span>
        ) : (
          <button type="button" className="btn-ghost" onClick={arm}>
            lock vault
          </button>
        )}
      </div>
    </footer>
  );
}