// Thin fetch layer over the FastAPI backend. All money is integer paise.
// Payloads are posted directly (no envelope). 409/423 surface as ApiError.

export class ApiError extends Error {
  status: number
  detail: string

  constructor(status: number, detail: string) {
    super(detail)
    this.name = 'ApiError'
    this.status = status
    this.detail = detail
  }
}

async function req<T>(path: string, opts: RequestInit = {}): Promise<T> {
  let res: Response
  try {
    res = await fetch(path, {
      ...opts,
      headers: { 'Content-Type': 'application/json', ...(opts.headers ?? {}) },
    })
  } catch {
    throw new ApiError(0, 'Server unreachable. Is the Lifeline engine running?')
  }
  if (!res.ok) {
    let detail = `Request failed (${res.status})`
    try {
      const body = await res.json()
      if (body && typeof body.detail === 'string') detail = body.detail
    } catch {
      /* non-JSON error body */
    }
    throw new ApiError(res.status, detail)
  }
  return (await res.json()) as T
}

const json = (payload: unknown, method = 'POST'): RequestInit => ({
  method,
  body: JSON.stringify(payload),
})

export const api = {
  // -- system ---------------------------------------------------------------
  health: () =>
    req<{ ok: boolean; service: string; version: number; vault_exists: boolean; vault_unlocked: boolean; currency: string }>(
      '/api/health',
    ),

  // -- vault lifecycle ------------------------------------------------------
  createVault: (passphrase: string, anchor_balance_paise: number) =>
    req<{ ok: boolean }>('/api/vault/create', json({ passphrase, anchor_balance_paise })),
  unlock: (passphrase: string) => req<{ ok: boolean }>('/api/vault/unlock', json({ passphrase })),
  lock: () => req<{ ok: boolean }>('/api/vault/lock', json({}, 'POST')),

  // -- state ---------------------------------------------------------------
  state: () => req<import('../types').State>('/api/state'),
  timeline: () => req<import('../types').SimResult>('/api/timeline'),
  runway: () =>
    req<{ runway_days: number | null; min_balance_paise: number; next_event?: unknown }>(
      '/api/runway',
    ),

  // -- parameters -----------------------------------------------------------
  setAnchor: (anchor_balance_paise: number, anchor_date?: string) =>
    req<unknown>('/api/anchor', json({ anchor_balance_paise, ...(anchor_date ? { anchor_date } : {}) }, 'PUT')),
  setSettings: (patch: { daily_buffer_paise?: number; horizon_days?: number }) =>
    req<import('../types').State>('/api/settings', json(patch, 'PUT')),

  // -- commitments -----------------------------------------------------------
  addCommitment: (c: {
    label: string
    amount_paise: number
    kind: import('../types').Kind
    category?: string
    start_date: string
    frequency: import('../types').Frequency
    frequency_days?: number | null
    end_date?: string | null
    occurrences_left?: number | null
    source?: import('../types').Source
  }) => req<import('../types').State>('/api/commitments', json(c)),

  updateCommitment: (id: string, patch: Record<string, unknown>) =>
    req<import('../types').State>(`/api/commitments/${id}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(patch),
    }),

  deleteCommitment: (id: string) =>
    req<{ ok: boolean }>(`/api/commitments/${id}`, { method: 'DELETE' }),

  // -- voice -----------------------------------------------------------------
  speak: (text: string) => req<import('../types').SpeakResult>('/api/speak', json({ text })),
  confirmProposal: (id: string) => req<{ ok: boolean }>(`/api/proposals/${id}/confirm`, json({})),
  ignoreProposal: (id: string) => req<{ ok: boolean }>(`/api/proposals/${id}/ignore`, json({})),
  deleteProposal: (id: string) => req<{ ok: boolean }>(`/api/proposals/${id}`, { method: 'DELETE' }),

  // -- preview -----------------------------------------------------------------
  previewCommitment: (c: {
    label: string
    amount_paise: number
    kind: import('../types').Kind
    start_date: string
    frequency: import('../types').Frequency
  }) =>
    req<{ before: import('../types').EngineSummary; after: import('../types').EngineSummary; delta: { safe_to_spend_paise: number } }>(
      '/api/preview/commitment',
      json(c),
    ),

  // -- autopay mandates ---------------------------------------------------------
  addMandate: (m: {
    label: string
    amount_paise: number
    frequency_days: number
    start_date: string
    end_date?: string | null
    occurrences_left?: number | null
    category?: string
  }) => req<import('../types').Mandate>('/api/autopay/mandates', json(m)),
  mandates: () => req<import('../types').Mandate[]>('/api/autopay/mandates'),
  deleteMandate: (id: string) => req<{ ok: boolean }>(`/api/autopay/mandates/${id}`, { method: 'DELETE' }),

  // -- goals -----------------------------------------------------------------
  addGoal: (g: { label: string; target_amount_paise: number; due_date: string }) =>
    req<unknown>('/api/goals', json(g)),
  goals: () => req<import('../types').Goal[]>('/api/goals'),
  deleteGoal: (id: string) => req<{ ok: boolean }>(`/api/goals/${id}`, { method: 'DELETE' }),
  planGoal: (id: string) =>
    req<import('../types').PlanResult>(`/api/goals/${id}/plan`, json({})),

  // -- statements -----------------------------------------------------------------
  importStatement: (csv_text: string, mode: 'preview' | 'confirm' = 'preview') =>
    req<unknown>('/api/statements/import', json({ csv_text, mode })),

  // -- scenarios -----------------------------------------------------------------
  shock: (delay_days: number) =>
    req<import('../types').ShockResult>(
      `/api/scenarios/shock?delay_days=${encodeURIComponent(String(delay_days))}`,
    ),
}
