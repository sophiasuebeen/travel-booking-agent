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
  destination: string
  deeplink: string
}

export type Plan = {
  flight: Flight
  hotel: Hotel | null
  ride: Ride
  total_usd: number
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
}

export type School = { key: string; name: string; address: string; logo_url: string | null }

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

export async function sendChat(message: string, sessionId: string | null, accessCode: string): Promise<ChatResponse> {
  const res = await fetch('/api/chat', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-Access-Code': accessCode },
    body: JSON.stringify({ message, session_id: sessionId }),
  })
  if (res.status === 401) throw new AccessCodeError('access code required')
  if (!res.ok) throw new Error(`chat failed: ${res.status}`)
  return res.json()
}

const fmt = (timeZone: string) =>
  new Intl.DateTimeFormat('ko-KR', {
    timeZone,
    month: 'numeric',
    day: 'numeric',
    weekday: 'short',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  })

export const seoulTime = (iso: string) => fmt('Asia/Seoul').format(new Date(iso))
export const nyTime = (iso: string) => fmt('America/New_York').format(new Date(iso))
// Round half to even, like Python's f"{x:.0f}", so cards match the numbers the agent says.
const roundHalfEven = (n: number) => {
  const floor = Math.floor(n)
  const diff = n - floor
  if (Math.abs(diff - 0.5) < 1e-9) return floor % 2 === 0 ? floor : floor + 1
  return Math.round(n)
}
export const usd = (n: number) => `$${roundHalfEven(n).toLocaleString('en-US')}`
