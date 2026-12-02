import { useEffect, useState } from 'react'
import { DayPicker, type DateRange } from 'react-day-picker'
import { ko } from 'react-day-picker/locale'
import 'react-day-picker/style.css'
import { fetchDepartureRange, fetchSchools, type School } from '../api'

const AIRLINES = ['대한항공', '에어프레미아', '아시아나']
const NONSTOP_BUDGETS = [0, 100, 200, 300]
const MOVE_IN_TIMES = Array.from({ length: 13 }, (_, i) => `${String(8 + i).padStart(2, '0')}:00`)

// Dates as local calendar days; never via toISOString (that would shift by time zone).
const toIso = (d: Date) =>
  `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
const fromIso = (s: string) => {
  const [y, m, d] = s.split('-').map(Number)
  return new Date(y, m - 1, d)
}
const short = (d: Date) => `${d.getMonth() + 1}/${d.getDate()}(${'일월화수목금토'[d.getDay()]})`
const daysBetween = (a: Date, b: Date) => Math.round((b.getTime() - a.getTime()) / 86_400_000) + 1

export type TripFormValue = { display: string; payload: string }

const matches = (s: School, q: string) => {
  const query = q.trim().toLowerCase()
  if (!query) return true
  return [s.key, s.name, ...s.aliases].some((x) => x.toLowerCase().includes(query))
}

export function TripForm(props: { disabled: boolean; onSubmit: (v: TripFormValue) => void }) {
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
    const display = [
      school.key,
      `입주 ${short(moveIn)} ${moveInTime}`,
      `출발 ${short(range.from)}~${short(range.to)}`,
      `캐리어 ${bags}개`,
      airlines.length ? `선호: ${airlines.join(', ')}` : '선호 항공사 없음',
      budget ? `직항이면 +$${budget}까지` : '직항 추가 예산 없음',
    ].join(' · ')
    const payload =
      `[trip form] school=${school.key}; move_in_date=${toIso(moveIn)}; move_in_time=${moveInTime}; ` +
      `date_from=${toIso(range.from)}; date_to=${toIso(range.to)}; large_suitcases=${bags}; ` +
      `preferred_airlines=${airlines.join(',')}; direct_premium_usd=${budget}`
    props.onSubmit({ display, payload })
  }

  return (
    <div className="trip-form">
      <h1 className="headline">입주일만 알려주세요. 도착부터 입주까지 총비용으로 비교해 드릴게요.</h1>

      <fieldset className="card">
        <legend className="step">1 · 학교</legend>
        {schools.length === 0 && <p className="muted">학교 목록을 불러오는 중…</p>}
        <label className="visually-hidden" htmlFor="school-search">
          학교 검색
        </label>
        <input
          id="school-search"
          className="search"
          placeholder="학교 이름 검색 (예: UCLA, 버클리)"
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
        <p className="muted">한국 유학생이 많은 미국 학교 {schools.length}곳을 지원해요.</p>
      </fieldset>

      <fieldset className="card">
        <legend className="step">2 · 기숙사 입주일</legend>
        <DayPicker
          mode="single"
          locale={ko}
          selected={moveIn}
          onSelect={pickMoveIn}
          disabled={{ before: today }}
          defaultMonth={moveIn ?? today}
        />
        <label className="row">
          <span>입주 시작 시간</span>
          <select value={moveInTime} onChange={(e) => setMoveInTime(e.target.value)}>
            {MOVE_IN_TIMES.map((t) => (
              <option key={t}>{t}</option>
            ))}
          </select>
        </label>
      </fieldset>

      {moveIn && range?.from && (
        <fieldset className="card">
          <legend className="step">3 · 인천 출발 가능 날짜</legend>
          <p className="muted">
            입주일까지 {maxDays}일을 기본으로 잡았어요. 다른 날을 눌러 다시 고를 수 있어요 (최대 {maxDays}일).
          </p>
          <DayPicker
            key={toIso(moveIn)} // remount so the calendar opens on the new default range
            mode="range"
            locale={ko}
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
              {short(range.from)} ~ {short(range.to)} · {daysBetween(range.from, range.to)}일
            </p>
          )}
        </fieldset>
      )}

      <fieldset className="card">
        <legend className="step">4 · 짐과 선호</legend>
        <div className="row">
          <span>큰 캐리어</span>
          <span className="stepper">
            <button type="button" onClick={() => setBags((b) => Math.max(0, b - 1))} aria-label="캐리어 줄이기">
              −
            </button>
            <span aria-live="polite">{bags}개</span>
            <button type="button" onClick={() => setBags((b) => Math.min(6, b + 1))} aria-label="캐리어 늘리기">
              +
            </button>
          </span>
        </div>
        <div className="row wrap">
          <span>선호 항공사</span>
          <span className="chips">
            {AIRLINES.map((a) => (
              <button
                key={a}
                type="button"
                className={`chip ${airlines.includes(a) ? 'chip-on' : ''}`}
                aria-pressed={airlines.includes(a)}
                onClick={() => toggleAirline(a)}
              >
                {a}
              </button>
            ))}
          </span>
        </div>
        <div className="row wrap">
          <span>직항이면 총 얼마까지 더?</span>
          <span className="chips">
            {NONSTOP_BUDGETS.map((b) => (
              <button
                key={b}
                type="button"
                className={`chip ${budget === b ? 'chip-on' : ''}`}
                aria-pressed={budget === b}
                onClick={() => setBudget(b)}
              >
                {b === 0 ? '상관없음' : `+$${b}`}
              </button>
            ))}
          </span>
        </div>
      </fieldset>

      <button type="button" className="primary" disabled={!ready || props.disabled} onClick={submit}>
        항공편 찾기
      </button>
      <p className="muted">채팅으로 말해도 돼요. 예: "1월 18일 입주, 캐리어 2개"</p>
    </div>
  )
}
