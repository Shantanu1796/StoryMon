import { BookOpen, Crown, MailPlus, Plus, ShieldCheck, Trash2, UserMinus, UserPlus, Users } from 'lucide-react'
import { useEffect, useState } from 'react'
import {
  createCircle, deleteCircle, getCircle, inviteMember, leaveCircle, listCircleStories,
  shareStory, updateCircle,
} from '../api/family'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { CircleDialog } from '../components/family/CircleDialog'
import { InviteDialog } from '../components/family/InviteDialog'
import { ShareStoryDialog } from '../components/family/ShareStoryDialog'

const avatarColors = ['#ff8f72', '#7bcbb8', '#ffc85a', '#9486ee', '#68a8d8']

const initialsFor = (name) => name.split(/\s+/).map((part) => part[0]).join('').slice(0, 2).toUpperCase()
const colorFor = (name) => avatarColors[name.length % avatarColors.length]

export function Family({ circles, stories, refreshCircles }) {
  const { token } = useAuth()
  const toast = useToast()
  const [selectedId, setSelectedId] = useState(circles[0]?.id || null)
  const [detail, setDetail] = useState(null)
  const [sharedStories, setSharedStories] = useState([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [circleDialog, setCircleDialog] = useState(null)
  const [inviteOpen, setInviteOpen] = useState(false)
  const [shareOpen, setShareOpen] = useState(false)
  const [reloadKey, setReloadKey] = useState(0)

  const selected = circles.find((circle) => circle.id === selectedId) || null

  useEffect(() => {
    if (!circles.length) {
      setSelectedId(null)
      setDetail(null)
      setSharedStories([])
      return
    }
    if (!circles.some((circle) => circle.id === selectedId)) {
      setSelectedId(circles[0].id)
    }
  }, [circles, selectedId])

  useEffect(() => {
    if (!token || !selectedId) return
    const controller = new AbortController()
    let active = true
    setLoading(true)
    setError('')
    Promise.all([
      getCircle(token, selectedId, { signal: controller.signal }),
      listCircleStories(token, selectedId, { signal: controller.signal }),
    ])
      .then(([circle, shared]) => {
        if (!active) return
        setDetail(circle)
        setSharedStories(shared)
      })
      .catch((requestError) => {
        if (!active || requestError.name === 'AbortError') return
        setError(requestError.message)
        toast.error(requestError.message)
      })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false; controller.abort() }
  }, [token, selectedId, reloadKey, toast])

  const saveCircle = async (name) => {
    try {
      const circle = circleDialog?.circle
        ? await updateCircle(token, circleDialog.circle.id, name)
        : await createCircle(token, name)
      setCircleDialog(null)
      await refreshCircles()
      setSelectedId(circle.id)
      toast.success(circleDialog?.circle ? 'Family circle renamed.' : `“${circle.name}” created.`)
    } catch (requestError) {
      toast.error(requestError.message)
      setError(requestError.message)
    }
  }

  const removeCircle = async () => {
    if (!selected || !window.confirm(`Delete “${selected.name}” for everyone?`)) return
    const circleId = selected.id
    try {
      await deleteCircle(token, circleId)
      toast.success('Family circle deleted.')
      await refreshCircles()
    } catch (requestError) {
      setSelectedId(circleId)
      toast.error(requestError.message)
      setError(requestError.message)
    }
  }

  const leave = async () => {
    if (!selected || !window.confirm(`Leave “${selected.name}”?`)) return
    const circleId = selected.id
    try {
      await leaveCircle(token, circleId)
      toast.success('You left the family circle.')
      await refreshCircles()
    } catch (requestError) {
      setSelectedId(circleId)
      toast.error(requestError.message)
      setError(requestError.message)
    }
  }

  const sendInvite = async (email) => {
    try {
      await inviteMember(token, selected.id, email)
      setInviteOpen(false)
      toast.success(`Invitation sent to ${email}.`)
    } catch (requestError) {
      toast.error(requestError.message)
      setError(requestError.message)
    }
  }

  const shareStoryToCircle = async (storyId) => {
    try {
      await shareStory(token, selected.id, storyId)
      setShareOpen(false)
      toast.success('Story shared with your family circle.')
      setReloadKey((current) => current + 1)
    } catch (requestError) {
      toast.error(requestError.message)
      setError(requestError.message)
    }
  }

  if (!circles.length) {
    return (
      <div className="page family-page">
        <div className="family-intro">
          <span className="eyebrow">YOUR SAFE SHARING CIRCLE</span>
          <h1>Stories belong with family.</h1>
          <p>Create a family circle, invite the people you trust, and share stories in one private place.</p>
        </div>
        <div className="family-empty">
          <span className="family-empty-icon"><Users size={30} /></span>
          <h2>Start your first family circle</h2>
          <p>Give it a name, invite your family, and everyone can see the stories you share.</p>
          <button type="button" className="primary-button" onClick={() => setCircleDialog({ mode: 'create' })}><Plus size={17} /> Create family circle</button>
        </div>
        {circleDialog ? <CircleDialog onSave={saveCircle} onClose={() => setCircleDialog(null)} /> : null}
      </div>
    )
  }

  return (
    <div className="page family-page">
      <div className="family-intro">
        <span className="eyebrow">YOUR SAFE SHARING CIRCLE</span>
        <h1>Stories belong with family.</h1>
        <p>Invite the people you trust and share the stories you make together.</p>
      </div>

      {error ? <div className="form-error" role="alert">{error}</div> : null}

      <div className="circle-rail" aria-label="Family circles">
        {circles.map((circle) => (
          <button key={circle.id} type="button" className={circle.id === selectedId ? 'circle-chip active' : 'circle-chip'} onClick={() => setSelectedId(circle.id)}>
            <Users size={15} /> {circle.name} <small>{circle.member_count}</small>
          </button>
        ))}
        <button type="button" className="circle-chip circle-new" onClick={() => setCircleDialog({ mode: 'create' })}><Plus size={15} /> New circle</button>
      </div>

      {selected ? (
        <section className="family-panel">
          <header className="family-panel-head">
            <div>
              <span className="eyebrow">FAMILY CIRCLE</span>
              <h2>{selected.name}</h2>
              <p>{detail?.member_count ?? selected.member_count} members · owner {selected.owner_name}</p>
            </div>
            <div className="family-panel-actions">
              <button type="button" className="primary-button" onClick={() => setInviteOpen(true)}><UserPlus size={16} /> Invite someone</button>
              <button type="button" className="outline-button" onClick={() => setShareOpen(true)}><BookOpen size={16} /> Share a story</button>
              {selected.my_role === 'owner' ? (
                <>
                  <button type="button" className="outline-button" onClick={() => setCircleDialog({ circle: selected, mode: 'rename' })}>Rename</button>
                  <button type="button" className="danger-button" onClick={removeCircle}><Trash2 size={15} /> Delete</button>
                </>
              ) : (
                <button type="button" className="danger-button" onClick={leave}><UserMinus size={15} /> Leave</button>
              )}
            </div>
          </header>

          {loading && !detail ? <div className="content-state compact"><Users className="spin" /> Loading circle…</div> : null}

          <div className="member-grid">
            {(detail?.members || []).map((member) => (
              <article key={member.user_id} className="member-card">
                <span style={{ background: colorFor(member.name) }}>{initialsFor(member.name)}</span>
                <div>
                  <strong>{member.name}{member.role === 'owner' ? <Crown size={13} /> : null}</strong>
                  <small>{member.email}</small>
                </div>
                <i>{member.role === 'owner' ? 'Owner' : 'Member'}</i>
              </article>
            ))}
          </div>

          <div className="shared-stories-head">
            <div><span className="eyebrow">SHARED WITH THIS CIRCLE</span><h3>Family stories</h3></div>
            <button type="button" className="outline-button" onClick={() => setShareOpen(true)}><MailPlus size={15} /> Share one</button>
          </div>

          {sharedStories.length ? (
            <div className="shared-story-grid">
              {sharedStories.map((story) => (
                <article key={story.id} className="shared-story-card">
                  <span><BookOpen size={19} /></span>
                  <div><strong>{story.title}</strong><small>{story.child} · shared by {story.shared_by_name}</small></div>
                </article>
              ))}
            </div>
          ) : (
            <div className="content-state compact"><ShieldCheck size={20} /> <span>No stories shared here yet. Share one of your stories with the circle.</span></div>
          )}
        </section>
      ) : null}

      {circleDialog ? <CircleDialog circle={circleDialog.circle} onSave={saveCircle} onClose={() => setCircleDialog(null)} /> : null}
      {inviteOpen && selected ? <InviteDialog circle={selected} onSave={sendInvite} onClose={() => setInviteOpen(false)} /> : null}
      {shareOpen && selected ? <ShareStoryDialog circle={selected} stories={stories} onShare={shareStoryToCircle} onClose={() => setShareOpen(false)} /> : null}
    </div>
  )
}
