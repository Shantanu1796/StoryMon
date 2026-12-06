import { Search } from 'lucide-react'
import { useMemo, useState } from 'react'
import { StoryCard } from '../components/StoryCard'

export function Library({ stories, storybooks = [], loading, onShare, setPage, onOpenStorybook }) {
  const [query, setQuery] = useState('')
  const bookByStory = useMemo(() => {
    const map = {}
    storybooks.forEach((book) => {
      if (!map[book.story_id]) map[book.story_id] = book
    })
    return map
  }, [storybooks])
  const filtered = stories.filter((story) => story.title.toLowerCase().includes(query.toLowerCase()))
  return <div className="page library-page"><div className="library-head"><div><span className="eyebrow">FAMILY BOOKSHELF</span><h1>Stories made from your moments.</h1><p>Read them again, watch the magic, or send one to someone you love.</p></div><button className="primary-button" onClick={() => setPage('create')}>＋ New story</button></div><label className="search-box"><Search size={18} /><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Find a story…" /></label>{loading ? <div className="content-state">Loading your bookshelf…</div> : filtered.length ? <div className="story-grid">{filtered.map((story) => { const book = bookByStory[story.id]; return <StoryCard key={story.id} story={story} book={book} onRead={() => book && onOpenStorybook?.(book)} onShare={onShare} /> })}</div> : <div className="content-state"><strong>{query ? 'No stories match that search.' : 'Your bookshelf is ready for its first adventure.'}</strong><span>{query ? 'Try a different title or character name.' : 'Choose a few family moments and Story Sprout will help shape them.'}</span>{!query ? <button className="primary-button" onClick={() => setPage('create')}>Create your first story</button> : null}</div>}</div>
}
