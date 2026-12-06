import { ArrowRight, Eye, EyeOff, Image, KeyRound, MailCheck, ShieldCheck, Sparkles } from 'lucide-react'
import { useEffect, useState } from 'react'
import { AgentOrb } from '../components/AgentOrb'
import { Logo } from '../components/Logo'
import { resendVerification } from '../api/auth'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'

export function AuthPage({ initialMode = 'login', inviteToken = null, inviteEmail = '', inviteCircleName = '' }) {
  const { login, signup } = useAuth()
  const toast = useToast()
  const [mode, setMode] = useState(initialMode)
  const [form, setForm] = useState({ name: '', email: inviteEmail, password: '', confirmPassword: '' })
  const [showPassword, setShowPassword] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [checkEmail, setCheckEmail] = useState('')
  const [resending, setResending] = useState(false)

  useEffect(() => {
    if (inviteEmail) setForm((current) => ({ ...current, email: inviteEmail }))
  }, [inviteEmail])

  const update = (event) => setForm((current) => ({ ...current, [event.target.name]: event.target.value }))
  const changeMode = (nextMode) => {
    setMode(nextMode)
    setError('')
    setNotice('')
    setCheckEmail('')
  }

  const resend = async () => {
    setResending(true)
    setError('')
    try {
      await resendVerification(checkEmail)
      setNotice('A fresh verification link is on its way.')
      toast.success('A fresh verification link is on its way.')
    } catch (requestError) {
      setError(requestError.message)
      toast.error(requestError.message)
    } finally {
      setResending(false)
    }
  }

  const submit = async (event) => {
    event.preventDefault()
    setError('')
    setNotice('')
    if (mode === 'signup' && form.password !== form.confirmPassword) {
      setError('Passwords do not match.')
      toast.error('Passwords do not match.')
      return
    }
    setSubmitting(true)
    try {
      if (mode === 'signup') {
        await signup({
          name: form.name,
          email: form.email,
          password: form.password,
          invite_token: inviteToken || undefined,
        })
        toast.success(
          inviteCircleName
            ? `Verification email sent to ${form.email}. Verify it, then log in to join ${inviteCircleName}.`
            : `Verification email sent to ${form.email}. Verify it, then log in.`,
        )
        setForm((current) => ({ ...current, password: '', confirmPassword: '' }))
        setMode('login')
        setCheckEmail('')
      } else {
        const session = await login({ email: form.email, password: form.password })
        toast.success(`Welcome back, ${session.user.name}.`)
      }
    } catch (requestError) {
      if (requestError.code === 'email_not_verified') {
        setCheckEmail(form.email)
        setError(requestError.message)
        toast.error(requestError.message)
      } else {
        setError(requestError.message)
        toast.error(requestError.message)
      }
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <main className="auth-page">
      <section className="auth-story" aria-label="StoryMon introduction">
        <div className="auth-brand"><Logo /><span>Private by design</span></div>
        <div className="memory-constellation" aria-hidden="true">
          <div className="memory-tile memory-tile-one"><span>🌳</span><small>Nani's garden</small></div>
          <div className="memory-tile memory-tile-two"><span>🛶</span><small>First adventure</small></div>
          <div className="memory-tile memory-tile-three"><span>🐕</span><small>Momo, always</small></div>
          <AgentOrb />
          <i className="memory-path path-one" /><i className="memory-path path-two" />
        </div>
        <div className="auth-story-copy">
          <span className="eyebrow"><Sparkles size={13} /> YOUR FAMILY'S STORY STUDIO</span>
          <h1>Keep the small moments <em>close.</em></h1>
          <p>Turn photos, family details, and a little imagination into stories made to be read together.</p>
          <div className="trust-row"><span><Image size={15} /> Your moments</span><i /><span><KeyRound size={15} /> Your account</span><i /><span><ShieldCheck size={15} /> Your private library</span></div>
        </div>
      </section>

      <section className="auth-panel">
        <div className="auth-panel-inner">
          <span className="auth-kicker">{mode === 'login' ? 'WELCOME BACK' : 'START YOUR BOOKSHELF'}</span>
          <h2>{mode === 'login' ? 'Return to your stories.' : 'Create your family account.'}</h2>
          <p>{mode === 'login' ? 'Sign in to continue making memories together.' : 'Your first story is only a few family moments away.'}</p>

          {inviteCircleName ? (
            <div className="invite-context">
              <span>FAMILY INVITATION</span>
              <strong>You’re joining “{inviteCircleName}”</strong>
            </div>
          ) : null}

          {checkEmail ? (
            <div className="auth-status" role="status">
              <MailCheck size={30} />
              <h3>Check your inbox</h3>
              <p>We sent a link to <strong>{checkEmail}</strong>. Confirm it to activate your account.</p>
              {notice ? <div className="form-notice">{notice}</div> : null}
              {error ? <div className="form-error" role="alert">{error}</div> : null}
              <button type="button" className="primary-button auth-submit" onClick={resend} disabled={resending}>
                {resending ? 'Sending…' : 'Resend verification email'}
              </button>
              <button type="button" className="back-button" onClick={() => changeMode('login')}>
                Back to log in
              </button>
            </div>
          ) : (
            <>
              <div className="auth-tabs" role="tablist" aria-label="Account action">
                <button type="button" className={mode === 'login' ? 'active' : ''} onClick={() => changeMode('login')}>Log in</button>
                <button type="button" className={mode === 'signup' ? 'active' : ''} onClick={() => changeMode('signup')}>Sign up</button>
              </div>

              <form className="auth-form" onSubmit={submit}>
                {mode === 'signup' ? <label><span>Your name</span><input name="name" value={form.name} onChange={update} autoComplete="name" minLength="2" required placeholder="Maya Patel" /></label> : null}
                <label><span>Email address</span><input name="email" type="email" value={form.email} onChange={update} autoComplete="email" required readOnly={Boolean(inviteEmail)} placeholder="you@example.com" /></label>
                <label><span>Password</span><div className="password-field"><input name="password" type={showPassword ? 'text' : 'password'} value={form.password} onChange={update} autoComplete={mode === 'login' ? 'current-password' : 'new-password'} minLength="8" required placeholder="At least 8 characters" /><button type="button" onClick={() => setShowPassword((visible) => !visible)} aria-label={showPassword ? 'Hide password' : 'Show password'}>{showPassword ? <EyeOff size={18} /> : <Eye size={18} />}</button></div></label>
                {mode === 'signup' ? <label><span>Confirm password</span><input name="confirmPassword" type={showPassword ? 'text' : 'password'} value={form.confirmPassword} onChange={update} autoComplete="new-password" minLength="8" required placeholder="Repeat your password" /></label> : null}
                {error ? <div className="form-error" role="alert">{error}</div> : null}
                <button className="primary-button auth-submit" disabled={submitting}>{submitting ? 'Just a moment…' : mode === 'login' ? 'Log in' : 'Create account'} <ArrowRight size={18} /></button>
              </form>

              {mode === 'login' ? <a className="auth-inline-link" href="/forgot-password">Forgot your password?</a> : null}
            </>
          )}
        </div>
      </section>
    </main>
  )
}
