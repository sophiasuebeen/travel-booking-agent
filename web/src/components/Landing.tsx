import { useState, type ReactNode } from 'react'
import { useT } from '../i18n'
import airportWindow from '../assets/photos/airport-window.jpg'
import blueHour from '../assets/photos/nyc-blue-hour.jpg'
import { HeroPhotos } from './HeroPhotos'
import { RoutePin } from './RoutePin'

// Text with \n line breaks.
const Lines = (props: { text: string }) => (
  <>
    {props.text.split('\n').map((line, i) => (
      <span key={i} className="block">
        {line}
      </span>
    ))}
  </>
)

// Landing (Desktop B): photo hero with the route line, an asymmetric grid of text and cards, chat CTA.
// Photos: Unsplash (see assets/photos/CREDITS.md). Text on photos sits on a dark overlay.
export function Landing(props: {
  nav: ReactNode // language switch etc., rendered on the hero
  hasTrips: boolean
  onStart: (message?: string) => void
  onMyTrips: () => void
}) {
  const t = useT()
  const [message, setMessage] = useState('')

  return (
    <div className="landing">
      <header className="hero">
        <HeroPhotos />
        <div className="photo-dim photo-dim-left" />
        <div className="photo-dim photo-dim-nav" />
        <svg viewBox="0 0 1400 720" preserveAspectRatio="xMidYMid slice" aria-hidden className="hero-art">
          <path
            d="M-40 527 C 140 477, 260 617, 430 592 C 590 569, 640 380, 720 300 C 790 230, 930 170, 930 265 C 930 360, 790 365, 805 285 C 820 205, 980 330, 1120 285 C 1240 245, 1320 185, 1460 140"
            className="route-hero"
          />
          <RoutePin x={430} y={592} icon="plane" lit />
          <RoutePin x={930} y={262} icon="bed" lit={false} />
          <RoutePin x={1122} y={284} icon="home" lit={false} />
        </svg>

        <nav className="hero-nav">
          <div className="hero-links">
            <a href="#about">{t.navAbout}</a>
            <button type="button" className="link-button" onClick={() => props.onStart()}>
              {t.navNewPlan}
            </button>
            {props.hasTrips && (
              <button type="button" className="link-button" onClick={props.onMyTrips}>
                {t.myTrips}
              </button>
            )}
          </div>
          <span className="hero-wordmark">arrival</span>
          <div className="hero-actions">
            {props.nav}
            <button type="button" className="outline-pill" onClick={() => props.onStart()}>
              {t.planCta}
            </button>
          </div>
        </nav>

        <div className="hero-copy">
          <p className="eyebrow">{t.heroEyebrow}</p>
          <h1 className="hero-title">
            <Lines text={t.heroTitle} />
          </h1>
          <p className="hero-body">
            <Lines text={t.heroBody} />
          </p>
          <button type="button" className="hero-start" onClick={() => props.onStart()}>
            {t.start}
          </button>
        </div>
      </header>

      {/* Asymmetric grid: one tall photo anchors the left, text and smaller cards step down on the right. */}
      <section id="about" className="bento">
        <div className="bento-head">
          <p className="editorial-note">
            <Lines text={t.editorialNote} />
          </p>
          <h2 className="editorial-title">
            <Lines text={t.editorialTitle} />
          </h2>
        </div>

        <div className="feature feature-photo bento-anchor">
          <img src={blueHour} alt="" className="photo" />
          <div className="photo-dim photo-dim-top" />
          <p className="feature-title">
            <Lines text={t.cardFirstDay} />
          </p>
          <svg viewBox="0 0 530 690" preserveAspectRatio="xMidYMid slice" aria-hidden className="feature-art">
            {/* The route ends at the home pin: the dorm is the destination. */}
            <path d="M40 720 C 60 600, 160 520, 260 540 C 340 556, 360 500, 390 470" className="route-card" />
            <RoutePin x={390} y={470} icon="home" lit size={24} />
          </svg>
        </div>

        <div className="feature feature-gray bento-cost">
          <p className="feature-title">
            <Lines text={t.cardTotal} />
          </p>
          <div className="stat-tile">
            <span className="muted">{t.cardTotalExample}</span>
            <span className="stat-number">$1,490</span>
            <span className="muted">{t.cardTotalBreakdown}</span>
          </div>
        </div>

        <p className="editorial-body bento-body">{t.editorialBody}</p>

        <div className="feature feature-beige bento-bags">
          <svg width="20" height="24" viewBox="0 0 20 24" aria-hidden className="suitcase">
            <rect x="3" y="6" width="14" height="15" rx="3" />
            <path d="M7 6V3h6v3M7 21v2M13 21v2" />
          </svg>
          <p className="feature-small">
            <Lines text={t.cardBags} />
          </p>
        </div>

        <div className="feature feature-dark bento-school">
          <p className="feature-title">
            <Lines text={t.cardSchool} />
          </p>
          <svg width="260" height="170" viewBox="0 0 260 170" aria-hidden className="feature-map">
            <path d="M-10 120 L60 92 L130 110 L200 70 L270 84" />
            <path d="M30 170 L60 92 L80 30" />
            <path d="M130 110 L150 170 M130 110 L118 20 M200 70 L230 170" />
            <path d="M-10 150 L90 140 L170 150 L270 130" />
            <circle cx="60" cy="92" r="11" className="map-dot" />
            <circle cx="60" cy="92" r="4" className="map-dot-center" />
            <circle cx="200" cy="70" r="9" className="map-clock" />
            <path d="M200 64v6l4 3" className="map-clock" />
          </svg>
        </div>

        <div className="feature feature-photo-light bento-airport">
          <img src={airportWindow} alt="" className="photo photo-mirror" />
          <svg viewBox="0 0 240 270" preserveAspectRatio="xMidYMid slice" aria-hidden className="feature-art">
            <path d="M150 -10 C 250 60, 200 140, 130 150 C 60 160, 40 220, 90 290" className="route-card" />
            {/* Where the two curves meet, so the pin sits on the line and stays clear of narrow crops. */}
            <RoutePin x={130} y={150} icon="bed" lit size={20} />
          </svg>
        </div>
      </section>

      <section className="cta">
        <h2 className="cta-title">
          <Lines text={t.ctaTitle} />
        </h2>
        <form
          className="cta-form"
          onSubmit={(e) => {
            e.preventDefault()
            props.onStart(message.trim() || undefined)
          }}
        >
          <label htmlFor="cta-input" className="visually-hidden">
            {t.ctaLabel}
          </label>
          <input
            id="cta-input"
            value={message}
            onChange={(e) => setMessage(e.target.value)}
            placeholder={t.ctaPlaceholder}
          />
          <button type="submit">{t.planCta}</button>
        </form>
      </section>
    </div>
  )
}
