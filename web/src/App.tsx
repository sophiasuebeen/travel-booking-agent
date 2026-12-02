import { useState } from 'react'
import { sendChat, type ChatResponse } from './api'
import { ChatPanel, type Message } from './components/ChatPanel'
import { FlightCard } from './components/FlightCard'
import { HotelCard, RideCard } from './components/HotelCard'
import { PlanTimeline } from './components/PlanTimeline'

const GREETING: Message = {
  role: 'agent',
  text:
    '안녕하세요! 학교 입주일에 맞춰 뉴욕 도착 일정을 짜 드릴게요.\n' +
    '인천에서 출발 가능한 날짜, 기숙사 입주 날짜·시간, 큰 캐리어 개수를 알려주세요.',
}

export default function App() {
  const [messages, setMessages] = useState<Message[]>([GREETING])
  const [sessionId, setSessionId] = useState<string | null>(null)
  const [last, setLast] = useState<ChatResponse | null>(null)
  const [busy, setBusy] = useState(false)

  const send = async (text: string) => {
    setMessages((m) => [...m, { role: 'user', text }])
    setBusy(true)
    try {
      const res = await sendChat(text, sessionId)
      setSessionId(res.session_id)
      setLast(res)
      setMessages((m) => [...m, { role: 'agent', text: res.reply || '(응답 없음)' }])
    } catch {
      setMessages((m) => [...m, { role: 'agent', text: '문제가 생겼어요. 잠시 후 다시 시도해 주세요.' }])
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="page">
      <header className="nav">
        <span className="wordmark">arrival</span>
        <span className="muted">유학생 입국 일정 플래너 · ICN → NYC</span>
      </header>
      <main className="layout">
        <ChatPanel messages={messages} busy={busy} onSend={send} />
        <Results data={last} busy={busy} onPick={(n) => send(`${n}번으로 할게요`)} />
      </main>
    </div>
  )
}

function Results(props: { data: ChatResponse | null; busy: boolean; onPick: (n: number) => void }) {
  const d = props.data
  if (!d || d.stage === 'collecting') {
    return (
      <section className="results empty" aria-label="Results">
        <h1 className="headline">항공권 가격이 아니라 도착부터 입주까지의 총비용으로 비교해요.</h1>
        <p className="muted">항공권 + 입주 전 호텔 + 공항 이동을 합쳐서, 학교 일정에 맞는 플랜을 찾아요.</p>
      </section>
    )
  }
  if (d.stage === 'done' && d.plan) {
    return (
      <section className="results" aria-label="Results">
        <h2 className="section-title">도착 플랜</h2>
        <PlanTimeline plan={d.plan} />
      </section>
    )
  }
  if (d.stage === 'choosing_hotel') {
    return (
      <section className="results" aria-label="Results">
        <h2 className="section-title">입주 전 호텔</h2>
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
      <h2 className="section-title">항공편 후보</h2>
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
