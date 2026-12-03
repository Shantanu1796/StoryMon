import { BookOpen, Home, LayoutGrid, Plus, Sparkles, Users, WalletCards } from 'lucide-react'
import { Logo } from './Logo'

const items = [
  ['home', Home, 'Home'],
  ['create', Plus, 'Create a story'],
  ['library', BookOpen, 'My stories'],
  ['family', Users, 'Family circle'],
  ['features', LayoutGrid, 'Feature universe'],
  ['plans', WalletCards, 'Plans'],
]

export function Sidebar({ page, setPage, user }) {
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
      <div className="sidebar-agent">
        <Sparkles size={20} />
        <strong>2 story sparks</strong>
        <span>Left this month</span>
        <button onClick={() => setPage('plans')}>Get more sparks</button>
      </div>
      <div className="profile-chip">
        <span style={{ background: user.color }}>{user.initials}</span>
        <div><strong>{user.name}</strong><small>{user.role}</small></div>
        <button aria-label="Account menu">•••</button>
      </div>
    </aside>
  )
}
