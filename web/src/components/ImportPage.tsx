import { useState } from 'react';
import { api } from '../lib/api';
import { useVault } from '../state/VaultContext';
import { fmtINR, fmtDate } from '../lib/util';
import type { ImportConfirm, StatementParse } from '../types';

export default function ImportPage() {
  const { refresh, setError } = useVault();
  const [text, setText] = useState('');
  const [parse, setParse] = useState<StatementParse | null>(null);
  const [busy, setBusy] = useState(false);
  const [importing, setImporting] = useState(false);
  const [done, setDone] = useState<ImportConfirm | null>(null);

  async function detect() {
    if (!text.trim()) return;
    setBusy(true);
    setDone(null);
    try {
      const r = await api.importStatement(text, 'preview');
      setParse(r as StatementParse);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not parse statement');
    } finally {
      setBusy(false);
    }
  }

  async function importRows() {
    if (!text.trim()) return;
    setImporting(true);
    try {
      const r = await api.importStatement(text, 'confirm');
      setDone(r as ImportConfirm);
      setText('');
      setParse(null);
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Import failed');
    } finally {
      setImporting(false);
    }
  }

  const rows = parse?.rows ?? [];
  const nErr = parse?.errors?.length ?? 0;

  return (
    <div>
      <div className="section-line">
        <h2 className="section-title">import a statement</h2>
        <span className="section-note">
          paste transaction lines. preview always comes first; nothing is remembered until u
          confirm.
        </span>
      </div>

      <textarea
        className="field mt-4 w-full"
        placeholder={'date, description, amount' + String.fromCharCode(10) + '05/08/2025, UPI/AMZ/rent, -6500.00'}
        value={text}
        onChange={(e) => setText(e.target.value)}
        rows={5}
      />

      <div className="mt-3 flex flex-wrap gap-4">
        <button type="button" className="btn-ghost" onClick={detect} disabled={busy || !text.trim()}>
          {busy ? 'scanning . . .' : 'preview'}
        </button>
        <button
          type="button"
          className="btn-primary"
          onClick={importRows}
          disabled={importing || !text.trim()}
        >
          {importing ? 'importing . . .' : 'confirm import'}
        </button>
      </div>

      {parse && (
        <div className="mt-5">
          <div className="section-line">
            <h2 className="section-title">preview // {rows.length} rows</h2>
            <span className="section-note">
              {nErr > 0 ? `${nErr} line errors` : 'no errors'}
            </span>
          </div>
          <ul className="mt-2">
            {rows.map((r, i) => (
              <li
                key={i}
                className="flex items-center justify-between gap-3 border-0 border-b border-slate-100 py-2"
              >
                <div className="min-w-0">
                  <p className="truncate text-[13px] text-slate-900">{r.description}</p>
                  <p className="text-[12px] text-slate-500">
                    {r.category} // {fmtDate(r.date)}
                    {r.suggest_as_commitment ? ' // looks recurring' : ''}
                    {r.in_past ? ' // past: context only' : ' // forward-looking'}
                  </p>
                </div>
                <span
                  className={`amount shrink-0 text-[13px] ${r.kind === 'income' ? 'text-emerald-700' : 'text-slate-900'}`}
                >
                  {r.kind === 'income' ? '+' : ''}
                  {fmtINR(r.amount_paise)}
                </span>
              </li>
            ))}
          </ul>
          {nErr > 0 && (
            <ul className="mt-2 space-y-0.5 text-[12px] text-slate-500">
              {parse.errors.map((e, i) => (
                <li key={i}>
                  line {e.line}: {e.error}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}

      {done && (
        <p className="mt-4 text-[13px] text-emerald-700">
          imported {done.added} rows. edit or delete any of them on the commitments page.
        </p>
      )}
    </div>
  );
}
