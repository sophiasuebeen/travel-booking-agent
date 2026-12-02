// The trip the user is filling in. App owns it so the route banner and its edit chips can show it.
import type { DateRange } from 'react-day-picker'
import type { School, TripState } from './api'

export type TripDraft = {
  school: School | null
  moveIn: Date | undefined
  moveInTime: string
  range: DateRange | undefined
  maxDays: number
  bags: number
  airlines: string[] // canonical names the backend understands
  budget: number
}

export const emptyDraft = (): TripDraft => ({
  school: null,
  moveIn: undefined,
  moveInTime: '10:00',
  range: undefined,
  maxDays: 7,
  bags: 2,
  airlines: [],
  budget: 0,
})

export const FORM_STEPS = 4 // school, move-in, departure range, luggage and preferences

// Mirrors XL_MIN_LARGE_SUITCASES in backend/app/tools/estimate_ride.py.
export const XL_MIN_LARGE_SUITCASES = 3

// Dates as local calendar days; never via toISOString (that would shift by time zone).
export const toIso = (d: Date) =>
  `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
export const fromIso = (s: string) => {
  const [y, m, d] = s.slice(0, 10).split('-').map(Number)
  return new Date(y, m - 1, d)
}
export const shortDay = (d: Date, weekdays: string) => `${d.getMonth() + 1}/${d.getDate()}(${weekdays[d.getDay()]})`
export const daysBetween = (a: Date, b: Date) => Math.round((b.getTime() - a.getTime()) / 86_400_000) + 1

// Number of form steps that are complete, in order.
export function stepsDone(d: TripDraft): number {
  if (!d.school) return 0
  if (!d.moveIn) return 1
  if (!d.range?.from || !d.range.to) return 2
  return 3
}

// The trip the agent saved (session state), as a draft, so the banner and chips also work
// when the user typed the trip in chat instead of using the form.
export function draftFromTrip(trip: TripState, schools: School[]): TripDraft {
  return {
    school: schools.find((s) => s.key === trip.school) ?? null,
    moveIn: fromIso(trip.move_in_at), // the string is in campus local time
    moveInTime: trip.move_in_at.slice(11, 16),
    range: { from: fromIso(trip.date_from), to: fromIso(trip.date_to) },
    maxDays: 7,
    bags: trip.large_suitcases,
    airlines: trip.preferred_airlines ?? [],
    budget: trip.direct_premium_usd ?? 0,
  }
}
