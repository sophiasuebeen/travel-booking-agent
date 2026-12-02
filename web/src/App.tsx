import { useCallback, useEffect, useState, type ReactNode } from 'react'
import {
  AccessCodeError,
  addSavedPlanId,
  BusyError,
  confirmPlan,
  fetchSchools,
  saveAccessCode,
  savedAccessCode,
  savedPlanIds,
  sendChat,
  type ChatResponse,
  type School,
} from './api'
import { ChatPanel, type Message } from './components/ChatPanel'
import { Confetti } from './components/Confetti'
import { FlightCard } from './components/FlightCard'
import { HotelCard, RideCard } from './components/HotelCard'
import { Landing } from './components/Landing'
import { MyTrips } from './components/MyTrips'
import { PlanTimeline } from './components/PlanTimeline'
import { RouteBanner } from './components/RouteBanner'
import { TripForm, type TripFormValue } from './components/TripForm'
import { initialLang, LangContext, saveLang, STRINGS, useT, type Lang } from './i18n'
import { draftFromTrip, emptyDraft, type TripDraft } from './trip'

type View = 'landing' | 'plan' | 'trips'

export default function App() {
  const [lang, setLang] = useState<Lang>(initialLang)
  const t = STRINGS[lang]
  const [messages, setMessages] = useState<Message[]>(() => [{ role: 'agent', text: STRINGS[initialLang()].greeting }])
  const [sessionId, setSessionId] = useState<string | null>(null)
  const [last, setLast] = useState<ChatResponse | null>(null)
  const [busy, setBusy] = useState(false)
  const [accessCode, setAccessCode] = useState(savedAccessCode)
  const [needCode, setNeedCode] = useState(false)
  const [pending, setPending] = useState<string | null>(null)
  // "My trips" first when this browser has confirmed trips, otherwise the landing page.
  const [view, setView] = useState<View>(() => (savedPlanIds().length ? 'trips' : 'landing'))
  const [hasTrips, setHasTrips] = useState(() => savedPlanIds().length > 0)
  const [celebrating, setCelebrating] = useState(false)
  const askForCode = useCallback(() => setNeedCode(true), [])

  // The trip form lives here so the route banner can show it and its chips can reopen a question.
  const [schools, setSchools] = useState<School[]>([])
  const [draft, setDraft] = useState<TripDraft>(emptyDraft)
  const [formStep, setFormStep] = useState(0)
  const [editing, setEditing] = useState(false) // form reopened after flights were found
  const [searching, setSearching] = useState(false) // form sent, waiting for flights
  const [browsingFlights, setBrowsingFlights] = useState(false) // "other flights" from the plan

  useEffect(() => {
    fetchSchools()
      .then(setSchools)
      .catch(() => setSchools([]))
  }, [])

  // Keep the draft in step with what the agent saved (also covers trips typed in chat).
  const savedTrip = last?.trip
  useEffect(() => {
    if (savedTrip && schools.length) setDraft(draftFromTrip(savedTrip, schools))
  }, [savedTrip, schools])

  const goTo = (next: View) => {
    setView(next)
    window.scrollTo({ top: 0 })
  }

  const resetPlanning = () => {
    setMessages([{ role: 'agent', text: t.greeting }])
    setSessionId(null)
    setLast(null)
    setDraft(emptyDraft())
    setFormStep(0)
    setEditing(false)
    setBrowsingFlights(false)
  }

  // After a confirm: confetti, then "My trips" with a fresh conversation for the next plan.
  const onConfirmed = (planId: string) => {
    addSavedPlanId(planId)
    setHasTrips(true)
    setCelebrating(true)
    window.setTimeout(() => {
      setCelebrating(false)
      resetPlanning()
      goTo('trips')
    }, 1800)
  }

  // `display` goes in the chat bubble; `payload` is what the agent receives (the form sends a
  // structured line, but the user sees a readable summary).
  const send = async (display: string, payload = display, code = accessCode) => {
    if (!pending) setMessages((m) => [...m, { role: 'user', text: display }])
    setBusy(true)
    try {
      const res = await sendChat(payload, sessionId, code, lang)
      setSessionId(res.session_id)
      setLast(res)
      setPending(null)
      setEditing(false)
      setBrowsingFlights(false)
      setMessages((m) => [...m, { role: 'agent', text: res.reply || t.noReply }])
    } catch (e) {
      if (e instanceof AccessCodeError) {
        setPending(payload)
        setNeedCode(true)
      } else if (e instanceof BusyError) {
        setMessages((m) => [...m, { role: 'agent', text: t.busy }])
      } else {
        setMessages((m) => [...m, { role: 'agent', text: t.error }])
      }
    } finally {
      setBusy(false)
      setSearching(false)
    }
  }

  // When the stage changes, bring the new cards into view.
  const stage = last?.stage
  useEffect(() => {
    if (stage) window.scrollTo({ top: 0, behavior: 'smooth' })
  }, [stage])

  const switchLang = (next: Lang) => {
    setLang(next)
    saveLang(next)
    // Before the conversation starts, show the greeting in the new language.
    setMessages((m) => (m.length === 1 && m[0].role === 'agent' ? [{ role: 'agent', text: STRINGS[next].greeting }] : m))
  }

  const submitCode = (code: string) => {
    saveAccessCode(code)
    setAccessCode(code)
    setNeedCode(false)
    if (pending) send(pending, pending, code)
  }

  const startPlanning = (message?: string) => {
    goTo('plan')
    if (message) send(message)
  }

  const editStep = (step: number) => {
    setFormStep(step)
    if (stage && stage !== 'collecting') setEditing(true)
  }

  const langSwitch = (
    <span className="lang-switch" role="group" aria-label="Language">
      {(['ko', 'en'] as const).map((l) => (
        <button
          key={l}
          type="button"
          className={`chip ${lang === l ? 'chip-on' : ''}`}
          aria-pressed={lang === l}
          onClick={() => switchLang(l)}
        >
          {l === 'ko' ? '한국어' : 'English'}
        </button>
      ))}
    </span>
  )

  const tabs: { view: View; label: string }[] = [
    { view: 'landing', label: t.navHome },
    { view: 'plan', label: t.navNewPlan },
    { view: 'trips', label: t.myTrips },
  ]

  return (
    <LangContext.Provider value={lang}>
      <div className={view === 'landing' ? 'page page-landing' : 'page'} lang={lang}>
        {view !== 'landing' && (
          <header className="nav">
            <nav className="nav-tabs" aria-label="Main">
              {tabs.map((tab) => (
                <button
                  key={tab.view}
                  type="button"
                  className={view === tab.view ? 'nav-tab nav-tab-on' : 'nav-tab'}
                  aria-current={view === tab.view ? 'page' : undefined}
                  onClick={() => goTo(tab.view)}
                >
                  {tab.label}
                </button>
              ))}
            </nav>
            <button type="button" className="wordmark" onClick={() => goTo('landing')}>
              arrival
            </button>
            {langSwitch}
          </header>
        )}
        {needCode && <AccessCodeForm onSubmit={submitCode} />}
        {view === 'landing' && (
          <Landing nav={langSwitch} hasTrips={hasTrips} onStart={startPlanning} onMyTrips={() => goTo('trips')} />
        )}
        {view === 'trips' && (
          <main>
            <MyTrips accessCode={accessCode} onNeedCode={askForCode} onNewPlan={() => goTo('plan')} />
          </main>
        )}
        {view === 'plan' && (
          <>
            <RouteBanner stage={stage ?? 'collecting'} draft={draft} formStep={formStep} onEdit={editStep} />
            <main className="layout">
              <ChatPanel messages={messages} busy={busy} onSend={(text) => send(text)} />
              <Results
                data={last}
                busy={busy}
                searching={searching}
                editing={editing}
                browsingFlights={browsingFlights}
                accessCode={accessCode}
                onNeedCode={askForCode}
                onConfirmed={onConfirmed}
                onPick={(n) => send(t.pickOption(n))}
                onOtherFlights={() => setBrowsingFlights(true)}
                onBackToPlan={() => setBrowsingFlights(false)}
                form={
                  <TripForm
                    draft={draft}
                    setDraft={setDraft}
                    step={formStep}
                    setStep={setFormStep}
                    schools={schools}
                    disabled={busy}
                    onCancel={editing ? () => setEditing(false) : undefined}
                    onSubmit={(v: TripFormValue) => {
                      setSearching(true)
                      send(v.display, v.payload)
                    }}
                  />
                }
              />
            </main>
          </>
        )}
        {celebrating && (
          <>
            <Confetti />
            <div className="toast" role="status">
              {t.savedToast}
            </div>
          </>
        )}
      </div>
    </LangContext.Provider>
  )
}

