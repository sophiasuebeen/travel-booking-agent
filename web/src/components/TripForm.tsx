import { useState, type Dispatch, type SetStateAction } from 'react'
import { DayPicker } from 'react-day-picker'
import { enUS, ko } from 'react-day-picker/locale'
import 'react-day-picker/style.css'
import { fetchDepartureRange, type School } from '../api'
import { AIRLINE_CHOICES, useLang, useT } from '../i18n'
import {
  daysBetween,
  FORM_STEPS,
  fromIso,
  shortDay,
  stepsDone,
  toIso,
  XL_MIN_LARGE_SUITCASES,
  type TripDraft,
} from '../trip'

const NONSTOP_BUDGETS = [0, 100, 200, 300]
const MOVE_IN_TIMES = Array.from({ length: 13 }, (_, i) => `${String(8 + i).padStart(2, '0')}:00`)

export type TripFormValue = { display: string; payload: string }

const matches = (s: School, q: string) => {
  const query = q.trim().toLowerCase()
  if (!query) return true
  return [s.key, s.name, ...s.aliases].some((x) => x.toLowerCase().includes(query))
}

// Badge text when there's no logo: short keys as they are (NYU, GATECH), a common short
// name where initials would clash (Northeastern vs Northwestern), otherwise the name's
// initials (Northwestern University -> NU, The Ohio State University -> OSU).
const BADGE_NAMES: Record<string, string> = { NORTHEASTERN: 'NEU', RUTGERS: 'RU' }
const badgeText = (s: School) =>
  BADGE_NAMES[s.key] ??
  (s.key.length <= 6
    ? s.key
    : s.name
        .split(/[\s-]+/)
        .filter((w) => /^[A-Z]/.test(w) && w !== 'The')
        .map((w) => w[0])
        .join('')
        .slice(0, 4))

function SchoolLogo({ school }: { school: School }) {
  const [failed, setFailed] = useState(false)
  if (!school.logo_url || failed) {
    const text = badgeText(school)
    return <span className={text.length > 4 ? 'badge badge-long' : 'badge'}>{text}</span>
  }
  return (
    <img
      src={school.logo_url}
      alt=""
      className="school-logo"
      width={44}
      height={44}
      decoding="async"
      onError={() => setFailed(true)}
    />
  )
}

