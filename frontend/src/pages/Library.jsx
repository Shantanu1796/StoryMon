import { Search } from 'lucide-react'
import { useState } from 'react'
import { StoryCard } from '../components/StoryCard'

export function Library({ stories, onShare, setPage }) {
  const [query, setQuery] = useState('')
  const filtered = stories.filter((story) => story.title.toLowerCase().includes(query.toLowerCase()))
  return <div className="page library-page"><div className="library-head"><div><span className="eyebrow">FAMILY BOOKSHELF</span><h1>Stories made from your moments.</h1><p>Read them again, watch the magic, or send one to someone you love.</p></div><button className="primary-button" onClick={() => setPage('create')}>＋ New story</button></div><label className="search-box"><Search size={18} /><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Find a story…" /></label><div className="story-grid">{filtered.map((story) => <StoryCard key={story.id} story={story} onShare={onShare} />)}</div></div>
}