function Results(props: {
  data: ChatResponse | null
  busy: boolean
  searching: boolean
  editing: boolean
  browsingFlights: boolean
  accessCode: string
  form: ReactNode
  onNeedCode: () => void
  onConfirmed: (planId: string) => void
  onPick: (n: number) => void
  onOtherFlights: () => void
  onBackToPlan: () => void
}) {
  const t = useT()
  const d = props.data
  if (props.searching) {
    return (
      <section className="results" aria-label="Results" aria-busy>
        <h2 className="question">
          {t.searchingTitle.split('\n').map((line) => (
            <span key={line} className="block">
              {line}
            </span>
          ))}
        </h2>
        <div className="skeleton skeleton-big" />
        <div className="skeleton-row">
          <div className="skeleton" />
          <div className="skeleton" />
        </div>
      </section>
    )
  }
  if (!d || d.stage === 'collecting' || props.editing) {
    return (
      <section className="results" aria-label="Trip details">
        {props.form}
      </section>
    )
  }
  if (d.stage === 'done' && d.plan && !props.browsingFlights) {
    return (
      <section className="results" aria-label="Results">
        <h2 className="section-title">{t.planTitle}</h2>
        <PlanTimeline plan={d.plan} />
        <div className="plan-actions">
          {d.flight_options.length > 0 && (
            <button type="button" className="text-button" disabled={props.busy} onClick={props.onOtherFlights}>
              {t.otherFlights}
            </button>
          )}
        </div>
        <ConfirmPlanButton
          planId={d.plan_id}
          accessCode={props.accessCode}
          onNeedCode={props.onNeedCode}
          onConfirmed={props.onConfirmed}
        />
      </section>
    )
  }
  if (d.stage === 'choosing_hotel' && !props.browsingFlights) {
    return (
      <section className="results" aria-label="Results">
        <h2 className="section-title">{t.hotelsTitle}</h2>
        <div className="cards">
          {d.hotel_options.map((h, i) => (
            <HotelCard key={h.name} hotel={h} number={i + 1} onPick={() => !props.busy && props.onPick(i + 1)} />
          ))}
        </div>
        {d.ride && <RideCard ride={d.ride} />}
      </section>
    )
  }
  return (
    <section className="results" aria-label="Results">
      <div className="results-head">
        <h2 className="section-title">{t.flightsTitle}</h2>
        {props.browsingFlights && (
          <button type="button" className="text-button" onClick={props.onBackToPlan}>
            {t.backToPlan}
          </button>
        )}
      </div>
      <div className="cards">
        {d.flight_options.map((o, i) => (
          <FlightCard
            key={`${o.flight.flight_number}-${o.flight.departs_at}`}
            option={o}
            number={i + 1}
            onPick={() => !props.busy && props.onPick(i + 1)}
          />
        ))}
      </div>
    </section>
  )
}

