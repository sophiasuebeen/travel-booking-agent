import { localTime, usd, type Plan } from '../api'
import { useT } from '../i18n'

export function PlanTimeline(props: { plan: Plan }) {
  const t = useT()
  const { flight: f, hotel, ride, total_usd } = props.plan
  const steps = [
    {
      title: t.landAt(f.destination),
      detail: `${f.airline} ${f.flight_number}`,
      when: t.localTimeLabel(localTime(f.arrives_at, t.weekdays)),
    },
    {
      title: t.rideTo(ride.vehicle),
      detail: t.rideToDetail(hotel?.name ?? null, `${usd(ride.low_usd)}–${usd(ride.high_usd)}`),
      when: t.minutesAbout(ride.duration_min),
    },
    ...(hotel ? [{ title: `${hotel.name}`, detail: t.hotelNights(hotel.nights, usd(hotel.total_usd)), when: '' }] : []),
    { title: t.moveIn, detail: '', when: '' },
  ]

  return (
    <div className="plan">
      <div className="card card-dark plan-total">
        <div className="muted-on-dark">{t.estTotalCost}</div>
        <div className="big-number">{usd(total_usd)}</div>
        <div className="muted-on-dark">
          {t.breakdown(usd(f.price_usd), usd(hotel?.total_usd ?? 0), usd(ride.mid_usd))}
        </div>
      </div>

      <ol className="timeline">
        {steps.map((s, i) => (
          <li key={i}>
            <span className="pin" aria-hidden />
            <div>
              <div className="airline">{s.title}</div>
              <div className="muted">
                {s.detail}
                {s.when && ` · ${s.when}`}
              </div>
            </div>
          </li>
        ))}
      </ol>

      <div className="links">
        {f.booking_url && (
          <a className="link-pill" href={f.booking_url} target="_blank" rel="noreferrer">
            {t.viewFlight}
          </a>
        )}
        {hotel?.booking_url && (
          <a className="link-pill" href={hotel.booking_url} target="_blank" rel="noreferrer">
            {t.viewHotel}
          </a>
        )}
        <a className="link-pill" href={ride.deeplink} target="_blank" rel="noreferrer">
          {t.openUber}
        </a>
      </div>
      <p className="reason">{t.bookingNote}</p>
    </div>
  )
}
