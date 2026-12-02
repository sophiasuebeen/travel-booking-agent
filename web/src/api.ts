// Types mirror the backend's pydantic models (backend/app/models.py).

export type Flight = {
  airline: string
  flight_number: string
  origin: string
  destination: string
  departs_at: string
  arrives_at: string
  stops: number
  layovers: string[]
  price_usd: number
  booking_url: string | null
}

export type RankedFlight = {
  flight: Flight
  hotel_nights: number
  total_usd: number
  reason: string
  reason_ko: string
}

export type Hotel = {
  name: string
  nightly_usd: number
  nights: number
  total_usd: number
  walk_minutes: number | null
  rating: number | null
  booking_url: string | null
}

export type Ride = {
  vehicle: string
  low_usd: number
  high_usd: number
  mid_usd: number
  duration_min: number
  late_night: boolean
  long_transfer: boolean
  destination: string
  deeplink: string
}

export type Plan = {
  flight: Flight
  hotel: Hotel | null
  ride: Ride
  total_usd: number
}

// A plan read back from the server (GET /api/plans/{id}).
export type SavedPlan = Plan & {
  id: string
  status: 'draft' | 'confirmed'
  school: string
  move_in_at: string // campus local time
  created_at: string
}

export type Stage = 'collecting' | 'choosing_flight' | 'choosing_hotel' | 'done'

export type ChatResponse = {
  session_id: string
  reply: string
  stage: Stage
  flight_options: RankedFlight[]
  hotel_options: Hotel[]
  ride: Ride | null
  plan: Plan | null
  plan_id: string | null
  trip: TripState | null
}

// What the agent saved with set_trip_details (backend TripParams + preferences).
export type TripState = {
  school: string
  move_in_at: string // campus local time
  date_from: string
  date_to: string
  large_suitcases: number
  preferred_airlines?: string[]
  direct_premium_usd?: number
}

export type School = {
  key: string
  name: string
  address: string
  airports: string[]
  aliases: string[]
  logo_url: string | null
}

export async function fetchSchools(): Promise<School[]> {
  const res = await fetch('/api/schools')
  if (!res.ok) throw new Error(`schools failed: ${res.status}`)
  return res.json()
}

export async function fetchDepartureRange(
  moveIn: string,
): Promise<{ date_from: string; date_to: string; max_days: number }> {
  const res = await fetch(`/api/departure-range?move_in=${moveIn}`)
  if (!res.ok) throw new Error(`range failed: ${res.status}`)
  return res.json()
}

export class AccessCodeError extends Error {}
export class BusyError extends Error {}

const CODE_KEY = 'arrival-access-code'

export function savedAccessCode(): string {
  try {
    return localStorage.getItem(CODE_KEY) ?? ''
  } catch {
    return ''
  }
}

export function saveAccessCode(code: string) {
  try {
    localStorage.setItem(CODE_KEY, code)
  } catch {
    // private mode etc.: the code just won't be remembered
  }
}

export async function sendChat(
  message: string,
  sessionId: string | null,
  accessCode: string,
  lang: 'ko' | 'en',
): Promise<ChatResponse> {
  const res = await fetch('/api/chat', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-Access-Code': accessCode },
    body: JSON.stringify({ message, session_id: sessionId, lang }),
  })
  if (res.status === 401) throw new AccessCodeError('access code required')
  if (res.status === 503) throw new BusyError('assistant busy')
  if (!res.ok) throw new Error(`chat failed: ${res.status}`)
  return res.json()
}

export class PlanNotFoundError extends Error {}

async function planRequest(path: string, accessCode: string, method = 'GET'): Promise<SavedPlan> {
  const res = await fetch(`/api/plans/${path}`, { method, headers: { 'X-Access-Code': accessCode } })
  if (res.status === 401) throw new AccessCodeError('access code required')
  if (res.status === 404) throw new PlanNotFoundError('plan not found')
  if (!res.ok) throw new Error(`plan request failed: ${res.status}`)
  return res.json()
}

export const fetchPlan = (id: string, accessCode: string) => planRequest(id, accessCode)
export const confirmPlan = (id: string, accessCode: string) => planRequest(`${id}/confirm`, accessCode, 'POST')

// "My trips": v1 has no accounts, so confirmed plan ids live in this browser.
const SAVED_KEY = 'arrival-saved-plans'

export function savedPlanIds(): string[] {
  try {
    const ids: unknown = JSON.parse(localStorage.getItem(SAVED_KEY) ?? '[]')
    return Array.isArray(ids) ? ids.filter((x): x is string => typeof x === 'string') : []
  } catch {
    return []
  }
}

function writeSavedPlanIds(ids: string[]) {
  try {
    localStorage.setItem(SAVED_KEY, JSON.stringify(ids))
  } catch {
    // private mode etc.: the trip stays on the server, just not listed here
  }
}

export const addSavedPlanId = (id: string) => writeSavedPlanIds([id, ...savedPlanIds().filter((x) => x !== id)])
export const removeSavedPlanId = (id: string) => writeSavedPlanIds(savedPlanIds().filter((x) => x !== id))

// Calendar export. The .ics URL needs no access code, so Apple Calendar can open it directly.
export const icsUrl = (planId: string) => `/api/plans/${planId}/calendar.ics`

// 2027-01-16T01:00:00.000Z -> 20270116T010000Z
const gcalTime = (iso: string) => new Date(iso).toISOString().replace(/[-:]/g, '').replace(/\.\d{3}/, '')

// Google Calendar's link adds one event: the flight, with the rest of the trip in its notes.
export function googleCalendarUrl(plan: SavedPlan): string {
  const f = plan.flight
  const notes = [
    `${f.airline} ${f.flight_number}`,
    plan.hotel ? `Hotel: ${plan.hotel.name} (${plan.hotel.nights} night(s))` : null,
    `Ride: ${plan.ride.vehicle}, about $${plan.ride.low_usd}-${plan.ride.high_usd}`,
    `Move-in: ${plan.move_in_at.slice(0, 16).replace('T', ' ')} (campus time)`,
  ]
    .filter(Boolean)
    .join('\n')
  const params = new URLSearchParams({
    action: 'TEMPLATE',
    text: `Flight ${f.origin} → ${f.destination} (${f.flight_number})`,
    dates: `${gcalTime(f.departs_at)}/${gcalTime(f.arrives_at)}`,
    details: notes,
    location: `${f.origin} airport`,
  })
  return `https://calendar.google.com/calendar/render?${params}`
}

// Show the wall-clock time written in the ISO string (the airport's local time).
// Converting through Date would show it in the browser's time zone instead.
export const localTime = (iso: string, weekdays = '일월화수목금토') => {
  const m = iso.match(/^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})/)
  if (!m) return iso
  const [, y, mo, d, h, mi] = m
  const weekday = weekdays[new Date(Date.UTC(+y, +mo - 1, +d)).getUTCDay()]
  return `${+mo}/${+d}(${weekday}) ${h}:${mi}`
}

// Round half to even, like Python's f"{x:.0f}", so cards match the numbers the agent says.
const roundHalfEven = (n: number) => {
  const floor = Math.floor(n)
  const diff = n - floor
  if (Math.abs(diff - 0.5) < 1e-9) return floor % 2 === 0 ? floor : floor + 1
  return Math.round(n)
}
export const usd = (n: number) => `$${roundHalfEven(n).toLocaleString('en-US')}`
