import { formatINR, formatLakhCrore } from './format'

describe('formatINR', () => {
  it('groups digits the Indian way', () => {
    expect(formatINR('150000')).toBe('₹1,50,000')
    expect(formatINR(12345678)).toBe('₹1,23,45,678')
  })

  it('shows paise only when asked', () => {
    expect(formatINR('150000.5', { paise: true })).toBe('₹1,50,000.50')
  })

  it('renders a dash for missing or bad values', () => {
    expect(formatINR(null)).toBe('—')
    expect(formatINR('')).toBe('—')
    expect(formatINR('abc')).toBe('—')
  })
})

describe('formatLakhCrore', () => {
  it('uses lakh and crore units', () => {
    expect(formatLakhCrore(9_990_000)).toBe('₹99.9 lakh')
    expect(formatLakhCrore(12_000_000)).toBe('₹1.2 crore')
    expect(formatLakhCrore(50_000)).toBe('₹50,000')
  })
})
