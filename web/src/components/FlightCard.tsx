import { localTime, usd, type RankedFlight } from '../api'

export function FlightCard(props: { option: RankedFlight; number: number; onPick: () => void }) {
  const { flight: f, hotel_nights, total_usd, reason, reason_ko } = props.option
  const preferred = reason.includes('Preferred airline')
  const stops = f.stops === 0 ? '직항' : `경유 ${f.stops}회 · ${f.layovers.join(', ')}`

  return (
    <button className={`card flight-card ${props.number === 1 ? 'card-dark' : ''}`} onClick={props.onPick}>
      <div className="card-top">
        <span className="pill-number">{props.number}</span>
        <span className="airline">
          {f.airline} <span className="muted">{f.flight_number}</span>
        </span>
        {preferred && <span className="tag">선호 항공사</span>}
      </div>
      <div className="route">
        <div>
          <div className="time">{localTime(f.departs_at)}</div>
          <div className="muted">{f.origin} 출발 (한국 시각)</div>
        </div>
        <div className="route-line" aria-hidden />
        <div>
          <div className="time">{localTime(f.arrives_at)}</div>
          <div className="muted">{f.destination} 도착 (현지 시각)</div>
        </div>
      </div>
      <div className="muted">{stops}</div>
      <div className="cost-row">
        <span>항공권 {usd(f.price_usd)} · 호텔 {hotel_nights}박</span>
        <span className="total">예상 총 {usd(total_usd)}</span>
      </div>
      {(reason_ko || reason) && <p className="reason">{reason_ko || reason}</p>}
    </button>
  )
}
