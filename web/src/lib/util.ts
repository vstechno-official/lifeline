// All money in Lifeline is integer paise. Formatting helpers are the only place
// that converts to display currency.

export function fmtINR(paise: number, opts: { compact?: boolean; sign?: boolean } = {}): string {
  const sign = paise < 0 ? '-' : opts.sign ? '+' : ''
  const abs = Math.abs(paise)
  const rupees = Math.round(abs / 100)
  if (opts.compact && rupees >= 10000000) return `${sign}₹${trim((rupees / 10000000).toFixed(2))}Cr`
  if (opts.compact && rupees >= 100000) return `${sign}₹${trim((rupees / 100000).toFixed(2))}L`
  if (opts.compact && rupees >= 1000) return `${sign}₹${trim((rupees / 1000).toFixed(1))}k`
  const s = rupees.toLocaleString('en-IN')
  const p = abs % 100
  return `${sign}₹${s}${p ? `.${String(p).padStart(2, '0')}` : ''}`
}

function trim(s: string): string {
  return s.replace(/\.0+$/, '').replace(/(\.\d[1-9])0$/, '$1')
}

export function rupeesInputToPaise(input: string): number | null {
  const cleaned = input.replace(/[₹,\s]/g, '')
  if (!cleaned || !/^\d+(\.\d{0,2})?$/.test(cleaned)) return null
  const [r, p = ''] = cleaned.split('.')
  return Number(r) * 100 + Number((p + '00').slice(0, 2))
}

export function paiseToRupeesInput(paise: number): string {
  return (paise / 100).toFixed(2)
}

export function fmtDate(iso: string): string {
  return new Date(iso + 'T00:00:00').toLocaleDateString('en-IN', { day: 'numeric', month: 'short' })
}

export function fmtDateLong(iso: string): string {
  return new Date(iso + 'T00:00:00').toLocaleDateString('en-IN', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  })
}

export function todayISO(): string {
  return new Date().toLocaleDateString('en-CA') // YYYY-MM-DD in local time
}

export function addDaysISO(iso: string, days: number): string {
  const d = new Date(iso + 'T00:00:00')
  d.setDate(d.getDate() + days)
  return d.toLocaleDateString('en-CA')
}

export function daysUntil(iso: string): number {
  const now = new Date(todayISO() + 'T00:00:00').getTime()
  return Math.round((new Date(iso + 'T00:00:00').getTime() - now) / 86400000)
}