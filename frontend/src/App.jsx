import { useState } from 'react'
import { Sidebar } from './components/Sidebar'
import { Topbar } from './components/Topbar'
import { ShareModal } from './components/ShareModal'
import { users, stories as initialStories } from './data'
import { Home } from './pages/Home'
import { CreateStory } from './pages/CreateStory'
import { Library } from './pages/Library'
import { Plans } from './pages/Plans'
import { Family } from './pages/Family'
import { Features } from './pages/Features'

export default function App() {
  const [page, setPage] = useState('home')
  const [menuOpen, setMenuOpen] = useState(false)
  const [shareStory, setShareStory] = useState(null)
  const [stories, setStories] = useState(initialStories)
  const user = users[0]
  const finishStory = () => {
    setStories((old) => [{ id: Date.now(), title: 'Aarav & the Whispering Mango Tree', child: 'Aarav', theme: 'Enchanted Forest', time: 'Just now', cover: 'forest', progress: 100 }, ...old])
    setPage('library')
  }
  const content = page === 'create' ? <CreateStory onDone={finishStory} /> : page === 'library' ? <Library stories={stories} onShare={setShareStory} setPage={setPage} /> : page === 'features' ? <Features /> : page === 'plans' ? <Plans /> : page === 'family' ? <Family users={users} /> : <Home user={user} stories={stories.slice(0, 3)} setPage={setPage} onShare={setShareStory} />
  return <div className="app-shell"><div className={menuOpen ? 'sidebar-wrap open' : 'sidebar-wrap'} onClick={() => setMenuOpen(false)}><div onClick={(event) => event.stopPropagation()}><Sidebar page={page} setPage={(next) => { setPage(next); setMenuOpen(false) }} user={user} /></div></div><Topbar user={user} onMenu={() => setMenuOpen(true)} /><div className="main-content">{content}</div><ShareModal story={shareStory} users={users} onClose={() => setShareStory(null)} /></div>
}
