import { CheckCircle2, LoaderCircle, MailWarning } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useAuth } from '../context/AuthContext'

export function VerifyEmail() {
  const { verifyEmail } = useAuth()
  const [state, setState] = useState('loading')
  const [message, setMessage] = useState('Confirming your email…')

  useEffect(() => {
    const token = new URLSearchParams(window.location.search).get('token')
    if (!token) {
      setState('error')
      setMessage('This verification link is missing its token.')
      return
    }
    verifyEmail(token)
      .then(() => {
        setState('success')
        setMessage('Your email is confirmed. Opening your bookshelf…')
        window.setTimeout(() => window.location.assign('/'), 900)
      })
      .catch((error) => {
        setState('error')
        setMessage(error.message)
      })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  return (
    <main className="auth-page">
      <section className="auth-panel auth-panel-solo">
        <div className="auth-panel-inner auth-status">
          {state === 'loading' ? <LoaderCircle className="spin" size={34} /> : null}
          {state === 'success' ? <CheckCircle2 size={34} /> : null}
          {state === 'error' ? <MailWarning size={34} /> : null}
          <h2>{state === 'success' ? 'Email confirmed' : state === 'error' ? 'Link not valid' : 'One moment'}</h2>
          <p>{message}</p>
          {state === 'error' ? <a className="primary-button auth-submit" href="/">Back to log in</a> : null}
        </div>
      </section>
    </main>
  )
}
