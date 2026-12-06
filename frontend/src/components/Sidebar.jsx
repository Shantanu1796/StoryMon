import { BookOpen, Home, Images, LogOut, Plus, Users } from 'lucide-react'
import { Logo } from './Logo'

const items = [
  ['home', Home, 'Home'],
  ['create', Plus, 'Create a story'],
  ['library', BookOpen, 'My stories'],
  ['photos', Images, 'Photo Vault'],
  ['family', Users, 'Family circle'],
]

export function Sidebar({ page, setPage, user, onLogout }) {
  return (
    <aside className="sidebar">
      <Logo />
      <nav aria-label="Main navigation">
        {items.map(([id, Icon, label]) => (
          <button key={id} className={page === id ? 'nav-item active' : 'nav-item'} onClick={() => setPage(id)}>
            <Icon size={19} strokeWidth={2.2} /><span>{label}</span>
          </button>
        ))}
      </nav>
      <div className="profile-chip">
        <span style={{ background: user.color }}>{user.initials}</span>
        <div><strong>{user.name}</strong><small>{user.role}</small></div>
        <button onClick={onLogout} aria-label="Log out" title="Log out"><LogOut size={17} /></button>
      </div>
    </aside>
  )
}
