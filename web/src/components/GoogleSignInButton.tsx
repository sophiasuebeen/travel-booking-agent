import { useEffect, useRef, useState } from 'react'
import { useLang } from '../i18n'

// The parts of Google Identity Services (GIS) we use: the callback flow with Google's own
// button. The callback receives an ID token ("credential") that the backend verifies.
type CredentialResponse = { credential?: string }
type GoogleId = {
  initialize(options: {
    client_id: string
    callback: (response: CredentialResponse) => void
    ux_mode?: 'popup'
    auto_select?: boolean
    cancel_on_tap_outside?: boolean
  }): void
  renderButton(
    parent: HTMLElement,
    options: {
      type?: 'standard'
      theme?: 'outline' | 'filled_black'
      size?: 'large'
      text?: 'continue_with'
      shape?: 'pill'
      logo_alignment?: 'left'
      width?: number
      locale?: string
    },
  ): void
  disableAutoSelect(): void
}

declare global {
  interface Window {
    google?: { accounts: { id: GoogleId } }
  }
}

const GIS_SRC = 'https://accounts.google.com/gsi/client'
let gisScript: Promise<GoogleId> | null = null

// Load the GIS script once per page.
function loadGis(): Promise<GoogleId> {
  if (window.google?.accounts?.id) return Promise.resolve(window.google.accounts.id)
  gisScript ??= new Promise<GoogleId>((resolve, reject) => {
    const script = document.createElement('script')
    script.src = GIS_SRC
    script.async = true
    script.onload = () => (window.google?.accounts?.id ? resolve(window.google.accounts.id) : reject(new Error('GIS missing')))
    script.onerror = () => {
      gisScript = null // allow a retry on the next render
      reject(new Error('GIS failed to load'))
    }
    document.head.appendChild(script)
  })
  return gisScript
}

// After logout, stop Google from signing the same account straight back in.
export function forgetGoogleSelection() {
  window.google?.accounts?.id?.disableAutoSelect()
}

// Google's "Continue with Google" button. Branding rules ask for Google's rendered button,
// so we size and shape it to sit with our pills instead of drawing our own.
export function GoogleSignInButton(props: {
  clientId: string
  onCredential: (credential: string) => void
  onLoadError: () => void
}) {
  const lang = useLang()
  const holder = useRef<HTMLDivElement>(null)
  const callbacks = useRef(props)
  const [ready, setReady] = useState(false)

  useEffect(() => {
    callbacks.current = props
  })

  useEffect(() => {
    let cancelled = false
    loadGis()
      .then((gis) => {
        if (cancelled || !holder.current) return
        gis.initialize({
          client_id: props.clientId,
          callback: (r) => r.credential && callbacks.current.onCredential(r.credential),
          ux_mode: 'popup',
          auto_select: false,
          cancel_on_tap_outside: true,
        })
        holder.current.replaceChildren()
        gis.renderButton(holder.current, {
          type: 'standard',
          theme: 'outline',
          size: 'large',
          text: 'continue_with',
          shape: 'pill',
          logo_alignment: 'left',
          width: 300,
          locale: lang,
        })
        setReady(true)
      })
      .catch(() => !cancelled && callbacks.current.onLoadError())
    return () => {
      cancelled = true
    }
  }, [props.clientId, lang])

  return <div ref={holder} className="google-button" aria-busy={!ready} />
}
