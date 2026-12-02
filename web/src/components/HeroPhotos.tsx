import { useEffect, useState } from 'react'
import campusLawn from '../assets/photos/campus-lawn.jpg'
import street from '../assets/photos/ny-street.jpg'
import terminal from '../assets/photos/airport-terminal.jpg'
import wing from '../assets/photos/plane-wing.jpg'

// The trip in four photos: city, in the air, the terminal, campus. Unsplash, see CREDITS.md.
const PHOTOS = [street, wing, terminal, campusLawn]
const INTERVAL_MS = 10_000

// Landing hero background: cross-fades to the next photo every 10 seconds.
// Still for prefers-reduced-motion. A photo is only loaded just before it is shown.
export function HeroPhotos() {
  const [index, setIndex] = useState(0)
  const [mounted, setMounted] = useState(2) // current photo + the next one, preloaded

  useEffect(() => {
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return
    const timer = window.setInterval(() => {
      if (document.hidden) return
      setIndex((i) => {
        const next = (i + 1) % PHOTOS.length
        setMounted((m) => Math.min(PHOTOS.length, Math.max(m, next + 2)))
        return next
      })
    }, INTERVAL_MS)
    return () => window.clearInterval(timer)
  }, [])

  return (
    <>
      {PHOTOS.slice(0, mounted).map((src, i) => (
        <img key={src} src={src} alt="" className={i === index ? 'photo hero-slide hero-slide-on' : 'photo hero-slide'} />
      ))}
    </>
  )
}
