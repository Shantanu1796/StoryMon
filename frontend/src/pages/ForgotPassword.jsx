import { ArrowLeft, MailCheck } from 'lucide-react'
import { useState } from 'react'
import { forgotPassword } from '../api/auth'

export function ForgotPassword() {
  const [email, setEmail] = useState('')
  const [sent, setSent] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')

  const submit = async (event) => {
    event.preventDefault()
    setError('')
    setSubmitting(true)
    try {
      await forgotPassword(email)
      setSent(true)
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <main className="auth-page">
      <section className="auth-panel auth-panel-solo">
        <div className="auth-panel-inner">
          <span className="auth-kicker">PASSWORD HELP</span>
          {sent ? (
            <div className="auth-status" role="status">
              <MailCheck size={32} />
              <h2>Check your inbox</h2>
              <p>If an account exists for <strong>{email}</strong>, a reset link is on its way. It expires in 30 minutes.</p>
              <a className="primary-button auth-submit" href="/">Back to log in</a>
            </div>
          ) : (
            <>
              <h2>Reset your password.</h2>
              <p>Enter the email you signed up with and we’ll send a secure link.</p>
              <form className="auth-form" onSubmit={submit}>
                <label><span>Email address</span><input type="email" value={email} onChange={(event) => setEmail(event.target.value)} autoComplete="email" required placeholder="you@example.com" /></label>
                {error ? <div className="form-error" role="alert">{error}</div> : null}
                <button className="primary-button auth-submit" disabled={submitting}>{submitting ? 'Sending…' : 'Send reset link'}</button>
              </form>
              <a className="auth-inline-link" href="/"><ArrowLeft size={14} /> Back to log in</a>
            </>
          )}
        </div>
      </section>
    </main>
  )
}
