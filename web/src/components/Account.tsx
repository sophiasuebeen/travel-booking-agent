import { useEffect, useRef, useState } from 'react'
import type { User } from '../api'
import { useT } from '../i18n'
import { GoogleSignInButton } from './GoogleSignInButton'

// Why the sign-in dialog is showing, or what went wrong. Shown above the button.
export type AuthNotice =
  | 'signIn' // opened from the nav
  | 'required' // a request came back 401
  | 'expired' // the session ended while signed in
  | 'notInvited' // 403 on login
  | 'unavailable' // 503: login not configured or a service down
  | 'failed' // Google's token was rejected, or the request failed

// Sign in with Google, or keep using the shared access code (still accepted during rollout).
export function AuthDialog(props: {
  notice: AuthNotice
  clientId: string | null | undefined // undefined while loading, null when not configured
  busy: boolean
  onCredential: (credential: string) => void
  onAccessCode: (code: string) => void
  onClose: () => void
}) {
  const t = useT()
  const ref = useRef<HTMLDialogElement>(null)
  const [code, setCode] = useState('')
  const [gisFailed, setGisFailed] = useState(false)
  const error = ['notInvited', 'unavailable', 'failed', 'expired'].includes(props.notice)

  useEffect(() => {
    const dialog = ref.current
    if (dialog && !dialog.open) dialog.showModal() // native modal: focus trap and Escape
  }, [])

  return (
    <dialog ref={ref} className="auth-dialog" aria-labelledby="auth-title" onClose={props.onClose}>
      <div className="auth-head">
        <h2 id="auth-title" className="auth-title">
          {t.authTitle}
        </h2>
        <button type="button" className="text-button" onClick={() => ref.current?.close()}>
          {t.close}
        </button>
      </div>
      <p className={error ? 'auth-notice auth-notice-error' : 'auth-notice'} role={error ? 'alert' : undefined}>
        {t.authNotice[props.notice]}
      </p>

      <div className="auth-google">
        {props.clientId ? (
          gisFailed ? (
            <p className="muted">{t.googleLoadFailed}</p>
          ) : (
            <GoogleSignInButton
              clientId={props.clientId}
              onCredential={props.onCredential}
              onLoadError={() => setGisFailed(true)}
            />
          )
        ) : (
          props.clientId === null && <p className="muted">{t.googleNotConfigured}</p>
        )}
        {props.busy && <p className="muted">{t.signingIn}</p>}
      </div>

      <form
        className="auth-code"
        onSubmit={(e) => {
          e.preventDefault()
          if (code.trim()) props.onAccessCode(code.trim())
        }}
      >
        <label htmlFor="access-code" className="muted">
          {t.orAccessCode}
        </label>
        <div className="input-pill">
          <input id="access-code" value={code} onChange={(e) => setCode(e.target.value)} autoComplete="off" />
          <button type="submit">{t.confirm}</button>
        </div>
      </form>
    </dialog>
  )
}

// Nav: "Sign in" when signed out; the account (photo or initial) with a sign-out menu when in.
export function AccountMenu(props: {
  user: User | null | undefined // undefined while the session is being checked
  onSignIn: () => void
  onSignOut: () => void
  onDark?: boolean // on the landing photo
}) {
  const t = useT()
  const [open, setOpen] = useState(false)
  const box = useRef<HTMLDivElement>(null)
  const { user } = props

  useEffect(() => {
    if (!open) return
    const close = (e: MouseEvent | KeyboardEvent) => {
      if (e instanceof KeyboardEvent ? e.key === 'Escape' : !box.current?.contains(e.target as Node)) setOpen(false)
    }
    document.addEventListener('mousedown', close)
    document.addEventListener('keydown', close)
    return () => {
      document.removeEventListener('mousedown', close)
      document.removeEventListener('keydown', close)
    }
  }, [open])

  const cls = props.onDark ? 'account account-on-dark' : 'account'
  if (user === undefined) return <span className={cls} aria-hidden />
  if (user === null)
    return (
      <div className={cls}>
        <button type="button" className="chip account-sign-in" onClick={props.onSignIn}>
          {t.signIn}
        </button>
      </div>
    )

  const label = user.name || user.email
  return (
    <div className={cls} ref={box}>
      <button
        type="button"
        className="account-button"
        aria-haspopup="true"
        aria-expanded={open}
        aria-label={t.accountMenu(label)}
        onClick={() => setOpen((o) => !o)}
      >
        <Avatar user={user} />
        <span className="account-name">{label}</span>
      </button>
      {open && (
        <div className="account-menu">
          <div className="account-menu-who">
            {user.name && <span className="airline block">{user.name}</span>}
            <span className="muted block">{user.email}</span>
          </div>
          <button
            type="button"
            className="chip"
            onClick={() => {
              setOpen(false)
              props.onSignOut()
            }}
          >
            {t.signOut}
          </button>
        </div>
      )}
    </div>
  )
}

function Avatar({ user }: { user: User }) {
  const [failed, setFailed] = useState(false)
  if (user.picture && !failed)
    return (
      <img
        src={user.picture}
        alt=""
        className="avatar"
        width={32}
        height={32}
        referrerPolicy="no-referrer"
        onError={() => setFailed(true)}
      />
    )
  return (
    <span className="avatar avatar-initial" aria-hidden>
      {(user.name || user.email).trim().charAt(0).toUpperCase()}
    </span>
  )
}
