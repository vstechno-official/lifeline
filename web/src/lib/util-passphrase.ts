// Local passphrase policy screen per ASVS 4.0.3 V2: length floor, no composition
// rules, entropy hint from effective charset (not "5 words + symbol" hacks).

export interface PassCheck {
  ok: boolean
  entropyBits: number
  note: string
}

const COMMON: readonly string[] = [
  'password', '123456', 'qwerty', 'letmein', 'welcome', 'admin',
  'iloveyou', 'money', 'lifeline', 'bank', 'india2024',
]

export function checkPassphrase(pw: string): PassCheck {
  if (pw.length < 12) return { ok: false, entropyBits: 0, note: 'Use at least 12 characters' }
  if (COMMON.some((c) => pw.toLowerCase().includes(c))) {
    return { ok: false, entropyBits: 10, note: 'Contains a common word — pick something unpredictable' }
  }
  let pool = 0
  if (/[a-z]/.test(pw)) pool += 26
  if (/[A-Z]/.test(pw)) pool += 26
  if (/\d/.test(pw)) pool += 10
  if (/[^\w\s]/.test(pw)) pool += 32
  if (/\s/.test(pw)) pool += 1
  const bits = Math.round(pw.length * Math.log2(pool || 1))
  if (bits < 60) return { ok: false, entropyBits: bits, note: 'Add length or word variety (6 random words ≈ 77 bits)' }
  return { ok: true, entropyBits: bits, note: `≈ ${bits} bits of entropy — good` }
}