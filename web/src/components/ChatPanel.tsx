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
  const log = useRef<HTMLDivElement>(null)
  useEffect(() => {
    // Scroll only the chat log; scrollIntoView would also scroll the page past the route banner.
    const el = log.current
    if (el) el.scrollTo({ top: el.scrollHeight, behavior: 'smooth' })
  }, [props.messages, props.busy])

  return (
    <section className="chat" aria-label="Chat">
      <div className="chat-log" ref={log}>
        {props.messages.map((m, i) => (
          <div key={i} className={`bubble bubble-${m.role}`}>
            {m.text.split('\n').map(renderInline)}
          </div>
        ))}
        {props.busy && (
          <div className="bubble bubble-agent bubble-typing" role="status">
            <span className="visually-hidden">{t.thinking}</span>
            <span className="typing-dot" aria-hidden />
            <span className="typing-dot" aria-hidden />
            <span className="typing-dot" aria-hidden />
          </div>
        )}
      </div>
      <ChatInputPill disabled={props.busy} onSend={props.onSend} />
    </section>
  )
}
