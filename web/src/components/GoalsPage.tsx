import { useState } from 'react';
import { api } from '../lib/api';
import { useVault } from '../state/VaultContext';
import {
  fmtINR,
  fmtDateLong,
  todayISO,
  addDaysISO,
  rupeesInputToPaise,
  daysUntil,
} from '../lib/util';
import type { PlanResult, Proposal } from '../types';

interface GoalsPageProps {
  route?: string;
}

export default function GoalsPage({ route = '' }: GoalsPageProps) {
  const { state, refresh, setError } = useVault();
  const [label, setLabel] = useState('');
  const [target, setTarget] = useState('');
  const [deadline, setDeadline] = useState(addDaysISO(todayISO(), 90));
  const [busy, setBusy] = useState(false);
  const [plans, setPlans] = useState<Record<string, PlanResult>>({});
  const [openId, setOpenId] = useState<string | null>(null);
  const [openForm, setOpenForm] = useState(false);

  if (!state) return null;
  const goals = state.goals;
  const pending = state.proposals.filter((p) => p.status === 'pending');

  async function add(e: React.FormEvent) {
    e.preventDefault();
    const paise = rupeesInputToPaise(target);
    if (!label.trim() || paise === null || paise <= 0) {
      setError('Enter a goal name and target amount');
      return;
    }
    setBusy(true);
    try {
      await api.addGoal({ label: label.trim(), target_amount_paise: paise, due_date: deadline });
      await refresh();
      setLabel('');
      setTarget('');
      setDeadline(addDaysISO(todayISO(), 90));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not add goal');
    } finally {
      setBusy(false);
    }
  }

  async function showPlan(id: string) {
    if (openId === id) {
      setOpenId(null);
      return;
    }
    try {
      const res = await api.planGoal(id);
      setPlans((m) => ({ ...m, [id]: res }));
      setOpenId(id);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not compute plan');
    }
  }

  async function remove(id: string) {
    try {
      await api.deleteGoal(id);
      setPlans((m) => {
        const next = { ...m };
        delete next[id];
        return next;
      });
      setOpenId(null);
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not delete goal');
    }
  }

  return (
    <div>
      <div className="section-line">
        <h2 className="section-title">goals</h2>
        <span className="section-note">
          lifeline runs the numbers. it never moves money and never decides for u.
        </span>
      </div>

      <div className="mt-4">
        <button type="button" className="btn-ghost" onClick={() => setOpenForm((v) => !v)}>
          {openForm ? 'close' : '+ add goal'}
        </button>
      </div>

      {openForm && (
        <form onSubmit={add} className="mt-3 grid grid-cols-3 items-end gap-x-4 gap-y-3">
          <div className="col-span-2">
            <label className="label" htmlFor="g-label">what are u building toward?</label>
            <input
              id="g-label"
              className="field"
              placeholder="e.g. laptop / marriage without debt"
              value={label}
              onChange={(e) => setLabel(e.target.value)}
            />
          </div>
          <div>
            <label className="label" htmlFor="g-target">target (INR)</label>
            <input
              id="g-target"
              className="field"
              inputMode="decimal"
              placeholder="55000"
              value={target}
              onChange={(e) => setTarget(e.target.value)}
            />
          </div>
          <div>
            <label className="label" htmlFor="g-date">need it by</label>
            <input
              id="g-date"
              className="field"
              type="date"
              value={deadline}
              onChange={(e) => setDeadline(e.target.value)}
            />
          </div>
          <div className="col-span-3 mt-1">
            <button type="submit" className="btn-primary" disabled={busy}>
              {busy ? 'adding . . .' : 'add goal'}
            </button>
          </div>
        </form>
      )}

      {goals.length === 0 && (
        <p className="mt-6 text-[13px] text-slate-400">
          no goals yet. a laptop. a move to another city. enough runway to quit a bad job.
        </p>
      )}

      <ul className="mt-5">
        {goals.map((goal) => {
          const plan = plans[goal.id];
          const open = openId === goal.id;
          return (
            <li key={goal.id} className="border-0 border-b border-slate-100 py-3">
              <div className="flex items-center justify-between">
                <div className="min-w-0">
                  <p className="text-[14px] font-medium text-slate-900">{goal.label}</p>
                  <p className="text-[12px] text-slate-500">
                    {fmtINR(goal.target_amount_paise)} by {fmtDateLong(goal.due_date)} //
                    {daysUntil(goal.due_date) >= 0
                      ? ` ${daysUntil(goal.due_date)}d left`
                      : ` overdue ${-daysUntil(goal.due_date)}d`}
                  </p>
                </div>
                <div className="flex shrink-0 items-center gap-3">
                  <button type="button" className="btn-ghost" onClick={() => showPlan(goal.id)}>
                    {open ? 'hide plan' : 'show plan'}
                  </button>
                  <button
                    type="button"
                    className="btn-danger"
                    onClick={() => remove(goal.id)}
                    aria-label={`delete ${goal.label}`}
                  >
                    &#10005;
                  </button>
                </div>
              </div>

              {open && plan && (
                <div className="mt-3 border-0 border-l-2 border-slate-900 pl-4">
                  <div className="flex items-baseline justify-between">
                    <p className="text-[11px] font-medium text-slate-500">goal-first trajectory</p>
                    {plan.path.already_reachable ? (
                      <span className="text-[11px] font-medium text-emerald-700">
                        already covered
                      </span>
                    ) : plan.path.feasible ? (
                      <span className="text-[11px] font-medium text-emerald-700">
                        reachable
                      </span>
                    ) : (
                      <span className="text-[11px] font-medium text-red-600">collides</span>
                    )}
                  </div>

                  {plan.path.already_reachable ? (
                    <p className="amount mt-1 text-[15px] font-medium text-emerald-700">
                      ur trajectory crosses {fmtINR(plan.path.goal.target_amount_paise)} on{' '}
                      {(plan.path.reach_date || plan.path.trajectory_cross_date)
                        ? fmtDateLong((plan.path.reach_date || plan.path.trajectory_cross_date)!)
                        : 'its own'}.
                    </p>
                  ) : (
                    <>
                      <p className="amount mt-1 text-[15px] font-medium text-slate-900">
                        u land at {fmtINR(plan.path.balance_at_due_paise ?? 0)} on{' '}
                        {fmtDateLong(plan.path.goal.due_date)} &mdash;{' '}
                        {fmtINR(plan.path.gap_paise ?? 0)} short of the goal.
                      </p>
                      <p className="amount mt-1 text-[15px] font-medium text-slate-900">
                        the fix: hold {fmtINR(plan.path.required_per_day_paise)} per day for{' '}
                        {plan.path.goal.days_left} days &middot; ~
                        {fmtINR(plan.path.required_per_month_approx_paise)} per month
                      </p>
                    </>
                  )}
                  <p className="mt-0.5 text-[12px] text-slate-500">
                    {plan.path.already_reachable
                      ? `ur income (${fmtINR(plan.path.income_committed_paise ?? 0)} coming in) does the carrying. keep every commitment exactly as promised.`
                      : plan.path.message}
                  </p>
                  {plan.path.first_break_date && (
                    <p className="mt-1 text-[12px] text-red-600">
                      breaks {fmtDateLong(plan.path.first_break_date)} // safe-to-spend drops to{' '}
                      {fmtINR(plan.path.goal_first_safe_to_spend_paise)}
                    </p>
                  )}

                  <div className="mt-3">
                    <p className="text-[11px] font-medium text-slate-500">
                      {plan.path.already_reachable
                        ? `behind this // income ${fmtINR(plan.path.income_committed_paise ?? 0)} · committed out ${fmtINR(plan.path.expense_committed_paise ?? 0)}`
                        : `if u cannot set that aside // ${fmtINR(plan.trade_offs.requirement_paise)} short`}
                    </p>
                    <ul className="mt-1.5 space-y-1.5">
                      {plan.trade_offs.options.map((opt) => (
                        <li key={opt.id} className="text-[12px]">
                          <span className="font-medium text-slate-900">{opt.title}</span>
                          <span className="text-slate-500"> &mdash; {opt.detail}</span>
                        </li>
                      ))}
                    </ul>
                    <p className="mt-2 text-[12px] text-slate-400">
                      3 transparent trade-offs. u choose. not the app.
                    </p>
                  </div>
                </div>
              )}
            </li>
          );
        })}
      </ul>

      {pending.length > 0 && (
        <div className="mt-8">
          <div className="section-line">
            <h2 className="section-title">pending proposals</h2>
            <span className="section-note">heard, but not yet remembered. u decide.</span>
          </div>
          <ul className="mt-3">
            {pending.map((pr) => (
              <GoalProposal key={pr.id} p={pr} />
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

function GoalProposal({ p }: { p: Proposal }) {
  const { refresh, setError } = useVault();
  const [busy, setBusy] = useState(false);

  async function confirm() {
    setBusy(true);
    try {
      await api.confirmProposal(p.id);
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not confirm');
    } finally {
      setBusy(false);
    }
  }

  async function ignore() {
    setBusy(true);
    try {
      await api.ignoreProposal(p.id);
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not ignore');
    } finally {
      setBusy(false);
    }
  }

  return (
    <li className="border-0 border-b border-slate-100 py-3">
      <div className="flex items-center justify-between gap-3">
        <div>
          <p className="text-[13px] text-slate-900">
            add &ldquo;{p.label}&rdquo; as a goal &mdash; {fmtINR(p.amount_paise)} by{' '}
            {fmtDateLong(p.start_date)}?
          </p>
          <p className="text-[12px] text-slate-500">
            u said: &ldquo;{p.raw_text}&rdquo;
          </p>
        </div>
        <div className="flex shrink-0 items-center gap-3">
          <button type="button" className="btn-primary" disabled={busy} onClick={confirm}>
            add as goal
          </button>
          <button
            type="button"
            className="text-[13px] text-slate-500 hover:text-slate-900"
            disabled={busy}
            onClick={ignore}
          >
            ignore
          </button>
        </div>
      </div>
    </li>
  );
}
