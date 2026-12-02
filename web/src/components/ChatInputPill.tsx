import { useState } from 'react'
import { useT } from '../i18n'

export function ChatInputPill(props: { disabled: boolean; onSend: (text: string) => void }) {
  const t = useT()
  const [text, setText] = useState('')

  const submit = (e: React.FormEvent) => {
    e.preventDefault()
    const value = text.trim()
    if (!value || props.disabled) return
    props.onSend(value)
    setText('')
  }

  return (
    <form className="input-pill" onSubmit={submit}>
      <label className="visually-hidden" htmlFor="chat-input">
        {t.message}
      </label>
      <input
        id="chat-input"
        value={text}
        onChange={(e) => setText(e.target.value)}
        placeholder={t.chatPlaceholder}
        autoComplete="off"
      />
      <button type="submit" disabled={props.disabled || !text.trim()}>
        {t.send}
      </button>
    </form>
  )
}
