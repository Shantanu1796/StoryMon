import { Check, Copy, Images, MessageCircle, Send, Users, X } from 'lucide-react'
import { useState } from 'react'

export function ShareModal({ story, users, onClose }) {
  const [tab, setTab] = useState('story')
  const [sent, setSent] = useState(false)
  const [selected, setSelected] = useState([1, 3])
  if (!story) return null
  const toggle = (id) => setSelected((old) => old.includes(id) ? old.filter((item) => item !== id) : [...old, id])
  return (
    <div className="modal-backdrop" onMouseDown={onClose}>
      <section className="share-modal" onMouseDown={(event) => event.stopPropagation()} role="dialog" aria-modal="true" aria-labelledby="share-title">
        <div className="modal-head"><div><span className="eyebrow">SHARE A LITTLE MAGIC</span><h2 id="share-title">Send “{story.title}”</h2></div><button className="icon-button" onClick={onClose}><X /></button></div>
        <div className="segmented"><button className={tab === 'story' ? 'active' : ''} onClick={() => setTab('story')}>Storybook</button><button className={tab === 'video' ? 'active' : ''} onClick={() => setTab('video')}>Video</button></div>
        <label className="share-label">Send to your circle</label>
        <div className="people-list">
          {users.map((user) => <button key={user.id} onClick={() => toggle(user.id)} className={selected.includes(user.id) ? 'selected' : ''}><span style={{ background: user.color }}>{user.initials}</span><div><strong>{user.name}</strong><small>{user.role}</small></div>{selected.includes(user.id) ? <Check size={17} /> : <i />}</button>)}
          <button className="group-row"><span><Users size={18} /></span><div><strong>Sunday cousins</strong><small>Family group · 8 people</small></div><i /></button>
        </div>
        <label className="share-label">Or share anywhere</label>
        <div className="social-row">
          <button><MessageCircle />WhatsApp</button><button><Images />Instagram</button><button><Copy />Copy link</button>
        </div>
        <button className="primary-button wide" onClick={() => setSent(true)}>{sent ? <><Check size={18} /> Sent with love!</> : <><Send size={18} /> Send {tab === 'story' ? 'storybook' : 'video'} to {selected.length} people</>}</button>
      </section>
    </div>
  )
}
