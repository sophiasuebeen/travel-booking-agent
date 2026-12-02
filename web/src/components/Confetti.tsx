import { useMemo, type CSSProperties } from 'react'

// Token colors only (see tokens.css). Hidden entirely for prefers-reduced-motion (app.css).
const COLORS = [
  'var(--color-accent)',
  'var(--color-card-beige)',
  'var(--color-photo-placeholder-1)',
  'var(--color-photo-placeholder-2)',
  'var(--color-card-dark)',
]
const PIECES = 60

export function Confetti() {
  // Random once per burst, so pieces don't jump on re-render.
  const pieces = useMemo(
    () =>
      Array.from({ length: PIECES }, (_, i) => ({
        left: Math.random() * 100,
        delay: Math.random() * 0.4,
        drift: (Math.random() - 0.5) * 240,
        spin: 360 + Math.random() * 720,
        color: COLORS[i % COLORS.length],
        round: i % 3 === 0,
      })),
    [],
  )
  return (
    <div className="confetti" aria-hidden>
      {pieces.map((p, i) => (
        <span
          key={i}
          className={p.round ? 'confetti-piece confetti-round' : 'confetti-piece'}
          style={
            {
              left: `${p.left}%`,
              background: p.color,
              animationDelay: `${p.delay}s`,
              '--drift': `${p.drift}px`,
              '--spin': `${p.spin}deg`,
            } as CSSProperties
          }
        />
      ))}
    </div>
  )
}
