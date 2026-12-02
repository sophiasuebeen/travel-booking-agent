import { usd, type Hotel, type Ride } from '../api'

export function HotelCard(props: { hotel: Hotel; number: number; onPick: () => void }) {
  const h = props.hotel
  return (
    <button className="card hotel-card" onClick={props.onPick}>
      <div className="card-top">
        <span className="pill-number">{props.number}</span>
        <span className="airline">{h.name}</span>
      </div>
      <div className="muted">
        학교까지 도보 {h.walk_minutes ?? '?'}분{h.rating ? ` · 평점 ${h.rating}` : ''}
      </div>
      <div className="cost-row">
        <span>
          {usd(h.nightly_usd)} × {h.nights}박
        </span>
        <span className="total">{usd(h.total_usd)}</span>
      </div>
    </button>
  )
}

export function RideCard(props: { ride: Ride }) {
  const r = props.ride
  return (
    <div className="card card-beige">
      <div className="airline">공항 이동 · {r.vehicle}</div>
      <div className="cost-row">
        <span className="muted">약 {r.duration_min}분{r.late_night ? ' · 심야 할증 가능' : ''}</span>
        <span className="total">
          {usd(r.low_usd)}–{usd(r.high_usd)}
        </span>
      </div>
      {r.long_transfer && (
        <p className="airline">학교까지 먼 거리예요. 공항 셔틀버스가 보통 훨씬 저렴해요.</p>
      )}
      <p className="reason">실시간 요금이 아닌 추정 범위예요.</p>
    </div>
  )
}
