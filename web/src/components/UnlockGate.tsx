import { useEffect, useRef, useState } from 'react';
import Logo from './Logo';
import { checkPassphrase } from '../lib/util-passphrase';
import { useVault } from '../state/VaultContext';
import type { VaultStatus } from '../state/VaultContext';

export default function UnlockGate({ mode, error }: { mode: VaultStatus; error: string | null }) {
  const { create, unlock } = useVault();
  const [pw, setPw] = useState('');
  const [pw2, setPw2] = useState('');
  const [anchor, setAnchor] = useState('');
  const [busy, setBusy] = useState(false);
  const [localErr, setLocalErr] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    inputRef.current?.focus();
  }, [mode]);

  const creating = mode === 'none';
  const check = creating && pw ? checkPassphrase(pw) : null;
  const canSubmit =
    creating
      ? pw.length > 0 && pw === pw2 && !!check?.ok && anchor.trim() !== '' && parseFloat(anchor) >= 0
      : pw.length > 0;

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!canSubmit || busy) return;
    setBusy(true);
    setLocalErr(null);
    try {
      if (creating) await create(pw, anchor);
      else await unlock(pw);
    } catch (err) {
      setLocalErr(err instanceof Error ? err.message : 'Something went wrong');
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mx-auto mt-12 max-w-md">
      <div className="mb-8">
        <div className="flex items-center gap-2">
          <Logo size={26} />
          <h1 className="text-[17px] font-medium text-slate-900">lifeline</h1>
        </div>
        <p className="mt-3 text-[15px] text-slate-700">your balance is not your future.</p>
        <p className="mt-0.5 text-[13px] text-slate-500">a private financial reality engine.</p>
      </div>

      <div className="border-0 border-t-2 border-slate-900 pt-5">
        <p className="text-[13px] font-medium text-slate-900">
          {creating ? 'create ur vault' : 'unlock'}
        </p>

        <form onSubmit={submit} className="mt-4 space-y-4">
          <div>
            <label className="label" htmlFor="pw">
              passphrase
            </label>
            <input
              id="pw"
              ref={inputRef}
              type="password"
              className="field"
              value={pw}
              onChange={(e) => setPw(e.target.value)}
              autoComplete={creating ? 'new-password' : 'current-password'}
              placeholder="u choose it. u remember it. there is no reset."
              disabled={busy}
            />
          </div>

          {creating && (
            <>
              <div>
                <label className="label" htmlFor="anchor">
                  visible balance (bank app, right now)
                </label>
                <input
                  id="anchor"
                  type="number"
                  min="0"
                  step="0.01"
                  className="field"
                  value={anchor}
                  onChange={(e) => setAnchor(e.target.value)}
                  placeholder="18100"
                  disabled={busy}
                />
                <p className="mt-1 text-[12px] text-slate-400">
                  yes, just this one number. its the only thing lifeline ever asks for.
                </p>
              </div>
              <div>
                <label className="label" htmlFor="pw2">
                  repeat passphrase
                </label>
                <input
                  id="pw2"
                  type="password"
                  className="field"
                  value={pw2}
                  onChange={(e) => setPw2(e.target.value)}
                  autoComplete="new-password"
                  disabled={busy}
                />
                {check && (
                  <p className={`mt-1 text-[12px] ${check.ok ? 'text-emerald-700' : 'text-amber-700'}`}>
                    {check.note}
                  </p>
                )}
              </div>
            </>
          )}

          {(localErr || error) && (
            <p className="border-0 border-l-2 border-red-600 pl-3 text-[13px] text-red-600">
              {localErr ?? error}
            </p>
          )}

          <button type="submit" className="btn-primary w-full" disabled={busy || !canSubmit}>
            {busy ? 'working . . .' : creating ? 'create vault' : 'unlock'}
          </button>
        </form>

        <p className="mt-5 text-[12px] leading-relaxed text-slate-500">
          {creating ? (
            <>
              lost passphrase = lost data. that is the price of local-only encryption. no reset
              link, no &ldquo;trust me bro&rdquo; recovery.
            </>
          ) : (
            <>
              no recovery. if the passphrase is lost, the data is gone &mdash; that is the price of
              local-only encryption.
            </>
          )}
        </p>
      </div>

      <p className="mt-8 text-[12px] text-slate-400">
        ur data lives on ur disk. lifeline never sees it.
      </p>
    </div>
  );
}