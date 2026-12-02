import { localTime, usd, type RankedFlight } from '../api'
import { useLang, useT } from '../i18n'

export function FlightCard(props: { option: RankedFlight; number: number; onPick: () => void }) {
  const t = useT()
  const lang = useLang()
  const { flight: f, hotel_nights, total_usd, reason, reason_ko } = props.option
  const preferred = reason.includes('Preferred airline')
  const stops = f.stops === 0 ? t.nonstop : t.stops(f.stops, f.layovers.join(', '))
  const why = lang === 'ko' ? reason_ko || reason : reason

  return (
    <button className={`card flight-card ${props.number === 1 ? 'card-dark' : ''}`} onClick={props.onPick}>
      <div className="card-top">
        <span className="pill-number">{props.number}</span>
        <span className="airline">
          {f.airline} <span className="muted">{f.flight_number}</span>
        </span>
        {preferred && <span className="tag">{t.preferredTag}</span>}
      </div>
      <div className="route">
        <div>
          <div className="time">{localTime(f.departs_at, t.weekdays)}</div>
          <div className="muted">{t.departs(f.origin)}</div>
        </div>
        <div className="route-line" aria-hidden />
        <div>
          <div className="time">{localTime(f.arrives_at, t.weekdays)}</div>
          <div className="muted">{t.arrives(f.destination)}</div>
        </div>
      </div>
      <div className="muted">{stops}</div>
      <div className="cost-row">
        <span>{t.ticketAndNights(usd(f.price_usd), hotel_nights)}</span>
        <span className="total">{t.estTotal(usd(total_usd))}</span>
      </div>
      {why && <p className="reason">{why}</p>}
    </button>
  )
}
