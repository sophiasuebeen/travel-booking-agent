import { useCallback, useEffect, useState } from 'react'
import {
  AccessCodeError,
  addSavedPlanId,
  BusyError,
  confirmPlan,
  saveAccessCode,
  savedAccessCode,
  savedPlanIds,
  sendChat,
  type ChatResponse,
} from './api'
import { ChatPanel, type Message } from './components/ChatPanel'
import { Confetti } from './components/Confetti'
import { MyTrips } from './components/MyTrips'
import { FlightCard } from './components/FlightCard'
import { HotelCard, RideCard } from './components/HotelCard'
import { PlanTimeline } from './components/PlanTimeline'
import { TripForm, type TripFormValue } from './components/TripForm'
import { initialLang, LangContext, saveLang, STRINGS, useT, type Lang } from './i18n'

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
  // Home ("My trips") when this browser has confirmed trips, otherwise straight to planning.
  const [view, setView] = useState<'home' | 'plan'>(() => (savedPlanIds().length ? 'home' : 'plan'))
  const [celebrating, setCelebrating] = useState(false)
  const askForCode = useCallback(() => setNeedCode(true), [])

  // After a confirm: confetti, then home with a fresh conversation for the next plan.
  const onConfirmed = (planId: string) => {
    addSavedPlanId(planId)
    setCelebrating(true)
    window.setTimeout(() => {
      setCelebrating(false)
      setMessages([{ role: 'agent', text: t.greeting }])
      setSessionId(null)
      setLast(null)
      setView('home')
      window.scrollTo({ top: 0 })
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
    }
  }

  // The form is long; when the stage changes, bring the new cards into view.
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

  return (
    <LangContext.Provider value={lang}>
    <div className="page" lang={lang}>
      <header className="nav">
        <button type="button" className="wordmark" onClick={() => setView('home')}>
          arrival
        </button>
        <span className="muted">{t.tagline}</span>
        {view === 'plan' && (
          <button type="button" className="chip nav-trips" onClick={() => setView('home')}>
            {t.myTrips}
          </button>
        )}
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
      </header>
      {needCode && <AccessCodeForm onSubmit={submitCode} />}
      {view === 'home' ? (
        <main>
          <MyTrips accessCode={accessCode} onNeedCode={askForCode} onNewPlan={() => setView('plan')} />
        </main>
      ) : (
        <main className="layout">
          <ChatPanel messages={messages} busy={busy} onSend={(text) => send(text)} />
          <Results
            data={last}
            busy={busy}
            accessCode={accessCode}
            onNeedCode={askForCode}
            onConfirmed={onConfirmed}
            onPick={(n) => send(t.pickOption(n))}
            onTripForm={(v) => send(v.display, v.payload)}
          />
        </main>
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
  accessCode: string
  onNeedCode: () => void
  onConfirmed: (planId: string) => void
  onPick: (n: number) => void
  onTripForm: (v: TripFormValue) => void
}) {
  const t = useT()
  const d = props.data
  if (!d || d.stage === 'collecting') {
    return (
      <section className="results" aria-label="Trip details">
        <TripForm disabled={props.busy} onSubmit={props.onTripForm} />
      </section>
    )
  }
  if (d.stage === 'done' && d.plan) {
    return (
      <section className="results" aria-label="Results">
        <h2 className="section-title">{t.planTitle}</h2>
        <PlanTimeline plan={d.plan} />
        <ConfirmPlanButton
          planId={d.plan_id}
          accessCode={props.accessCode}
          onNeedCode={props.onNeedCode}
          onConfirmed={props.onConfirmed}
        />
      </section>
    )
  }
  if (d.stage === 'choosing_hotel') {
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
      <h2 className="section-title">{t.flightsTitle}</h2>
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
