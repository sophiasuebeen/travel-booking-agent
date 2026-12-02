import { useEffect, useState } from 'react'
import { DayPicker, type DateRange } from 'react-day-picker'
import { enUS, ko } from 'react-day-picker/locale'
import 'react-day-picker/style.css'
import { fetchDepartureRange, fetchSchools, type School } from '../api'
import { AIRLINE_CHOICES, useLang, useT } from '../i18n'

const NONSTOP_BUDGETS = [0, 100, 200, 300]
const MOVE_IN_TIMES = Array.from({ length: 13 }, (_, i) => `${String(8 + i).padStart(2, '0')}:00`)

// Dates as local calendar days; never via toISOString (that would shift by time zone).
const toIso = (d: Date) =>
  `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
const fromIso = (s: string) => {
  const [y, m, d] = s.split('-').map(Number)
  return new Date(y, m - 1, d)
}
const short = (d: Date, weekdays: string) => `${d.getMonth() + 1}/${d.getDate()}(${weekdays[d.getDay()]})`
const daysBetween = (a: Date, b: Date) => Math.round((b.getTime() - a.getTime()) / 86_400_000) + 1

export type TripFormValue = { display: string; payload: string }

const matches = (s: School, q: string) => {
  const query = q.trim().toLowerCase()
  if (!query) return true
  return [s.key, s.name, ...s.aliases].some((x) => x.toLowerCase().includes(query))
}

export function TripForm(props: { disabled: boolean; onSubmit: (v: TripFormValue) => void }) {
  const t = useT()
  const lang = useLang()
  const locale = lang === 'ko' ? ko : enUS
  const day = (d: Date) => short(d, t.weekdays)
  const [schools, setSchools] = useState<School[]>([])
  const [school, setSchool] = useState<School | null>(null)
  const [schoolQuery, setSchoolQuery] = useState('')
  const [moveIn, setMoveIn] = useState<Date | undefined>()
  const [moveInTime, setMoveInTime] = useState('10:00')
  const [range, setRange] = useState<DateRange | undefined>()
  const [maxDays, setMaxDays] = useState(7)
  const [bags, setBags] = useState(2)
  const [airlines, setAirlines] = useState<string[]>([])
  const [budget, setBudget] = useState(0)

  const today = new Date()
  today.setHours(0, 0, 0, 0)

  useEffect(() => {
    fetchSchools()
      .then((list) => {
        setSchools(list)
        if (list.length === 1) setSchool(list[0])
      })
      .catch(() => setSchools([]))
  }, [])

  const pickMoveIn = async (day: Date | undefined) => {
    setMoveIn(day)
    setRange(undefined)
    if (!day) return
    try {
      const r = await fetchDepartureRange(toIso(day)) // same rule the agent uses
      setRange({ from: fromIso(r.date_from), to: fromIso(r.date_to) })
      setMaxDays(r.max_days)
    } catch {
      setRange({ from: day, to: day })
    }
  }

  const toggleAirline = (a: string) =>
    setAirlines((list) => (list.includes(a) ? list.filter((x) => x !== a) : [...list, a]))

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

  return (
    <div className="trip-form">
      <h1 className="headline">{t.formHeadline}</h1>

      <fieldset className="card">
        <legend className="step">{t.stepSchool}</legend>
        {schools.length === 0 && <p className="muted">{t.loadingSchools}</p>}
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
          {schools.filter((s) => matches(s, schoolQuery)).map((s) => (
            <button
              key={s.key}
              type="button"
              className={`school ${school?.key === s.key ? 'school-on' : ''}`}
              onClick={() => setSchool(s)}
              aria-pressed={school?.key === s.key}
            >
              {s.logo_url ? <img src={s.logo_url} alt="" className="school-logo" /> : <span className="badge">{s.key}</span>}
              <span>
                <span className="airline">{s.name}</span>
                <span className="muted block">{s.address}</span>
              </span>
            </button>
          ))}
        </div>
        <p className="muted">{t.schoolsSupported(schools.length)}</p>
      </fieldset>

      <fieldset className="card">
        <legend className="step">{t.stepMoveIn}</legend>
        <DayPicker
          mode="single"
          locale={locale}
          selected={moveIn}
          onSelect={pickMoveIn}
          disabled={{ before: today }}
          defaultMonth={moveIn ?? today}
        />
        <label className="row">
          <span>{t.moveInTime}</span>
          <select value={moveInTime} onChange={(e) => setMoveInTime(e.target.value)}>
            {MOVE_IN_TIMES.map((t) => (
              <option key={t}>{t}</option>
            ))}
          </select>
        </label>
      </fieldset>

      {moveIn && range?.from && (
        <fieldset className="card">
          <legend className="step">{t.stepDeparture}</legend>
          <p className="muted">{t.departureHint(maxDays)}</p>
          <DayPicker
            key={toIso(moveIn)} // remount so the calendar opens on the new default range
            mode="range"
            locale={locale}
            numberOfMonths={range.from.getMonth() === moveIn.getMonth() ? 1 : 2}
            selected={range}
            onSelect={setRange}
            max={maxDays - 1}
            disabled={[{ before: today }, { after: moveIn }]}
            defaultMonth={range.from}
            resetOnSelect
          />
          {range.to && (
            <p className="airline">
              {day(range.from)} ~ {day(range.to)} · {t.days(daysBetween(range.from, range.to))}
            </p>
          )}
        </fieldset>
      )}

      <fieldset className="card">
        <legend className="step">{t.stepPrefs}</legend>
        <div className="row">
          <span>{t.suitcases}</span>
          <span className="stepper">
            <button type="button" onClick={() => setBags((b) => Math.max(0, b - 1))} aria-label={t.fewerBags}>
              −
            </button>
            <span aria-live="polite">{t.bagCount(bags)}</span>
            <button type="button" onClick={() => setBags((b) => Math.min(6, b + 1))} aria-label={t.moreBags}>
              +
            </button>
          </span>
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
                onClick={() => setBudget(b)}
              >
                {b === 0 ? t.noPreference : `+$${b}`}
              </button>
            ))}
          </span>
        </div>
      </fieldset>

      <button type="button" className="primary" disabled={!ready || props.disabled} onClick={submit}>
        {t.findFlights}
      </button>
      <p className="muted">{t.chatHint}</p>
    </div>
  )
}
