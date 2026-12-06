import { X } from 'lucide-react'
import { useEffect, useState } from 'react'

export function CircleDialog({ circle, onSave, onClose }) {
  const [name, setName] = useState(circle?.name || '')

  useEffect(() => {
    const onKey = (event) => { if (event.key === 'Escape') onClose() }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  return (
    <div className="modal-backdrop" role="presentation" onClick={onClose}>
      <form
        className="album-dialog"
        role="dialog"
        aria-modal="true"
        aria-label={circle ? 'Rename family circle' : 'Create family circle'}
        onClick={(event) => event.stopPropagation()}
        onSubmit={(event) => { event.preventDefault(); if (name.trim()) onSave(name.trim()) }}
      >
        <button type="button" className="modal-close" onClick={onClose} aria-label="Close"><X size={18} /></button>
        <h2>{circle ? 'Rename circle' : 'Create a family circle'}</h2>
        <p className="dialog-copy">Give your circle a name your family will recognise.</p>
        <label><span>Circle name</span><input value={name} onChange={(event) => setName(event.target.value)} maxLength="80" required autoFocus placeholder="Sunday cousins" /></label>
        <div className="photo-form-actions">
          <button type="submit" className="primary-button">{circle ? 'Save name' : 'Create circle'}</button>
        </div>
      </form>
    </div>
  )
}
