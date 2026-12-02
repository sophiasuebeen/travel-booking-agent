import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react'
import {
  AccessCodeError,
  addSavedPlanId,
  AuthUnavailableError,
  BusyError,
  confirmPlan,
  fetchGoogleClientId,
  fetchMe,
  fetchMyPlans,
  fetchSchools,
  loginWithGoogle,
  logout,
  NotInvitedError,
  saveAccessCode,
  savedAccessCode,
  savedPlanIds,
  sendChat,
  type ChatResponse,
  type School,
  type User,
} from './api'
import { AccountMenu, AuthDialog, type AuthNotice } from './components/Account'
import { ChatPanel, type Message } from './components/ChatPanel'
import { Confetti } from './components/Confetti'
import { FlightCard } from './components/FlightCard'
import { forgetGoogleSelection } from './components/GoogleSignInButton'
import { HotelCard, RideCard } from './components/HotelCard'
import { Landing } from './components/Landing'
import { MyTrips } from './components/MyTrips'
import { PlanTimeline } from './components/PlanTimeline'
import { RouteBanner } from './components/RouteBanner'
import { TripForm, type TripFormValue } from './components/TripForm'
import { initialLang, LangContext, saveLang, STRINGS, useT, type Lang } from './i18n'
import { draftFromTrip, emptyDraft, type TripDraft } from './trip'

type View = 'landing' | 'plan' | 'trips'

// A message that couldn't be sent yet (401): resent after sign-in or an access code.
type Pending = { display: string; payload: string }

