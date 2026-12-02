import { localTime, usd, type Plan } from '../api'

export function PlanTimeline(props: { plan: Plan }) {
  const { flight: f, hotel, ride, total_usd } = props.plan
  const steps = [
    { title: `${f.destination} 도착`, detail: `${f.airline} ${f.flight_number}`, when: `${localTime(f.arrives_at)} 현지 시각` },
    {
      title: `${ride.vehicle}로 이동`,
      detail: `${hotel ? hotel.name : '학교'}까지 · ${usd(ride.low_usd)}–${usd(ride.high_usd)}`,
      when: `약 ${ride.duration_min}분`,
    },
    ...(hotel ? [{ title: `${hotel.name}`, detail: `${hotel.nights}박 · ${usd(hotel.total_usd)}`, when: '' }] : []),
    { title: '기숙사 입주', detail: 'Move-in', when: '' },
  ]

  return (
    <div className="plan">
      <div className="card card-dark plan-total">
        <div className="muted-on-dark">예상 총비용</div>
        <div className="big-number">{usd(total_usd)}</div>
        <div className="muted-on-dark">
          항공 {usd(f.price_usd)} + 호텔 {usd(hotel?.total_usd ?? 0)} + 이동 ~{usd(ride.mid_usd)}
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
            항공권 보기
          </a>
        )}
        {hotel?.booking_url && (
          <a className="link-pill" href={hotel.booking_url} target="_blank" rel="noreferrer">
            호텔 보기
          </a>
        )}
        <a className="link-pill" href={ride.deeplink} target="_blank" rel="noreferrer">
          Uber 열기
        </a>
      </div>
      <p className="reason">예약은 각 판매처에서 직접 해요. 가격은 바뀔 수 있어요.</p>
    </div>
  )
}
