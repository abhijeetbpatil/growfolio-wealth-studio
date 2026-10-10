import { z } from 'zod'

// Commas are welcome in input ("2,50,000"); the API gets a plain decimal string.
const decimal = (msg: string) =>
  z
    .string()
    .trim()
    .transform((s) => s.replace(/,/g, ''))
    .pipe(z.string().regex(/^\d{1,14}(\.\d{1,2})?$/, msg))

export const money = decimal('Enter an amount like 85000 or 85,000.50')
export const optionalMoney = z.union([z.literal(''), money])
export const percent = z.union([
  z.literal(''),
  decimal('Enter a rate like 8 or 7.5').refine((v) => Number(v) <= 30, 'Enter 30 or less'),
])
export const isoDate = z.string().regex(/^\d{4}-\d{2}-\d{2}$/, 'Pick a date')
export const optionalDate = z.union([z.literal(''), isoDate])
export const name = z.string().trim().min(1, 'Required').max(120)
export const optionalText = (max: number) => z.string().trim().max(max)

/** Blank optional inputs go to the API as null (clears the value on edit). */
export const orNull = (v: string) => (v.trim() === '' ? null : v.trim())

export const str = (v: string | number | null | undefined) =>
  v === null || v === undefined ? '' : String(v)

/** yyyy-mm-dd in local time, for <input type="date"> defaults. */
export function isoDay(d: Date) {
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
}
