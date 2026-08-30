import { useState } from 'react';
import { api } from '../lib/api';
import { useVault } from '../state/VaultContext';
import {
  fmtINR,
  fmtDate,
  fmtDateLong,
  todayISO,
  addDaysISO,
  rupeesInputToPaise,
  paiseToRupeesInput,
  daysUntil,
} from '../lib/util';
import { FREQUENCIES, FREQUENCY_LABELS } from '../types';
import type { Commitment, Frequency, Kind } from '../types';

export default function CommitmentsPage() {
  const { state, refresh, setError } = useVault();
  const [open, setOpen] = useState(false);
  const [label, setLabel] = useState('');
  const [amount, setAmount] = useState('');
  const [kind, setKind] = useState<Kind>('expense');
  const [freq, setFreq] = useState<Frequency>('monthly');
  const [date, setDate] = useState(addDaysISO(todayISO(), 1));
  const [busy, setBusy] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [eLabel, setELabel] = useState('');
  const [eAmount, setEAmount] = useState('');
  const [eKind, setEKind] = useState<Kind>('expense');
  const [eFreq, setEFreq] = useState<Frequency>('monthly');
  const [eDate, setEDate] = useState('');

  if (!state) return null;
  const list = state.commitments;

  function reset() {
    setLabel('');
    setAmount('');
    setKind('expense');
    setFreq('monthly');
    setDate(addDaysISO(todayISO(), 1));
    setOpen(false);
  }

  async function add(e: React.FormEvent) {
    e.preventDefault();
    const paise = rupeesInputToPaise(amount);
    if (!label.trim() || paise === null || paise <= 0) {
      setError('Enter a label and a valid positive amount');
      return;
    }
    setBusy(true);
    try {
      await api.addCommitment({
        label: label.trim(),
        amount_paise: paise,
        kind,
        start_date: date,
        frequency: freq,
        source: 'manual',
      });
      await refresh();
      reset();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not add commitment');
    } finally {
      setBusy(false);
    }
  }

  async function toggle(c: Commitment) {
    try {
      await api.updateCommitment(c.id, { confirmed: !c.confirmed });
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not update commitment');
    }
  }

  async function remove(id: string) {
    try {
      await api.deleteCommitment(id);
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not delete commitment');
    }
  }

  function startEdit(c: Commitment) {
    setEditingId(c.id);
    setELabel(c.label);
    setEAmount(paiseToRupeesInput(c.amount_paise));
    setEKind(c.kind);
    setEFreq(c.frequency);
    setEDate(c.start_date);
  }

  function cancelEdit() {
    setEditingId(null);
  }

  async function saveEdit(e: React.FormEvent) {
    e.preventDefault();
    if (editingId === null) return;
    const paise = rupeesInputToPaise(eAmount);
    if (!eLabel.trim() || paise === null || paise <= 0) {
      setError('Enter a label and a valid positive amount');
      return;
    }
    setBusy(true);
    try {
      await api.updateCommitment(editingId, {
        label: eLabel.trim(),
        amount_paise: paise,
        kind: eKind,
        start_date: eDate,
        frequency: eFreq,
      });
      setEditingId(null);
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not update commitment');
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      <div className="section-line">
        <h2 className="section-title">commitments</h2>
        <span className="section-note">
          money promised out or coming in. add, edit, pause, or delete — nothing hides.
        </span>
      </div>

      <div className="mt-4">
        <button type="button" className="btn-ghost" onClick={() => setOpen((v) => !v)}>
          {open ? 'close' : '+ add income or commitment'}
        </button>
      </div>

      {open && (
        <form onSubmit={add} className="mt-3 grid grid-cols-2 gap-x-4 gap-y-3">
          <div className="col-span-2">
            <label className="label" htmlFor="c-label">what is it?</label>
            <input
              id="c-label"
              className="field"
              placeholder="e.g. hostel fee"
              value={label}
              onChange={(e) => setLabel(e.target.value)}
            />
          </div>
          <div>
            <label className="label" htmlFor="c-amount">amount (INR)</label>
            <input
              id="c-amount"
              className="field"
              inputMode="decimal"
              placeholder="1200"
              value={amount}
              onChange={(e) => setAmount(e.target.value)}
            />
          </div>
          <div>
            <label className="label" htmlFor="c-kind">type</label>
            <select
              id="c-kind"
              className="field"
              value={kind}
              onChange={(e) => setKind(e.target.value as Kind)}
            >
              <option value="expense">expense</option>
              <option value="income">income</option>
            </select>
          </div>
          <div>
            <label className="label" htmlFor="c-freq">frequency</label>
            <select
              id="c-freq"
              className="field"
              value={freq}
              onChange={(e) => setFreq(e.target.value as Frequency)}
            >
              {FREQUENCIES.map((f) => (
                <option key={f} value={f}>{FREQUENCY_LABELS[f]}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="label" htmlFor="c-date">starts</label>
            <input
              id="c-date"
              className="field"
              type="date"
              value={date}
              onChange={(e) => setDate(e.target.value)}
            />
          </div>
          <div className="col-span-2 mt-1">
            <button type="submit" className="btn-primary" disabled={busy}>
              {busy ? 'adding . . .' : 'add commitment'}
            </button>
          </div>
        </form>
      )}

      {list.length === 0 ? (
        <p className="mt-6 text-[13px] text-slate-400">
          nothing committed yet. say it out loud on the reality page, or import a statement.
        </p>
      ) : (
        <ul className="mt-5">
          {list.map((c) =>
            editingId === c.id ? (
              <li
                key={c.id}
                className="border-0 border-b border-slate-100 py-2.5"
              >
                <form onSubmit={saveEdit} className="grid grid-cols-2 gap-x-4 gap-y-3">
                  <div className="col-span-2">
                    <label className="label" htmlFor={`e-label-${c.id}`}>what is it?</label>
                    <input
                      id={`e-label-${c.id}`}
                      className="field"
                      placeholder="e.g. hostel fee"
                      value={eLabel}
                      onChange={(e) => setELabel(e.target.value)}
                    />
                  </div>
                  <div>
                    <label className="label" htmlFor={`e-amount-${c.id}`}>amount (INR)</label>
                    <input
                      id={`e-amount-${c.id}`}
                      className="field"
                      inputMode="decimal"
                      placeholder="1200"
                      value={eAmount}
                      onChange={(e) => setEAmount(e.target.value)}
                    />
                  </div>
                  <div>
                    <label className="label" htmlFor={`e-kind-${c.id}`}>type</label>
                    <select
                      id={`e-kind-${c.id}`}
                      className="field"
                      value={eKind}
                      onChange={(e) => setEKind(e.target.value as Kind)}
                    >
                      <option value="expense">expense</option>
                      <option value="income">income</option>
                    </select>
                  </div>
                  <div>
                    <label className="label" htmlFor={`e-freq-${c.id}`}>frequency</label>
                    <select
                      id={`e-freq-${c.id}`}
                      className="field"
                      value={eFreq}
                      onChange={(e) => setEFreq(e.target.value as Frequency)}
                    >
                      {FREQUENCIES.map((f) => (
                        <option key={f} value={f}>{FREQUENCY_LABELS[f]}</option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="label" htmlFor={`e-date-${c.id}`}>starts</label>
                    <input
                      id={`e-date-${c.id}`}
                      className="field"
                      type="date"
                      value={eDate}
                      onChange={(e) => setEDate(e.target.value)}
                    />
                  </div>
                  <div className="col-span-2 mt-1 flex items-center gap-4">
                    <button type="submit" className="btn-primary" disabled={busy}>
                      {busy ? 'saving . . .' : 'save changes'}
                    </button>
                    <button type="button" className="btn-ghost" onClick={cancelEdit}>
                      cancel
                    </button>
                  </div>
                </form>
              </li>
            ) : (
              <li
                key={c.id}
                className="flex items-center justify-between gap-3 border-0 border-b border-slate-100 py-2.5"
              >
              <div className="min-w-0">
                <div className="flex items-center gap-2">
                  <span
                    className={`truncate text-[13px] ${c.confirmed ? 'text-slate-900' : 'text-slate-400 line-through'}`}
                  >
                    {c.label}
                  </span>
                  {c.kind === 'income' && (
                    <span className="text-[11px] text-emerald-700">in</span>
                  )}
                  {c.source === 'statement' && (
                    <span className="text-[11px] text-slate-400">import</span>
                  )}
                  {c.source === 'voice' && (
                    <span className="text-[11px] text-slate-400">voice</span>
                  )}
                </div>
                <p className="text-[12px] text-slate-500">
                  {FREQUENCY_LABELS[c.frequency]} &middot; from {fmtDate(c.start_date)}
                  {c.end_date ? ` until ${fmtDate(c.end_date)}` : ''}
                  {c.occurrences_left !== null ? ` // ${c.occurrences_left} left` : ''}
                  {` // ${c.category}`}
                </p>
              </div>
              <div className="flex shrink-0 items-center gap-3">
                <span
                  className={`amount text-[13px] ${c.kind === 'income' ? 'text-emerald-700' : 'text-slate-900'}`}
                >
                  {c.kind === 'income' ? '+' : ''}
                  {fmtINR(c.amount_paise)}
                </span>
                <button
                  type="button"
                  className="btn-ghost"
                  onClick={() => startEdit(c)}
                  aria-label={`edit ${c.label}`}
                >
                  edit
                </button>
                {c.frequency !== 'once' && (
                  <button type="button" className="btn-ghost" onClick={() => toggle(c)}>
                    {c.confirmed ? 'pause' : 'resume'}
                  </button>
                )}
                <button
                  type="button"
                  className="btn-danger"
                  onClick={() => remove(c.id)}
                  aria-label={`delete ${c.label}`}
                >
                  &#10005;
                </button>
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
