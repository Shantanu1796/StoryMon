import { Bell, Menu, Sparkles } from 'lucide-react'
import { Logo } from './Logo'

export function Topbar({ user, onMenu }) {
  return (
    <header className="topbar">
      <button className="icon-button mobile-menu" onClick={onMenu} aria-label="Open menu"><Menu size={22} /></button>
      <Logo compact />
      <div className="topbar-actions">
        <span className="spark-balance"><Sparkles size={15} /> 2 sparks</span>
        <button className="icon-button" aria-label="Notifications"><Bell size={19} /><i /></button>
        <span className="mini-avatar" style={{ background: user.color }}>{user.initials}</span>
      </div>
    </header>
  )
}
