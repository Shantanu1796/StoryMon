import { ArrowRight, Camera, Plus, Sparkles } from 'lucide-react'
import { AgentOrb } from '../components/AgentOrb'
import { StoryCard } from '../components/StoryCard'

export function Home({ user, stories, loading, setPage, onShare }) {
  return (
    <div className="page home-page">
      <section className="welcome-row">
        <div><span className="eyebrow">THURSDAY, 3 DECEMBER</span><h1>Good evening, {user.name}. <em>Ready to wonder?</em></h1><p>Your family’s next favorite story is hiding in your camera roll.</p></div>
        <div className="tiny-agent"><AgentOrb small /><div><strong>Story Sprout is awake</strong><span>Ready when imagination strikes</span></div></div>
      </section>
      <section className="hero-workshop">
        <div className="hero-copy">
          <span className="hand-label"><Sparkles size={15} /> NEW STORY WORKSHOP</span>
          <h2>Turn today’s little moments into <span>forever stories.</span></h2>
          <p>Add a few family photos. Tell Story Sprout what matters. We’ll weave them into a keepsake book and a cinematic mini-film.</p>
          <button className="primary-button" onClick={() => setPage('create')}><Plus size={20} /> Begin a new story</button>
          <small>No writing skills needed · About 4 minutes</small>
        </div>
        <div className="hero-scene" aria-hidden="true">
          <div className="paper-cloud cloud-a" /><div className="paper-cloud cloud-b" />
          <div className="floating-photo photo-one"><div>👧🏽</div><span>Our hero</span></div>
          <div className="floating-photo photo-two"><div>🏡</div><span>A special place</span></div>
          <AgentOrb />
          <div className="magic-line line-one" /><div className="magic-line line-two" />
          <span className="floating-star star-a">✦</span><span className="floating-star star-b">✧</span><span className="floating-star star-c">★</span>
          <div className="mini-book"><span>THE GREAT<br /><b>MANGO<br />MYSTERY</b></span><i>🌳</i></div>
        </div>
      </section>
      <section className="section-head"><div><span className="eyebrow">YOUR BOOKSHELF</span><h2>Stories you’ve made together</h2></div><button onClick={() => setPage('library')}>See all stories <ArrowRight size={17} /></button></section>
      {loading ? <div className="content-state compact">Loading your stories…</div> : stories.length ? <div className="story-grid">{stories.map((story) => <StoryCard key={story.id} story={story} onShare={onShare} />)}</div> : <div className="content-state compact"><strong>No stories yet—your first one starts with a photo.</strong><button onClick={() => setPage('create')}>Begin a story</button></div>}
      <section className="memory-prompt"><Camera size={28} /><div><strong>A memory worth keeping?</strong><span>Pick 3–8 photos from a recent day and let Story Sprout find the adventure inside.</span></div><button onClick={() => setPage('create')}>Make it a story</button></section>
    </div>
  )
}
