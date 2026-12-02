import { useEffect, useState } from 'react'
import {
  AccessCodeError,
  fetchMyPlans,
  fetchPlan,
  googleCalendarUrl,
  icsUrl,
  localTime,
  LoginRequiredError,
  PlanNotFoundError,
  removeSavedPlanId,
  savedPlanIds,
  usd,
  type SavedPlan,
  type User,
} from '../api'
import { useT } from '../i18n'
import { PlanTimeline } from './PlanTimeline'

// Home: confirmed trips, newest first. Signed in: the account's trips from the server.
// Signed out (access-code flow): the plan ids this browser kept.
export function MyTrips(props: {
  user: User | null | undefined
  accessCode: string
  onNeedCode: () => void
  onSessionExpired: () => void
  onSignIn: () => void
  onNewPlan: () => void
}) {
  const t = useT()
  const [plans, setPlans] = useState<SavedPlan[] | null>(null)
  const [failed, setFailed] = useState(false)
  const { user, accessCode, onNeedCode, onSessionExpired } = props
  const signedIn = Boolean(user)

  useEffect(() => {
    if (user === undefined) return // still checking the session
    let cancelled = false
    const load: Promise<SavedPlan[]> = user ? fetchMyPlans() : loadBrowserTrips(accessCode, onNeedCode)
    load
      .then((rows) => !cancelled && setPlans(rows))
      .catch((e) => {
        if (cancelled) return
        if (e instanceof LoginRequiredError) onSessionExpired()
        else setFailed(true)
        setPlans([])
      })
    return () => {
      cancelled = true
    }
  }, [user, accessCode, onNeedCode, onSessionExpired])

  // Only browser-kept ids can be removed; account trips have no delete endpoint yet.
  const remove = (id: string) => {
    removeSavedPlanId(id)
    setPlans((ps) => ps?.filter((p) => p.id !== id) ?? null)
  }

  return (
    <section className="my-trips" aria-label={t.myTrips}>
      <div className="my-trips-head">
        <h1 className="headline">{t.myTrips}</h1>
        <button type="button" className="primary new-plan" onClick={props.onNewPlan}>
          {t.newPlan}
        </button>
      </div>
      {user === null && (
        <p className="muted trips-hint">
          {t.tripsSignInHint}{' '}
          <button type="button" className="text-button" onClick={props.onSignIn}>
            {t.signIn}
          </button>
        </p>
      )}
      {plans === null && <p className="muted">{t.loadingTrips}</p>}
      {failed && (
        <p className="reason" role="alert">
          {t.tripsLoadFailed}
        </p>
      )}
      {plans?.length === 0 && !failed && <p className="muted">{t.noTripsYet}</p>}
      <div className="cards">
        {plans?.map((p) => (
          <TripCard key={p.id} plan={p} onRemove={signedIn ? undefined : () => remove(p.id)} />
        ))}
      </div>
    </section>
  )
}

// The access-code flow's list. A plan the server no longer has is dropped from it.
async function loadBrowserTrips(accessCode: string, onNeedCode: () => void): Promise<SavedPlan[]> {
  const rows = await Promise.all(
    savedPlanIds().map((id) =>
      fetchPlan(id, accessCode).catch((e) => {
        if (e instanceof PlanNotFoundError) removeSavedPlanId(id)
        if (e instanceof AccessCodeError) onNeedCode()
        return null
      }),
    ),
  )
  return rows.filter((p): p is SavedPlan => p !== null)
}

function TripCard(props: { plan: SavedPlan; onRemove?: () => void }) {
  const t = useT()
  const [open, setOpen] = useState(false)
  const p = props.plan
  const f = p.flight
  return (
    <article className="card trip-card">
      <div className="card-top">
        <div>
          <div className="airline">{p.school}</div>
          <div className="muted">{t.moveInOn(localTime(p.move_in_at, t.weekdays))}</div>
        </div>
        <div className="total">{usd(p.total_usd)}</div>
      </div>
      <div className="muted">
        {f.origin} → {f.destination} · {f.airline} {f.flight_number} · {localTime(f.departs_at, t.weekdays)}
      </div>

      <div className="links">
        <a className="link-pill" href={icsUrl(p.id)}>
          {t.addToApple}
        </a>
        <a className="link-pill" href={googleCalendarUrl(p)} target="_blank" rel="noreferrer">
          {t.addToGoogle}
        </a>
      </div>
      <p className="muted">{t.calendarNote}</p>

      <div className="links">
        <button type="button" className="chip" aria-expanded={open} onClick={() => setOpen((o) => !o)}>
          {open ? t.hidePlan : t.showPlan}
        </button>
        {props.onRemove && (
          <button type="button" className="chip" onClick={props.onRemove}>
            {t.removeTrip}
          </button>
        )}
      </div>
      {open && <PlanTimeline plan={p} />}
    </article>
  )
}
