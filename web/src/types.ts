// Types mirror the FastAPI responses exactly. All money is integer paise.

export const FREQUENCIES = [
  'once',
  'daily',
  'weekly',
  'fortnightly',
  'monthly',
  'quarterly',
  'autopay',
] as const
export type Frequency = (typeof FREQUENCIES)[number]

export const FREQUENCY_LABELS: Record<Frequency, string> = {
  once: 'Once',
  daily: 'Daily',
  weekly: 'Weekly',
  fortnightly: 'Fortnightly',
  monthly: 'Monthly',
  quarterly: 'Quarterly',
  autopay: 'AutoPay',
}

export type Kind = 'expense' | 'income'
export type Source = 'manual' | 'statement' | 'voice' | 'autopay'

export interface Commitment {
  id: string
  label: string
  amount_paise: number
  kind: Kind
  category: string
  start_date: string
  frequency: Frequency
  frequency_days: number | null
  end_date: string | null
  occurrences_left: number | null
  source: Source
  confirmed: boolean
  created_at: string
}

export interface Proposal {
  id: string
  label: string
  amount_paise: number
  kind: Kind
  category: string
  start_date: string
  frequency: Frequency
  end_date: string | null
  confidence: number
  notes: string
  raw_text: string
  status: string
  created_at: string
}

export interface Goal {
  id: string
  label: string
  target_amount_paise: number
  due_date: string
  created_at: string
}

export interface TimelinePoint {
  date: string
  delta_paise: number
  balance_paise: number
  breakpoint: boolean
}

export interface EngineEvent {
  date: string
  delta_paise: number
}

export interface EngineSummary {
  safe_to_spend_paise: number
  min_balance_paise: number
  min_balance_date: string | null
  first_break_date: string | null
}

export interface SimResult extends EngineSummary {
  anchor_date: string
  anchor_balance_paise: number
  horizon_days: number
  floor_paise: number
  timeline: TimelinePoint[]
  committed_next_7d_paise: number
  income_next_30d_paise: number
  events: EngineEvent[]
}

export interface State {
  anchor_balance_paise: number
  anchor_date: string
  daily_buffer_paise: number
  horizon_days: number
  commitments: Commitment[]
  goals: Goal[]
  proposals: Proposal[]
  metrics: Record<string, unknown>
  version: number
}

export interface SpeakResult {
  ok: boolean
  proposal_id: string
  proposal: Omit<Proposal, 'id' | 'status' | 'created_at'>
  recalc_delta: {
    safe_to_spend_before_paise: number
    safe_to_spend_after_paise: number
    first_break_before: string | null
    first_break_after: string | null
  }
}

export interface PlanResult {
  ok: boolean
  path: {
    scenario: 'goal_first'
    goal: { label: string; target_amount_paise: number; due_date: string; days_left: number }
    required_per_day_paise: number
    required_per_month_approx_paise: number
    feasible: boolean
    already_reachable?: boolean
    reach_date?: string | null
    trajectory_cross_date?: string | null
    balance_at_due_paise?: number
    gap_paise?: number
    income_committed_paise?: number
    expense_committed_paise?: number
    baseline_safe_to_spend_paise: number
    goal_first_safe_to_spend_paise: number
    first_break_date: string | null
    message: string
  }
  trade_offs: {
    scenario: 'trade_offs'
    goal: { label: string; target_amount_paise: number; due_date: string }
    options: { id: string; title: string; detail: string }[]
    requirement_paise: number
  }
}

export interface ShockResult {
  scenario: 'income_delay'
  delay_days: number
  baseline: { safe_to_spend_paise: number; first_break_date: string | null; runway_days: number | null }
  stressed: { safe_to_spend_paise: number; first_break_date: string | null; runway_days: number | null }
  verdict: 'resilient' | 'at_risk' | 'already_broken'
}

export interface StatementRow {
  date: string
  description: string
  amount_paise: number
  kind: Kind
  in_past: boolean
  suggest_as_commitment: boolean
  category: string
}

export interface StatementParse {
  rows: StatementRow[]
  errors: { line: number; error: string }[]
  meta: {
    headers: string[]
    detected: {
      date: string | null
      description: string | null
      amount: string | null
      type: string | null
    }
  }
}

export interface ImportConfirm {
  ok: boolean
  added: number
  ids?: string[]
  errors?: { line: number; error: string }[]
}

export interface Mandate {
  id: string
  label: string
  amount_paise: number
  frequency_days: number
  start_date: string
  end_date: string | null
  occurrences_left: number | null
  category: string
}
