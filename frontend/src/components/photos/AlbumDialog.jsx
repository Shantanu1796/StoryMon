import { useEffect, useState } from 'react'
import { X } from 'lucide-react'

export function AlbumDialog({ album, onSave, onClose }) {
  const [name, setName] = useState(album?.name || '')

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
        aria-label={album ? 'Rename album' : 'New album'}
        onClick={(event) => event.stopPropagation()}
        onSubmit={(event) => { event.preventDefault(); if (name.trim()) onSave(name.trim()) }}
      >
        <button type="button" className="modal-close" onClick={onClose} aria-label="Close"><X size={18} /></button>
        <h2>{album ? 'Rename album' : 'New album'}</h2>
        <label><span>Album name</span><input value={name} onChange={(event) => setName(event.target.value)} maxLength="80" required autoFocus placeholder="Beach trip" /></label>
        <div className="photo-form-actions">
          <button type="submit" className="primary-button">{album ? 'Save name' : 'Create album'}</button>
        </div>
      </form>
    </div>
  )
}