// One question at a time: school -> move-in -> departure range -> luggage and preferences.
export function TripForm(props: {
  draft: TripDraft
  setDraft: Dispatch<SetStateAction<TripDraft>>
  step: number
  setStep: (step: number) => void
  schools: School[]
  disabled: boolean
  onSubmit: (v: TripFormValue) => void
  onCancel?: () => void // shown when editing a trip that was already searched
}) {
  const t = useT()
  const lang = useLang()
  const locale = lang === 'ko' ? ko : enUS
  const day = (d: Date) => shortDay(d, t.weekdays)
  const { draft, setDraft, step, setStep } = props
  const { school, moveIn, moveInTime, range, maxDays, bags, airlines, budget } = draft
  const set = (patch: Partial<TripDraft>) => setDraft((d) => ({ ...d, ...patch }))
  const [schoolQuery, setSchoolQuery] = useState('')

  const today = new Date()
  today.setHours(0, 0, 0, 0)

  const pickMoveIn = async (picked: Date | undefined) => {
    set({ moveIn: picked, range: undefined })
    if (!picked) return
    try {
      const r = await fetchDepartureRange(toIso(picked)) // same rule the agent uses
      set({ range: { from: fromIso(r.date_from), to: fromIso(r.date_to) }, maxDays: r.max_days })
    } catch {
      set({ range: { from: picked, to: picked } })
    }
  }

  const toggleAirline = (a: string) =>
    set({ airlines: airlines.includes(a) ? airlines.filter((x) => x !== a) : [...airlines, a] })

  const advance = () => setStep(step + 1)

  const ready = school && moveIn && range?.from && range?.to
  const submit = () => {
    if (!ready || !range?.from || !range.to || !moveIn || !school) return
    const airlineLabels = AIRLINE_CHOICES.filter((a) => airlines.includes(a.value)).map((a) => a[lang])
    const display = [
      school.key,
      t.summary.moveIn(day(moveIn), moveInTime),
      t.summary.depart(day(range.from), day(range.to)),
      t.summary.bags(bags),
      airlineLabels.length ? t.summary.airlines(airlineLabels.join(', ')) : t.summary.noAirlines,
      budget ? t.summary.budget(budget) : t.summary.noBudget,
    ].join(' · ')
    const payload =
      `[trip form] school=${school.key}; move_in_date=${toIso(moveIn)}; move_in_time=${moveInTime}; ` +
      `date_from=${toIso(range.from)}; date_to=${toIso(range.to)}; large_suitcases=${bags}; ` +
      `preferred_airlines=${airlines.join(',')}; direct_premium_usd=${budget}`
    props.onSubmit({ display, payload })
  }

  const q = t.questions[step]
  const sub = step === 2 ? t.departureHint(maxDays) : q.sub

  let next: { label: string; disabled: boolean; onClick: () => void } | null = null
  if (step === 1)
    next = {
      label: moveIn ? t.nextWith(`${day(moveIn)} ${moveInTime}`) : t.pickDateFirst,
      disabled: !moveIn || !range?.from,
      onClick: advance,
    }
  if (step === 2)
    next = {
      label: range?.from && range.to ? t.nextWith(`${day(range.from)} ~ ${day(range.to)}`) : t.pickDateFirst,
      disabled: !range?.from || !range.to,
      onClick: advance,
    }
  if (step === 3) next = { label: t.findFlights, disabled: !ready || props.disabled, onClick: submit }

  return (
    <section className="trip-form card" aria-labelledby="form-question">
      <div className="form-progress">
        <span className="form-step-num">{t.stepOf(step + 1, FORM_STEPS)}</span>
        <span className="form-dots" aria-hidden>
          {Array.from({ length: FORM_STEPS }, (_, i) => (
            <span key={i} className={i < step ? 'dot dot-done' : i === step ? 'dot dot-now' : 'dot'} />
          ))}
        </span>
        {props.onCancel && (
          <button type="button" className="text-button form-cancel" onClick={props.onCancel}>
            {t.backToResults}
          </button>
        )}
      </div>

      {/* key: replay the slide-in when the question changes */}
      <div key={step} className="form-step">
        <h1 id="form-question" className="question">
          {q.title}
        </h1>
        {sub && <p className="muted question-sub">{sub}</p>}

        {step === 0 && (
          <div className="form-body">
            {props.schools.length === 0 && <p className="muted">{t.loadingSchools}</p>}
            <label className="visually-hidden" htmlFor="school-search">
              {t.schoolSearch}
            </label>
            <input
              id="school-search"
              className="search"
              placeholder={t.schoolSearchPlaceholder}
              value={schoolQuery}
              onChange={(e) => setSchoolQuery(e.target.value)}
            />
            <div className="school-list">
              {props.schools.filter((s) => matches(s, schoolQuery)).map((s) => (
                <button
                  key={s.key}
                  type="button"
                  className={`school ${school?.key === s.key ? 'school-on' : ''}`}
                  onClick={() => {
                    set({ school: s })
                    // Dates already chosen (editing from the banner): go straight to the search step.
                    setStep(stepsDone({ ...draft, school: s }) === 3 ? FORM_STEPS - 1 : 1)
                  }}
                  aria-pressed={school?.key === s.key}
                >
                  <SchoolLogo school={s} />
                  <span>
                    <span className="airline">{s.name}</span>
                    <span className="muted block">{s.address}</span>
                  </span>
                </button>
              ))}
            </div>
            <p className="muted">{t.schoolsSupported(props.schools.length)}</p>
          </div>
        )}

        {step === 1 && (
          <div className="form-body form-split">
            <div className="calendar-card">
              <DayPicker
                mode="single"
                locale={locale}
                selected={moveIn}
                onSelect={pickMoveIn}
                disabled={{ before: today }}
                defaultMonth={moveIn ?? today}
              />
            </div>
            <label className="time-field">
              <span className="muted">{t.moveInTime}</span>
              <select value={moveInTime} onChange={(e) => set({ moveInTime: e.target.value })}>
                {MOVE_IN_TIMES.map((time) => (
                  <option key={time}>{time}</option>
                ))}
              </select>
            </label>
          </div>
        )}

        {step === 2 && moveIn && range?.from && (
          <div className="form-body">
            <div className="calendar-card">
              <DayPicker
                key={toIso(moveIn)} // remount so the calendar opens on the new default range
                mode="range"
                locale={locale}
                numberOfMonths={range.from.getMonth() === moveIn.getMonth() ? 1 : 2}
                selected={range}
                onSelect={(r) => set({ range: r })}
                max={maxDays - 1}
                disabled={[{ before: today }, { after: moveIn }]}
                defaultMonth={range.from}
                resetOnSelect
              />
            </div>
            {range.to && (
              <p className="airline">
                {day(range.from)} ~ {day(range.to)} · {t.days(daysBetween(range.from, range.to))}
              </p>
            )}
          </div>
        )}

        {step === 3 && (
          <div className="form-body">
            <div className="form-split">
              <div className="row white-card">
                <span>{t.suitcases}</span>
                <span className="stepper">
                  <button type="button" onClick={() => set({ bags: Math.max(0, bags - 1) })} aria-label={t.fewerBags}>
                    −
                  </button>
                  <span aria-live="polite">{t.bagCount(bags)}</span>
                  <button type="button" onClick={() => set({ bags: Math.min(6, bags + 1) })} aria-label={t.moreBags}>
                    +
                  </button>
                </span>
              </div>
              <p className="white-card bag-hint">
                <span className="hint-dot" aria-hidden />
                {t.bagHint(bags, bags >= XL_MIN_LARGE_SUITCASES)}
              </p>
            </div>
            <div className="row wrap">
              <span>{t.preferredAirlines}</span>
              <span className="chips">
                {AIRLINE_CHOICES.map((a) => (
                  <button
                    key={a.value}
                    type="button"
                    className={`chip ${airlines.includes(a.value) ? 'chip-on' : ''}`}
                    aria-pressed={airlines.includes(a.value)}
                    onClick={() => toggleAirline(a.value)}
                  >
                    {a[lang]}
                  </button>
                ))}
              </span>
            </div>
            <div className="row wrap">
              <span>{t.nonstopBudget}</span>
              <span className="chips">
                {NONSTOP_BUDGETS.map((b) => (
                  <button
                    key={b}
                    type="button"
                    className={`chip ${budget === b ? 'chip-on' : ''}`}
                    aria-pressed={budget === b}
                    onClick={() => set({ budget: b })}
                  >
                    {b === 0 ? t.noPreference : `+$${b}`}
                  </button>
                ))}
              </span>
            </div>
          </div>
        )}
      </div>

      <div className="form-nav">
        {step > 0 && (
          <button type="button" className="text-button" onClick={() => setStep(step - 1)}>
            {t.back}
          </button>
        )}
        <span className="spacer" />
        {next && (
          <button type="button" className="primary form-next" disabled={next.disabled} onClick={next.onClick}>
            {next.label}
          </button>
        )}
      </div>
      <p className="muted">{t.chatHint}</p>
    </section>
  )
}
