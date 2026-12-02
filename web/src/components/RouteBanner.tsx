import type { Stage } from '../api'
import { useT } from '../i18n'
import { FORM_STEPS, shortDay, stepsDone, type TripDraft } from '../trip'
import airportGate from '../assets/photos/airport-gate.jpg'
import { RoutePin } from './RoutePin'

const ROUTE =
  'M-40 232 C 240 214, 520 250, 780 212 C 900 194, 950 112, 1070 104 C 1170 98, 1210 150, 1310 126 C 1370 112, 1410 96, 1460 88'
// Where each pin sits along the route (share of its length), measured from ROUTE.
const AT_PLANE = 0.536
const AT_BED = 0.74

export type Chip = { label: string; step: number }

// Plan-screen banner: the white route fills in as the plan progresses and pins light up
// (flights found -> hotel step -> done). Chips show answers and reopen that form question.
export function RouteBanner(props: {
  stage: Stage
  draft: TripDraft
  formStep: number
  onEdit: (step: number) => void
}) {
  const t = useT()
  const { stage, draft } = props
  const { school, moveIn, range } = draft
  const day = (d: Date) => shortDay(d, t.weekdays)

  const answered = stage === 'collecting' ? Math.min(stepsDone(draft), props.formStep) : FORM_STEPS
  const progress =
    stage === 'done' ? 1 : stage === 'choosing_hotel' ? AT_BED : stage === 'choosing_flight' ? AT_PLANE : 0.06 + answered * 0.11

  const title =
    stage === 'done' && school && moveIn
      ? t.bannerDone(t.monthDay(moveIn), school.key)
      : school && moveIn
        ? t.bannerTrip(school.key, t.monthDay(moveIn))
        : school
          ? t.bannerSchoolOnly(school.key)
          : t.bannerAsk

  const chips: Chip[] = []
  if (stage !== 'done') {
    if (school && answered > 0) chips.push({ label: school.key, step: 0 })
    if (moveIn && answered > 1) chips.push({ label: t.summary.moveIn(day(moveIn), draft.moveInTime), step: 1 })
    if (range?.from && range.to && answered > 2)
      chips.push({ label: t.summary.depart(day(range.from), day(range.to)), step: 2 })
    if (answered > 3) chips.push({ label: t.summary.bags(draft.bags), step: 3 })
  }

  return (
    <section className="route-banner" aria-label={t.planEyebrow}>
      <img src={airportGate} alt="" className="photo" />
      <div className="photo-dim photo-dim-left" />
      <svg viewBox="0 0 1400 260" preserveAspectRatio="xMaxYMid slice" aria-hidden className="route-banner-art">
        <path d={ROUTE} className="route-track" pathLength={1} />
        <path
          d={ROUTE}
          className="route-fill"
          pathLength={1}
          style={{ strokeDasharray: `${progress} 2` }}
        />
        <RoutePin x={780} y={212} icon="plane" lit={stage !== 'collecting'} />
        <RoutePin x={1070} y={104} icon="bed" lit={stage === 'choosing_hotel' || stage === 'done'} />
        <RoutePin x={1310} y={126} icon="home" lit={stage === 'done'} />
      </svg>
      <div className="route-banner-text">
        <p className="eyebrow">
          {t.planEyebrow}
          {moveIn && ` · ${t.term(moveIn.getMonth() + 1, moveIn.getFullYear())}`}
        </p>
        <h1 className="route-banner-title">{title}</h1>
        {chips.length > 0 ? (
          <div className="edit-chips">
            {chips.map((c) => (
              <button
                key={c.step}
                type="button"
                className="edit-chip"
                aria-label={t.editChip(c.label)}
                onClick={() => props.onEdit(c.step)}
              >
                {c.label}
                <svg width="12" height="12" viewBox="0 0 16 16" aria-hidden>
                  <path d="M10.5 2.5l3 3L6 13H3v-3z" className="edit-icon" />
                </svg>
              </button>
            ))}
          </div>
        ) : (
          stage === 'collecting' && <p className="route-banner-sub">{t.bannerSub}</p>
        )}
      </div>
    </section>
  )
}
