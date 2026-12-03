import { MailPlus, ShieldCheck, Users } from 'lucide-react'

export function Family({ users }) {
  return <div className="page family-page"><div className="family-intro"><span className="eyebrow">YOUR SAFE SHARING CIRCLE</span><h1>Stories belong with family.</h1><p>Add the people you trust, then send a new storybook or video in one tap.</p></div><div className="family-grid">{users.map((user) => <article key={user.id}><span style={{ background: user.color }}>{user.initials}</span><h2>{user.name}</h2><p>{user.role}</p><small><ShieldCheck size={14} /> Trusted circle</small></article>)}<button className="invite-card"><MailPlus /><strong>Invite someone</strong><span>Send a private family invite</span></button></div><div className="group-card"><span><Users /></span><div><strong>Sunday cousins</strong><p>8 family members · Storybooks and videos</p></div><button>Manage group</button></div></div>
}