export default function App() {
  const [lang, setLang] = useState<Lang>(initialLang)
  const t = STRINGS[lang]
  const [messages, setMessages] = useState<Message[]>(() => [{ role: 'agent', text: STRINGS[initialLang()].greeting }])
  const [sessionId, setSessionId] = useState<string | null>(null)
  const [last, setLast] = useState<ChatResponse | null>(null)
  const [busy, setBusy] = useState(false)
  const [accessCode, setAccessCode] = useState(savedAccessCode)
  const [pending, setPending] = useState<Pending | null>(null)
  // "My trips" first when this browser has confirmed trips, otherwise the landing page.
  const [view, setView] = useState<View>(() => (savedPlanIds().length ? 'trips' : 'landing'))
  const [hasTrips, setHasTrips] = useState(() => savedPlanIds().length > 0)
  const [celebrating, setCelebrating] = useState(false)

  // Google login. `user` is undefined until GET /api/auth/me answers, then the account or null.
  // The session itself is an HttpOnly cookie; nothing about it is kept in this app.
  const [user, setUser] = useState<User | null | undefined>(undefined)
  const [clientId, setClientId] = useState<string | null | undefined>(undefined)
  const [authNotice, setAuthNotice] = useState<AuthNotice | null>(null) // the sign-in dialog is open
  const [authDown, setAuthDown] = useState(false) // the session check itself failed (503)
  const [signingIn, setSigningIn] = useState(false)
  const askToSignIn = useCallback(() => setAuthNotice('required'), [])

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

  // Restore the session on start, and learn whether Google login is configured.
  useEffect(() => {
    fetchMe()
      .then(setUser)
      .catch(() => {
        setUser(null)
        setAuthDown(true)
      })
    fetchGoogleClientId()
      .then(setClientId)
      .catch(() => setClientId(null))
  }, [])

  // "My trips" in the nav: the account's trips when signed in, otherwise this browser's.
  useEffect(() => {
    if (user === undefined) return
    if (user === null) {
      setHasTrips(savedPlanIds().length > 0)
      return
    }
    let cancelled = false
    fetchMyPlans()
      .then((plans) => !cancelled && setHasTrips(plans.length > 0))
      .catch(() => !cancelled && setHasTrips(false))
    return () => {
      cancelled = true
    }
  }, [user])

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

  // Signing in, out or as someone else starts over: the conversation and the plan on screen
  // belong to the previous account (or to nobody), and the server won't share them across.
  const applyAccount = (next: User | null) => {
    if ((next?.id ?? null) !== (user?.id ?? null)) resetPlanning()
    setUser(next)
    setAuthDown(false)
  }
  const applyAccountRef = useRef(applyAccount)
  useEffect(() => {
    applyAccountRef.current = applyAccount
  })
  const expireSession = useCallback(() => {
    applyAccountRef.current(null)
    setAuthNotice('expired')
  }, [])

  const openSignIn = () => setAuthNotice(authDown ? 'unavailable' : 'signIn')

  const onGoogleCredential = async (credential: string) => {
    setSigningIn(true)
    try {
      const next = await loginWithGoogle(credential)
      const retry = pending
      const fresh = next.id !== user?.id
      setPending(null)
      setAuthNotice(null)
      applyAccount(next)
      // A message stopped by the 401: send it again in the new account's conversation.
      if (retry) send(retry.display, retry.payload, accessCode, { fresh })
    } catch (e) {
      setAuthNotice(e instanceof NotInvitedError ? 'notInvited' : e instanceof AuthUnavailableError ? 'unavailable' : 'failed')
    } finally {
      setSigningIn(false)
    }
  }

  const signOut = async () => {
    try {
      await logout()
    } catch {
      setAuthNotice('unavailable') // still signed in on the server: keep showing the account
      return
    }
    forgetGoogleSelection()
    applyAccount(null)
  }

  // After a confirm: confetti, then "My trips" with a fresh conversation for the next plan.
  const onConfirmed = (planId: string) => {
    if (!user) addSavedPlanId(planId) // signed in: the server lists it under the account
    setHasTrips(true)
    setCelebrating(true)
    window.setTimeout(() => {
      setCelebrating(false)
      resetPlanning()
      goTo('trips')
    }, 1800)
  }

  // `display` goes in the chat bubble; `payload` is what the agent receives (the form sends a
  // structured line, but the user sees a readable summary). `retry` resends a message stopped
  // by a 401: its bubble is already there, unless the sign-in started a fresh conversation.
  const send = async (display: string, payload = display, code = accessCode, retry?: { fresh: boolean }) => {
    if (!retry || retry.fresh) setMessages((m) => [...m, { role: 'user', text: display }])
    setBusy(true)
    try {
      const res = await sendChat(payload, retry?.fresh ? null : sessionId, code, lang)
      setSessionId(res.session_id)
      setLast(res)
      setPending(null)
      setEditing(false)
      setBrowsingFlights(false)
      setMessages((m) => [...m, { role: 'agent', text: res.reply || t.noReply }])
    } catch (e) {
      if (e instanceof AccessCodeError) {
        setPending({ display, payload })
        setAuthNotice('required')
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
    setAuthNotice(null)
    setPending(null)
    if (pending) send(pending.display, pending.payload, code, { fresh: false })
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
            <div className="nav-actions">
              <AccountMenu user={user} onSignIn={openSignIn} onSignOut={signOut} />
              {langSwitch}
            </div>
          </header>
        )}
        {authNotice && (
          <AuthDialog
            notice={authNotice}
            clientId={clientId}
            busy={signingIn}
            onCredential={onGoogleCredential}
            onAccessCode={submitCode}
            onClose={() => setAuthNotice(null)}
          />
        )}
        {view === 'landing' && (
          <Landing
            nav={
              <>
                <AccountMenu user={user} onSignIn={openSignIn} onSignOut={signOut} onDark />
                {langSwitch}
              </>
            }
            hasTrips={hasTrips}
            onStart={startPlanning}
            onMyTrips={() => goTo('trips')}
          />
        )}
        {view === 'trips' && (
          <main>
            <MyTrips
              user={user}
              accessCode={accessCode}
              onNeedCode={askToSignIn}
              onSessionExpired={expireSession}
              onSignIn={openSignIn}
              onNewPlan={() => goTo('plan')}
            />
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
                onNeedCode={askToSignIn}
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
