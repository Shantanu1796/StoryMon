import { Send, X } from 'lucide-react'
import { useEffect, useState } from 'react'

export function ShareStoryDialog({ circle, stories, onShare, onClose }) {
  const [storyId, setStoryId] = useState(stories[0]?.id || '')
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    const onKey = (event) => { if (event.key === 'Escape') onClose() }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  const submit = async (event) => {
    event.preventDefault()
    if (!storyId) return
    setSaving(true)
    try {
      await onShare(storyId)
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="modal-backdrop" role="presentation" onClick={onClose}>
      <form className="album-dialog" role="dialog" aria-modal="true" aria-label="Share a story" onClick={(event) => event.stopPropagation()} onSubmit={submit}>
        <button type="button" className="modal-close" onClick={onClose} aria-label="Close"><X size={18} /></button>
        <h2>Share a story</h2>
        <p className="dialog-copy">Choose one of your stories to share with “{circle.name}”.</p>
        {stories.length ? (
          <label><span>Story</span><select value={storyId} onChange={(event) => setStoryId(event.target.value)}>{stories.map((story) => <option key={story.id} value={story.id}>{story.title}</option>)}</select></label>
        ) : <p className="dialog-empty">You don’t have any stories yet.</p>}
        <div className="photo-form-actions">
          <button type="submit" className="primary-button" disabled={!stories.length || saving}><Send size={16} /> {saving ? 'Sharing…' : 'Share story'}</button>
        </div>
      </form>
    </div>
  )
}
