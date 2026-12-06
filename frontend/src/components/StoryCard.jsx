import { BookOpen, Film, LoaderCircle, MoreHorizontal, Send } from 'lucide-react'

const coverArt = {
  moon: '🌙',
  space: '🪐',
  forest: '🌳',
  ocean: '🐋',
  castle: '🏰',
}

export function StoryCard({ story, book, onRead, onShare }) {
  const art = coverArt[story.cover] || '✨'
  const generating = book && ['queued', 'running'].includes(book.status)
  const readLabel = book ? (book.status === 'completed' ? 'Read' : 'Studio') : 'Read'
  return (
    <article className="story-card">
      <div className={`book-cover ${story.cover}`}>
        <span>{art}</span><small>A STORYMON ORIGINAL</small><strong>{story.title}</strong>
        {generating ? <div className="draft-badge"><LoaderCircle size={11} className="spin" /> Illustrating…</div> : null}
      </div>
      <div className="story-meta">
        <div><h3>{story.title}</h3><p>{story.theme} · {story.time}</p></div>
        <button className="icon-button" aria-label="More options"><MoreHorizontal size={20} /></button>
      </div>
      <div className="story-actions">
        <button onClick={book ? onRead : undefined} disabled={!book}><BookOpen size={16} /> {readLabel}</button>
        <button><Film size={16} /> Watch</button>
        <button onClick={() => onShare(story)}><Send size={16} /> Send</button>
      </div>
    </article>
  )
}
