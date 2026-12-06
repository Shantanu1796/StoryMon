import { AlertCircle, CheckCircle2, LoaderCircle } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { acceptInvite, previewInvite } from '../api/family'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { AuthPage } from './Auth'

const inviteTokenFromUrl = () => new URLSearchParams(window.location.search).get('token') || ''

function InviteMessage({ tone, title, message, action }) {
  const Icon = tone === 'error' ? AlertCircle : CheckCircle2
  return (
    <main className="auth-page">
      <section className="auth-panel auth-panel-solo">
        <div className="auth-panel-inner">
          <div className={tone === 'error' ? 'auth-status invite-status error' : 'auth-status invite-status'}>
            <Icon size={34} />
            <h3>{title}</h3>
            <p>{message}</p>
            {action}
          </div>
        </div>
      </section>
    </main>
  )
}

export function AcceptInvite() {
  const inviteToken = inviteTokenFromUrl()
  const { token, loading } = useAuth()
  const toast = useToast()
  const [invite, setInvite] = useState(null)
  const [error, setError] = useState('')
  const [accepted, setAccepted] = useState(null)
  const [accepting, setAccepting] = useState(false)
  const requested = useRef(false)

  useEffect(() => {
    if (!inviteToken) {
      setError('This invitation link is missing its token.')
      return
    }
    let active = true
    previewInvite(inviteToken)
      .then((data) => { if (active) setInvite(data) })
      .catch((requestError) => { if (active) setError(requestError.message) })
    return () => { active = false }
  }, [inviteToken])

  useEffect(() => {
    if (!token || !invite || requested.current) return
    requested.current = true
    setAccepting(true)
    acceptInvite(token, inviteToken)
      .then((circle) => {
        setAccepted(circle)
        toast.success(`You joined “${circle.name}”.`)
      })
      .catch((requestError) => {
        setError(requestError.message)
        toast.error(requestError.message)
      })
      .finally(() => setAccepting(false))
  }, [token, invite, inviteToken, toast])

  if (loading) return <div className="app-loading"><div className="loading-sprout">✦</div><span>Opening your invitation…</span></div>

  if (error && !invite) {
    return <InviteMessage tone="error" title="This invitation can’t be used" message={error} action={<a className="primary-button" href="/">Go to StoryMon</a>} />
  }

  if (!token) {
    return <AuthPage initialMode="signup" inviteToken={inviteToken} inviteEmail={invite?.email || ''} inviteCircleName={invite?.circle_name || ''} />
  }

  if (accepting) {
    return <div className="app-loading"><LoaderCircle className="spin" /><span>Joining your family circle…</span></div>
  }

  if (accepted) {
    return (
      <InviteMessage
        tone="success"
        title={`You’re in “${accepted.name}”`}
        message="You can now see your family circle, its members, and the stories shared with you."
        action={<a className="primary-button" href="/">Open StoryMon</a>}
      />
    )
  }

  if (error) {
    return <InviteMessage tone="error" title="We couldn’t join this circle" message={error} action={<a className="primary-button" href="/">Go to StoryMon</a>} />
  }

  return <div className="app-loading"><LoaderCircle className="spin" /><span>Preparing your invitation…</span></div>
}
