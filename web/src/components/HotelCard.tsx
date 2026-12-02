import { usd, type Hotel, type Ride } from '../api'
import { useT } from '../i18n'

export function HotelCard(props: { hotel: Hotel; number: number; onPick: () => void }) {
  const t = useT()
  const h = props.hotel
  return (
    <button className="card hotel-card" onClick={props.onPick}>
      <div className="card-top">
        <span className="pill-number">{props.number}</span>
        <span className="airline">{h.name}</span>
      </div>
      <div className="muted">
        {t.walk(h.walk_minutes, h.rating)}
      </div>
      <div className="cost-row">
        <span>
          {t.perNight(usd(h.nightly_usd), h.nights)}
        </span>
        <span className="total">{usd(h.total_usd)}</span>
      </div>
    </button>
  )
}

export function RideCard(props: { ride: Ride }) {
  const t = useT()
  const r = props.ride
  return (
    <div className="card card-beige">
      <div className="airline">{t.rideTitle(r.vehicle)}</div>
      <div className="cost-row">
        <span className="muted">{t.rideTime(r.duration_min, r.late_night)}</span>
        <span className="total">
          {usd(r.low_usd)}–{usd(r.high_usd)}
        </span>
      </div>
      {r.long_transfer && (
        <p className="airline">{t.longTransfer}</p>
      )}
      <p className="reason">{t.rideEstimateNote}</p>
    </div>
  )
}
