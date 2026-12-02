import { useState } from 'react'

export function ChatInputPill(props: { disabled: boolean; onSend: (text: string) => void }) {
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
        메시지
      </label>
      <input
        id="chat-input"
        value={text}
        onChange={(e) => setText(e.target.value)}
        placeholder="예: 1월 15~16일 인천 출발, NYU move-in 1월 18일 10시"
        autoComplete="off"
      />
      <button type="submit" disabled={props.disabled || !text.trim()}>
        보내기
      </button>
    </form>
  )
}
