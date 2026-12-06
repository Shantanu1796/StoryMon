import { X } from 'lucide-react'
import { useEffect, useState } from 'react'

export function InviteDialog({ circle, onSave, onClose }) {
  const [email, setEmail] = useState('')
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    const onKey = (event) => { if (event.key === 'Escape') onClose() }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  const submit = async (event) => {
    event.preventDefault()
    if (!email.trim()) return
    setSaving(true)
    try {
      await onSave(email.trim())
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="modal-backdrop" role="presentation" onClick={onClose}>
      <form className="album-dialog" role="dialog" aria-modal="true" aria-label="Invite to family circle" onClick={(event) => event.stopPropagation()} onSubmit={submit}>
        <button type="button" className="modal-close" onClick={onClose} aria-label="Close"><X size={18} /></button>
        <h2>Invite someone</h2>
        <p className="dialog-copy">They’ll get a link to join “{circle.name}”. New family members can sign up from the link.</p>
        <label><span>Email address</span><input type="email" value={email} onChange={(event) => setEmail(event.target.value)} required autoFocus placeholder="family@example.com" /></label>
        <div className="photo-form-actions">
          <button type="submit" className="primary-button" disabled={saving}>{saving ? 'Sending…' : 'Send invite'}</button>
        </div>
      </form>
    </div>
  )
}
