import { CheckCircle2, Eye, EyeOff, KeyRound } from 'lucide-react'
import { useState } from 'react'
import { resetPassword } from '../api/auth'

export function ResetPassword() {
  const token = new URLSearchParams(window.location.search).get('token') || ''
  const [password, setPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [state, setState] = useState(token ? 'form' : 'invalid')
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  const submit = async (event) => {
    event.preventDefault()
    setError('')
    if (password !== confirmPassword) {
      setError('Passwords do not match.')
      return
    }
    setSubmitting(true)
    try {
      await resetPassword(token, password)
      setState('success')
    } catch (requestError) {
      setError(requestError.message)
      if (requestError.code === 'invalid_token') setState('invalid')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <main className="auth-page">
      <section className="auth-panel auth-panel-solo">
        <div className="auth-panel-inner">
          <span className="auth-kicker">NEW PASSWORD</span>
          {state === 'success' ? (
            <div className="auth-status" role="status">
              <CheckCircle2 size={32} />
              <h2>Password updated</h2>
              <p>Your password was changed and other sessions were signed out.</p>
              <a className="primary-button auth-submit" href="/">Log in with your new password</a>
            </div>
          ) : state === 'invalid' ? (
            <div className="auth-status" role="alert">
              <KeyRound size={32} />
              <h2>This link has expired</h2>
              <p>Reset links work once and last 30 minutes. Request a fresh one.</p>
              <a className="primary-button auth-submit" href="/forgot-password">Request a new link</a>
            </div>
          ) : (
            <>
              <h2>Choose a new password.</h2>
              <p>Use at least 8 characters. This will sign out other devices.</p>
              <form className="auth-form" onSubmit={submit}>
                <label><span>New password</span><div className="password-field"><input type={showPassword ? 'text' : 'password'} value={password} onChange={(event) => setPassword(event.target.value)} autoComplete="new-password" minLength="8" required placeholder="At least 8 characters" /><button type="button" onClick={() => setShowPassword((visible) => !visible)} aria-label={showPassword ? 'Hide password' : 'Show password'}>{showPassword ? <EyeOff size={18} /> : <Eye size={18} />}</button></div></label>
                <label><span>Confirm new password</span><input type={showPassword ? 'text' : 'password'} value={confirmPassword} onChange={(event) => setConfirmPassword(event.target.value)} autoComplete="new-password" minLength="8" required placeholder="Repeat your password" /></label>
                {error ? <div className="form-error" role="alert">{error}</div> : null}
                <button className="primary-button auth-submit" disabled={submitting}>{submitting ? 'Updating…' : 'Set new password'}</button>
              </form>
            </>
          )}
        </div>
      </section>
    </main>
  )
}
