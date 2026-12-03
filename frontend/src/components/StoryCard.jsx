import { BookOpen, Film, MoreHorizontal, Send } from 'lucide-react'

const coverArt = {
  moon: ['🌙', 'Milo & the', 'Moon Garden'],
  forest: ['🌳', 'The Mango', 'Tree Secret'],
  ocean: ['🐋', 'Luna Saves', 'the Sea'],
}

export function StoryCard({ story, onShare }) {
  const art = coverArt[story.cover]
  return (
    <article className="story-card">
      <div className={`book-cover ${story.cover}`}>
        <span>{art[0]}</span><small>A STORYMON ORIGINAL</small><strong>{art[1]}<br />{art[2]}</strong>
        {story.progress < 100 ? <div className="draft-badge">Generating {story.progress}%</div> : null}
      </div>
      <div className="story-meta">
        <div><h3>{story.title}</h3><p>{story.theme} · {story.time}</p></div>
        <button className="icon-button" aria-label="More options"><MoreHorizontal size={20} /></button>
      </div>
      <div className="story-actions">
        <button><BookOpen size={16} /> Read</button>
        <button><Film size={16} /> Watch</button>
        <button onClick={() => onShare(story)}><Send size={16} /> Send</button>
      </div>
    </article>
  )
}
