import { Sparkles } from 'lucide-react'

export function AgentOrb({ small = false, thinking = false }) {
  return (
    <div className={`agent-orb ${small ? 'small' : ''} ${thinking ? 'thinking' : ''}`} aria-label="Story Sprout agent">
      <div className="orbit orbit-one"><i /></div>
      <div className="orbit orbit-two"><i /></div>
      <div className="orb-core"><Sparkles size={small ? 18 : 28} fill="currentColor" /></div>
    </div>
  )
}
