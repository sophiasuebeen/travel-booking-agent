import { useEffect, useRef } from 'react'
import { useT } from '../i18n'
import { ChatInputPill } from './ChatInputPill'

export type Message = { role: 'user' | 'agent'; text: string }

// Just enough markdown for the agent's replies: **bold** and [links](url).
function renderInline(line: string, key: number) {
  const parts = line.split(/(\*\*[^*]+\*\*|\[[^\]]+\]\([^)]+\))/g)
  return (
    <span key={key}>
      {parts.map((part, i) => {
        const bold = part.match(/^\*\*(.+)\*\*$/)
        if (bold) return <strong key={i}>{bold[1]}</strong>
        const link = part.match(/^\[(.+)\]\((.+)\)$/)
        if (link)
          return (
            <a key={i} href={link[2]} target="_blank" rel="noreferrer">
              {link[1]}
            </a>
          )
        return part
      })}
      {'\n'}
    </span>
  )
}

export function ChatPanel(props: {
  messages: Message[]
  busy: boolean
  onSend: (text: string) => void
}) {
  const t = useT()
  const bottom = useRef<HTMLDivElement>(null)
  useEffect(() => {
    // Braces matter: newer browsers return a Promise from scrollIntoView, and React
    // would treat a returned value as a cleanup function.
    bottom.current?.scrollIntoView({ behavior: 'smooth' })
  }, [props.messages, props.busy])

  return (
    <section className="chat" aria-label="Chat">
      <div className="chat-log">
        {props.messages.map((m, i) => (
          <div key={i} className={`bubble bubble-${m.role}`}>
            {m.text.split('\n').map(renderInline)}
          </div>
        ))}
        {props.busy && <div className="bubble bubble-agent bubble-typing">{t.thinking}</div>}
        <div ref={bottom} />
      </div>
      <ChatInputPill disabled={props.busy} onSend={props.onSend} />
    </section>
  )
}
