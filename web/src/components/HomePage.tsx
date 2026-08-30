import { useEffect, useMemo, useRef, useState } from 'react';
import { api } from '../lib/api';
import { useVault } from '../state/VaultContext';
import { fmtINR, fmtDate, fmtDateLong } from '../lib/util';
import { FREQUENCY_LABELS } from '../types';
import type { ShockResult, SpeakResult, TimelinePoint } from '../types';

interface HomePageProps {
  onNavigate: (id: 'commitments' | 'import') => void;
}

export default function HomePage({ onNavigate }: HomePageProps) {
  const { error, setError } = useVault();

  return (
    <div>
      {error && (
        <div className="mb-6 flex items-center justify-between border-0 border-b border-red-200 pb-2">
          <p className="text-xs text-red-600">{error}</p>
          <button
            type="button"
            className="text-xs text-slate-400 hover:text-slate-900"
            onClick={() => setError(null)}
            aria-label="dismiss error"
          >
            &#10005;
          </button>
        </div>
      )}
      <Balances />
      <div className="mt-6 border-0 border-t border-slate-100 pt-5">
        <IncomeLate />
      </div>
      <div className="mt-6 border-0 border-t border-slate-100 pt-5">
        <CashflowTimeline />
      </div>
      <div className="mt-6 border-0 border-t border-slate-100 pt-5">
        <VoiceToPlanInline />
      </div>
      <div className="mt-8 flex gap-5 text-[12px]">
        <button type="button" className="btn-ghost" onClick={() => onNavigate('commitments')}>
          manage commitments &rarr;
        </button>
        <button type="button" className="btn-ghost" onClick={() => onNavigate('import')}>
          import a statement &rarr;
        </button>
      </div>
    </div>
  );
}