function ConfirmPlanButton(props: {
  planId: string | null
  accessCode: string
  onNeedCode: () => void
  onConfirmed: (planId: string) => void
}) {
  const t = useT()
  const [state, setState] = useState<'idle' | 'saving' | 'saved' | 'failed'>('idle')
  const { planId } = props
  if (!planId) return <p className="reason">{t.planNotSaved}</p>

  const confirm = async () => {
    setState('saving')
    try {
      await confirmPlan(planId, props.accessCode)
      setState('saved')
      props.onConfirmed(planId)
    } catch (e) {
      setState('failed')
      if (e instanceof AccessCodeError) props.onNeedCode()
    }
  }

  return (
    <div className="confirm-plan">
      <button type="button" className="primary" disabled={state === 'saving' || state === 'saved'} onClick={confirm}>
        {state === 'saving' ? t.confirming : t.confirmPlan}
      </button>
      {state === 'failed' && (
        <p className="reason" role="alert">
          {t.confirmFailed}
        </p>
      )}
    </div>
  )
}

function AccessCodeForm(props: { onSubmit: (code: string) => void }) {
  const t = useT()
  const [code, setCode] = useState('')
  return (
    <form
      className="card card-beige access-code"
      onSubmit={(e) => {
        e.preventDefault()
        if (code.trim()) props.onSubmit(code.trim())
      }}
    >
      <label htmlFor="access-code" className="airline">
        {t.accessCode}
      </label>
      <div className="input-pill">
        <input id="access-code" value={code} onChange={(e) => setCode(e.target.value)} autoComplete="off" />
        <button type="submit">{t.confirm}</button>
      </div>
    </form>
  )
}
