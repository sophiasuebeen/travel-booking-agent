import { useEffect, useState } from 'react'
import {
  AccessCodeError,
  fetchPlan,
  googleCalendarUrl,
  icsUrl,
  localTime,
  PlanNotFoundError,
  removeSavedPlanId,
  savedPlanIds,
  usd,
  type SavedPlan,
} from '../api'
import { useT } from '../i18n'
import { PlanTimeline } from './PlanTimeline'

// Home: the trips confirmed in this browser, newest first.
export function MyTrips(props: { accessCode: string; onNeedCode: () => void; onNewPlan: () => void }) {
  const t = useT()
  const [plans, setPlans] = useState<SavedPlan[] | null>(null)
  const { accessCode, onNeedCode } = props

  useEffect(() => {
    let cancelled = false
    const ids = savedPlanIds()
    Promise.all(
      ids.map((id) =>
        fetchPlan(id, accessCode).catch((e) => {
          // Gone from the server (e.g. the database was reset): drop it from the list.
          if (e instanceof PlanNotFoundError) removeSavedPlanId(id)
          if (e instanceof AccessCodeError) onNeedCode()
          return null
        }),
      ),
    ).then((rows) => {
      if (!cancelled) setPlans(rows.filter((p): p is SavedPlan => p !== null))
    })
    return () => {
      cancelled = true
    }
  }, [accessCode, onNeedCode])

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
      {plans === null && <p className="muted">{t.loadingTrips}</p>}
      <div className="cards">
        {plans?.map((p) => <TripCard key={p.id} plan={p} onRemove={() => remove(p.id)} />)}
      </div>
    </section>
  )
}

function TripCard(props: { plan: SavedPlan; onRemove: () => void }) {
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
        <button type="button" className="chip" onClick={props.onRemove}>
          {t.removeTrip}
        </button>
      </div>
      {open && <PlanTimeline plan={p} />}
    </article>
  )
}