function Balances() {
  const { state, sim, refresh, setError } = useVault();
  const [editing, setEditing] = useState(false);
  const [raw, setRaw] = useState('');
  const [busy, setBusy] = useState(false);

  if (!state || !sim) {
    return <p className="py-10 text-sm text-slate-400">decrypting ur financial memory . . .</p>;
  }

  async function saveAnchor() {
    const value = Number(raw.replace(/[^0-9.]/g, ''));
    if (!Number.isFinite(value) || value < 0) {
      setError('Enter a valid balance');
      return;
    }
    setBusy(true);
    try {
      await api.setAnchor(Math.round(value * 100));
      await refresh();
      setEditing(false);
      setRaw('');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not set balance');
    } finally {
      setBusy(false);
    }
  }

  return (
    <section aria-label="financial reality split">
      <div className="flex items-baseline justify-between">
        <p className="text-[11px] font-medium text-slate-500">visible balance (bank app)</p>
        <button
          type="button"
          className="text-[12px] text-slate-500 hover:text-emerald-700"
          onClick={() => {
            if (editing) {
              setEditing(false);
              setRaw('');
            } else {
              setRaw((state.anchor_balance_paise / 100).toFixed(2));
              setEditing(true);
            }
          }}
        >
          {editing ? 'cancel' : 'set balance'}
        </button>
      </div>
      {editing ? (
        <div className="mt-2 flex items-end gap-3">
          <input
            className="field max-w-44"
            inputMode="decimal"
            value={raw}
            autoFocus
            onChange={(e) => setRaw(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && saveAnchor()}
            placeholder="the snapshot ur bank app shows right now"
          />
          <button type="button" className="btn-primary" disabled={busy} onClick={saveAnchor}>
            {busy ? 'saving . . .' : 'save'}
          </button>
        </div>
      ) : (
        <p className="amount mt-1 text-2xl font-bold text-slate-900">
          {fmtINR(state.anchor_balance_paise)}
        </p>
      )}
      <p className="mt-0.5 text-[12px] text-slate-500">
        a deceptive snapshot // 0 future awareness &middot; as of {fmtDateLong(state.anchor_date)}
      </p>

      <div className="mt-5 border-0 border-t border-slate-100 pt-4">
        <div className="flex items-baseline justify-between">
          <p className="text-[11px] font-medium text-slate-500">committed obligations, next 7 days</p>
          <span className="text-[11px] text-slate-400">promised. not free.</span>
        </div>
        <p className="amount mt-1 text-xl font-medium text-slate-700">
          &minus;{fmtINR(sim.committed_next_7d_paise)}
        </p>
      </div>

      <div className="mt-5 border-0 border-t border-slate-100 pt-4">
        <p className="text-[11px] font-medium text-emerald-700">actually safe to spend</p>
        <p
          className={`amount mt-1 text-4xl font-bold tracking-tight ${
            sim.safe_to_spend_paise >= 0 ? 'text-emerald-700' : 'text-red-600'
          }`}
        >
          {fmtINR(sim.safe_to_spend_paise)}
        </p>
        <p className="mt-1 text-[12px] text-slate-500">
          spendable today without destroying tomorrow.
        </p>
        <p className="mt-1 text-[12px] text-slate-500">
          {sim.first_break_date
            ? `breaks on ${fmtDateLong(sim.first_break_date)} // lowest point ${fmtINR(sim.min_balance_paise, { compact: true })} on ${fmtDateLong(sim.min_balance_date ?? '')}`
            : `holds ${fmtINR(sim.min_balance_paise)} at the low point // no scheduled break`}
        </p>
      </div>
    </section>
  );
}

function IncomeLate() {
  const { sim, setError } = useVault();
  const [days, setDays] = useState(15);
  const [result, setResult] = useState<ShockResult | null>(null);
  const [pending, setPending] = useState(0);
  const [busy, setBusy] = useState(false);

  async function run(d: number) {
    setBusy(true);
    setPending(d);
    try {
      const r = await api.shock(d);
      setResult(r);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not simulate shock');
    } finally {
      setBusy(false);
    }
  }

  const base = sim?.safe_to_spend_paise ?? 0;
  const delta = result ? base - result.stressed.safe_to_spend_paise : 0;

  return (
    <section aria-label="shock test">
      <p className="text-[13px] font-medium text-slate-900">what if income is late?</p>
      <p className="mt-0.5 text-[12px] text-slate-500">
        stress test ur simulation. no judgment, no preaching &mdash; just the math.
      </p>

      <div className="mt-3 flex flex-wrap items-center gap-4">
        {[7, 15, 30].map((d) => (
          <button
            key={d}
            type="button"
            className={
              pending === d && result
                ? 'text-[13px] font-medium text-emerald-700 underline underline-offset-4'
                : 'text-[13px] text-slate-600 hover:text-emerald-700 hover:underline hover:underline-offset-4'
            }
            onClick={() => run(d)}
            disabled={busy}
          >
            income late by {d}d
          </button>
        ))}
        <select
          className="field w-auto"
          value={days}
          onChange={(e) => {
            const v = Number(e.target.value);
            setDays(v);
            run(v);
          }}
          aria-label="custom delay days"
        >
          {[3, 5, 10, 14, 21, 45].map((d) => (
            <option key={d} value={d}>
              custom &mdash; {d} days
            </option>
          ))}
        </select>
      </div>

      {busy && <p className="mt-3 text-xs text-slate-400">running deterministic fold . . .</p>}

      {result && !busy && (
        <div className="mt-4 border-0 border-l-2 border-slate-900 pl-4">
          <div className="flex items-baseline justify-between">
            <p className="text-[11px] font-medium text-slate-500">
              after // income late by {pending}d
            </p>
            <span
              className={`text-[11px] font-medium ${
                result.verdict === 'resilient'
                  ? 'text-emerald-700'
                  : result.verdict === 'at_risk'
                    ? 'text-amber-700'
                    : 'text-red-600'
              }`}
            >
              {result.verdict.replace('_', ' ')}
            </span>
          </div>
          <p className="amount mt-1 text-3xl font-bold text-slate-900">
            {fmtINR(result.stressed.safe_to_spend_paise)}
          </p>
          {delta !== 0 && (
            <p className="mt-0.5 text-[12px] text-slate-500">
              {delta > 0 ? '\u2212' : '+'}
              {fmtINR(Math.abs(delta), { compact: true })} vs baseline
            </p>
          )}
          {result.stressed.first_break_date ? (
            <p className="mt-1 text-[12px] text-red-600">
              u go negative from {fmtDateLong(result.stressed.first_break_date)}.
            </p>
          ) : (
            <p className="mt-1 text-[12px] text-emerald-700">
              u survive the shock. no surprise financial failures.
            </p>
          )}
        </div>
      )}
    </section>
  );
}

function CashflowTimeline() {
  const { sim } = useVault();
  const [hover, setHover] = useState<number | null>(null);
  const H = 130;
  const W = 680;
  const PAD = 10;
  const ACCENT = '#10b981';
  const RED = '#dc2626';

  const geom = useMemo(() => {
    if (!sim || sim.timeline.length === 0) return null;
    const pts: TimelinePoint[] = sim.timeline;
    const minVal = Math.min(...pts.map((p) => p.balance_paise), 0);
    const maxVal = Math.max(...pts.map((p) => p.balance_paise), 1);
    const span = maxVal - minVal;
    const n = pts.length;
    const barW = W / n;
    const y = (v: number) => PAD + ((maxVal - v) / span) * (H - PAD * 2);
    const zeroY = y(0);
    return { pts, minVal, barW, y, zeroY };
  }, [sim]);

  if (!sim || !geom) {
    return (
      <section aria-label="cashflow timeline">
        <p className="text-[13px] font-medium text-slate-900">cashflow timeline</p>
        <p className="mt-1 text-[12px] text-slate-400">no projection yet.</p>
      </section>
    );
  }

  const { pts, minVal, barW, y, zeroY } = geom;
  const hoverPoint = hover !== null ? pts[hover] : null;

  const bar = (p: TimelinePoint, i: number) => {
    const h = Math.abs(y(p.balance_paise) - zeroY);
    const top = p.balance_paise >= 0 ? y(p.balance_paise) : zeroY;
    return (
      <rect
        key={p.date}
        x={i * barW}
        y={top}
        width={Math.max(barW - 0.75, 0.75)}
        height={Math.max(h, 1.5)}
        fill={p.balance_paise < 0 ? RED : ACCENT}
        opacity={hover === i ? 1 : 0.85}
        onMouseEnter={() => setHover(i)}
        onMouseLeave={() => setHover(null)}
      >
        <title>{`${fmtDate(p.date)} // ${fmtINR(p.balance_paise)} (${p.delta_paise >= 0 ? '+' : ''}${fmtINR(p.delta_paise)})`}</title>
      </rect>
    );
  };

  return (
    <section aria-label="cashflow timeline">
      <div className="flex items-baseline justify-between">
        <p className="text-[13px] font-medium text-slate-900">
          cashflow timeline // {sim.horizon_days}d projection
        </p>
        {hoverPoint && (
          <p className="amount text-[12px] text-slate-500">
            {fmtDate(hoverPoint.date)} &middot; {fmtINR(hoverPoint.balance_paise)}
          </p>
        )}
      </div>

      <svg
        viewBox={`0 0 ${W} ${H}`}
        className="mt-3 w-full"
        role="img"
        aria-label="Projected daily balance"
      >
        <line x1={0} x2={W} y1={zeroY} y2={zeroY} stroke="#cbd5e1" strokeWidth={1} />
        {pts.map(bar)}
        {sim.first_break_date &&
          (() => {
            const idx = pts.findIndex((p) => p.date === sim.first_break_date);
            if (idx < 0) return null;
            return (
              <line
                x1={(idx + 0.5) * barW}
                x2={(idx + 0.5) * barW}
                y1={0}
                y2={H}
                stroke={RED}
                strokeWidth={1.5}
                strokeDasharray="4 3"
              />
            );
          })()}
      </svg>

      <div className="mt-1.5 flex items-center justify-between text-[11px] text-slate-500">
        <span>{fmtDate(pts[0].date)}</span>
        <span>low {fmtINR(minVal, { compact: true })}</span>
        <span>{fmtDate(pts[pts.length - 1].date)}</span>
      </div>

      {sim.first_break_date && (
        <p className="mt-2 text-[12px] text-red-600">
          u go negative on {fmtDate(sim.first_break_date)} // low {fmtINR(minVal, { compact: true })}
        </p>
      )}
    </section>
  );
}

function VoiceToPlanInline() {
  const { refresh, setError } = useVault();
  const [text, setText] = useState('');
  const [listening, setListening] = useState(false);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<SpeakResult | null>(null);
  const recRef = useRef<SpeechRecognitionLike | null>(null);
  const [supported] = useState(
    () => typeof window !== 'undefined' && 'webkitSpeechRecognition' in window,
  );

  useEffect(() => {
    return () => {
      recRef.current?.stop();
    };
  }, []);

  function toggleMic() {
    if (listening) {
      recRef.current?.stop();
      setListening(false);
      return;
    }
    const Ctor = (window as unknown as { webkitSpeechRecognition: new () => SpeechRecognitionLike })
      .webkitSpeechRecognition;
    const rec = new Ctor();
    rec.lang = 'en-IN';
    rec.interimResults = true;
    rec.continuous = false;
    rec.onresult = (e) => {
      let t = '';
      for (let i = 0; i < e.results.length; i++) t += e.results[i][0].transcript;
      setText(t);
    };
    rec.onerror = () => setListening(false);
    rec.onend = () => setListening(false);
    recRef.current = rec;
    rec.start();
    setListening(true);
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const t = text.trim();
    if (!t) return;
    setBusy(true);
    try {
      const r = await api.speak(t);
      setResult(r);
      setText('');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not parse that');
    } finally {
      setBusy(false);
    }
  }

  async function confirm(id: string) {
    try {
      await api.confirmProposal(id);
      setResult(null);
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not confirm');
    }
  }

  async function ignore(id: string) {
    try {
      await api.ignoreProposal(id);
      setResult(null);
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not ignore');
    }
  }

  const p = result?.proposal;
  const d = result?.recalc_delta;

  return (
    <section aria-label="voice to plan">
      <p className="text-[13px] font-medium text-slate-900">say it. lifeline plans it.</p>
      <p className="mt-0.5 text-[12px] text-slate-500">
        u speak or type a future expense, lifeline models the impact &mdash; and asks before
        remembering. try &ldquo;hostel fee 26000 on 5th&rdquo; or &ldquo;salary 45000 on 1st&rdquo;.
      </p>

      <form onSubmit={submit} className="mt-3 flex items-end gap-3">
        <div className="flex-1">
          <input
            className="field"
            value={text}
            placeholder="u say: i might need 2000 for practical files next friday"
            onChange={(e) => setText(e.target.value)}
            disabled={busy}
          />
        </div>
        {supported && (
          <button
            type="button"
            className={
              listening
                ? 'text-[13px] font-medium text-emerald-700 underline underline-offset-4'
                : 'text-[13px] text-slate-600 hover:text-emerald-700 hover:underline hover:underline-offset-4'
            }
            onClick={toggleMic}
            disabled={busy}
            aria-label={listening ? 'Stop listening' : 'Start listening'}
          >
            {listening ? '\u25cf stop' : 'mic'}
          </button>
        )}
        <button type="submit" className="btn-primary" disabled={busy || !text.trim()}>
          {busy ? '. . .' : 'plan it'}
        </button>
      </form>

      <p className="mt-2 text-[12px] text-slate-400">
        {supported
          ? 'using mic? audio goes to ur browser speech service. lifeline stores nothing.'
          : 'voice input needs chrome/edge. typed input produces identical results.'}
      </p>

      {p && (
        <div className="mt-4 border-0 border-l-2 border-emerald-600 pl-4">
          <div className="flex items-baseline justify-between">
            <p className="text-[11px] font-medium text-emerald-700">new future expense detected</p>
            <span className="text-[11px] text-slate-500">
              confidence {(p.confidence * 100).toFixed(0)}%
            </span>
          </div>
          <p className="amount mt-2 text-lg font-medium text-slate-900">
            {fmtINR(p.amount_paise)} &middot; {p.kind === 'income' ? 'income' : 'expense'} &middot;{' '}
            {FREQUENCY_LABELS[p.frequency]} &middot; {fmtDateLong(p.start_date)}
          </p>
          <p className="text-[12px] text-slate-500">
            &ldquo;{p.label}&rdquo;{p.category ? ` // ${p.category}` : ''}
          </p>

          {d && (
            <p className="mt-2 text-[12px] text-slate-500">
              safe-to-spend {fmtINR(d.safe_to_spend_before_paise)} &rarr;{' '}
              <span
                className={`font-medium ${d.safe_to_spend_after_paise >= 0 ? 'text-emerald-700' : 'text-red-600'}`}
              >
                {fmtINR(d.safe_to_spend_after_paise)}
              </span>
              {d.first_break_before !== d.first_break_after && (
                <span>
                  {' '}// break {d.first_break_before ?? 'none'} &rarr; {d.first_break_after ?? 'none'}
                </span>
              )}
            </p>
          )}

          <div className="mt-3 flex items-center gap-4">
            <button type="button" className="btn-primary" onClick={() => confirm(result!.proposal_id)}>
              confirm
            </button>
            <button
              type="button"
              className="text-[13px] text-slate-500 hover:text-slate-900"
              onClick={() => ignore(result!.proposal_id)}
            >
              ignore
            </button>
          </div>
          <p className="mt-2 text-[12px] text-slate-400">
            lifeline asks. nothing becomes financial memory without ur confirmation.
          </p>
        </div>
      )}
    </section>
  );
}
interface SpeechRecognitionLike {
  lang: string;
  interimResults: boolean;
  continuous: boolean;
  onresult: ((e: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null;
  onerror: (() => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
}

export {};
