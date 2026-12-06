import { useEffect, useState } from 'react'
import { Download, Heart, Trash2, X } from 'lucide-react'
import { mediaUrl } from '../../api/photos'

export function PhotoDetailModal({ photo, albums, onClose, onSave, onDelete }) {
  const [form, setForm] = useState({
    caption: photo.caption || '',
    album_id: photo.album?.id || '',
    tags: (photo.tags || []).join(', '),
    location: photo.location || '',
    taken_at: photo.taken_at ? photo.taken_at.slice(0, 10) : '',
    favorite: photo.favorite,
  })
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    const onKey = (event) => { if (event.key === 'Escape') onClose() }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  const update = (event) => setForm((current) => ({ ...current, [event.target.name]: event.target.value }))

  const submit = async (event) => {
    event.preventDefault()
    setSaving(true)
    setError('')
    try {
      await onSave(photo.id, {
        caption: form.caption || null,
        album_id: form.album_id || null,
        tags: form.tags.split(',').map((tag) => tag.trim()).filter(Boolean),
        location: form.location || null,
        taken_at: form.taken_at ? `${form.taken_at}T00:00:00Z` : null,
        favorite: form.favorite,
      })
      onClose()
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="modal-backdrop" role="presentation" onClick={onClose}>
      <section className="photo-modal" role="dialog" aria-modal="true" aria-label="Photo details" onClick={(event) => event.stopPropagation()}>
        <button type="button" className="modal-close" onClick={onClose} aria-label="Close"><X size={18} /></button>
        <img className="photo-modal-image" src={mediaUrl(photo.urls.display)} alt={photo.caption || photo.original_filename} />
        <form className="photo-form" onSubmit={submit}>
          <label><span>Caption</span><input name="caption" value={form.caption} onChange={update} maxLength="500" placeholder="What is happening here?" /></label>
          <label><span>Album</span><select name="album_id" value={form.album_id} onChange={update}><option value="">Unfiled</option>{albums.map((album) => <option key={album.id} value={album.id}>{album.name}</option>)}</select></label>
          <label><span>Tags</span><input name="tags" value={form.tags} onChange={update} placeholder="beach, summer" /></label>
          <label><span>Location</span><input name="location" value={form.location} onChange={update} maxLength="200" placeholder="Goa" /></label>
          <label><span>Date taken</span><input name="taken_at" type="date" value={form.taken_at} onChange={update} /></label>
          <button type="button" className={form.favorite ? 'favorite-toggle active' : 'favorite-toggle'} onClick={() => setForm((current) => ({ ...current, favorite: !current.favorite }))}>
            <Heart size={16} fill={form.favorite ? 'currentColor' : 'none'} /> {form.favorite ? 'Favorite' : 'Add to favorites'}
          </button>
          {error ? <div className="form-error" role="alert">{error}</div> : null}
          <div className="photo-form-actions">
            <button type="submit" className="primary-button" disabled={saving}>{saving ? 'Saving…' : 'Save changes'}</button>
            <a className="outline-button" href={mediaUrl(photo.urls.original)} download><Download size={16} /> Original</a>
            <button type="button" className="danger-button" onClick={async () => { if (window.confirm('Delete this photo permanently?')) { try { await onDelete(photo.id) } catch (requestError) { setError(requestError.message) } } }}><Trash2 size={16} /> Delete</button>
          </div>
        </form>
      </section>
    </div>
  )
}
