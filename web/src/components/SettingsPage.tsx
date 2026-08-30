import { useState } from 'react';
import { api } from '../lib/api';
import { useVault } from '../state/VaultContext';
import { paiseToRupeesInput } from '../lib/util';

export default function SettingsPage() {
  const { state, refresh, setError } = useVault();
  const [buffer, setBuffer] = useState<string | null>(null);
  const [horizon, setHorizon] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState(false);

  if (!state) return null;

  const bufferValue = buffer ?? paiseToRupeesInput(state.daily_buffer_paise);
  const horizonValue = horizon ?? String(state.horizon_days);

  async function save(e: React.FormEvent) {
    e.preventDefault();
    setSaved(false);
    const b = Math.round(parseFloat(bufferValue.replace(/[^0-9.]/g, '') || '0') * 100);
    const h = Math.round(Number(horizonValue));
    if (!Number.isFinite(b) || b < 0) {
      setError('daily buffer must be a positive amount');
      return;
    }
    if (!Number.isFinite(h) || h < 7 || h > 365) {
      setError('projection horizon must be between 7 and 365 days');
      return;
    }
    setBusy(true);
    try {
      await api.setSettings({ daily_buffer_paise: b, horizon_days: h });
      setBuffer(null);
      setHorizon(null);
      setSaved(true);
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not save settings');
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      <div className="section-line">
        <h2 className="section-title">engine parameters</h2>
        <span className="section-note">
          every number the engine uses, visible and editable. no hidden weights.
        </span>
      </div>

      <form onSubmit={save} className="mt-5 grid max-w-sm grid-cols-2 items-end gap-4">
        <div className="col-span-2">
          <label className="label" htmlFor="buffer">
            daily buffer &mdash; held back from safe-to-spend
          </label>
          <input
            id="buffer"
            className="field"
            inputMode="decimal"
            value={bufferValue}
            onChange={(e) => setBuffer(e.target.value)}
            placeholder="0.00"
          />
        </div>
        <div>
          <label className="label" htmlFor="horizon">
            projection horizon (days, 7&ndash;365)
          </label>
          <input
            id="horizon"
            className="field"
            inputMode="numeric"
            value={horizonValue}
            onChange={(e) => setHorizon(e.target.value)}
          />
        </div>
        <div className="self-end">
          <button type="submit" className="btn-primary" disabled={busy}>
            {busy ? '. . .' : 'save parameters'}
          </button>
        </div>
      </form>

      {saved && (
        <p className="mt-3 text-[13px] text-emerald-700">
          saved. the simulation re-folded on ur machine.
        </p>
      )}
    </div>
  );
}
