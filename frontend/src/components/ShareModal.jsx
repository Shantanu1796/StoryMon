import { Check, Send, Users, X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { shareStory } from '../api/family'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'

export function ShareModal({ story, circles, onClose }) {
  const { token } = useAuth()
  const toast = useToast()
  const [selected, setSelected] = useState([])
  const [saving, setSaving] = useState(false)

  useEffect(() => { setSelected([]) }, [story])

  if (!story) return null

  const toggle = (id) => setSelected((current) => current.includes(id) ? current.filter((item) => item !== id) : [...current, id])

  const send = async () => {
    if (!selected.length) return
    setSaving(true)
    try {
      await Promise.all(selected.map((circleId) => shareStory(token, circleId, story.id)))
      toast.success(`Story shared with ${selected.length} family circle${selected.length === 1 ? '' : 's'}.`)
      onClose()
    } catch (requestError) {
      toast.error(requestError.message)
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="modal-backdrop" onMouseDown={onClose}>
      <section className="share-modal" onMouseDown={(event) => event.stopPropagation()} role="dialog" aria-modal="true" aria-labelledby="share-title">
        <div className="modal-head">
          <div><span className="eyebrow">SHARE A LITTLE MAGIC</span><h2 id="share-title">Send “{story.title}”</h2></div>
          <button className="icon-button" onClick={onClose} aria-label="Close"><X /></button>
        </div>
        <label className="share-label">Send to your family circles</label>
        {circles.length ? (
          <div className="people-list">
            {circles.map((circle) => (
              <button key={circle.id} type="button" onClick={() => toggle(circle.id)} className={selected.includes(circle.id) ? 'selected' : ''}>
                <span><Users size={18} /></span>
                <div><strong>{circle.name}</strong><small>{circle.member_count} members · owner {circle.owner_name}</small></div>
                {selected.includes(circle.id) ? <Check size={17} /> : <i />}
              </button>
            ))}
          </div>
        ) : (
          <div className="share-empty">No family circles yet. Create one from the Family circle page, then come back to share this story.</div>
        )}
        <button className="primary-button wide" onClick={send} disabled={!selected.length || saving}>
          <Send size={18} /> {saving ? 'Sharing…' : `Share with ${selected.length || 0} circle${selected.length === 1 ? '' : 's'}`}
        </button>
      </section>
    </div>
  )
}
