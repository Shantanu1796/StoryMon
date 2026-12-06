import { useCallback, useEffect, useMemo, useState } from 'react'
import { listCircles } from './api/family'
import { createStory, listStories } from './api/stories'
import { createStorybook, listStorybooks } from './api/storybooks'
import { ShareModal } from './components/ShareModal'
import { Sidebar } from './components/Sidebar'
import { Topbar } from './components/Topbar'
import { useAuth } from './context/AuthContext'
import { AcceptInvite } from './pages/AcceptInvite'
import { AuthPage } from './pages/Auth'
import { CreateStory } from './pages/CreateStory'
import { Family } from './pages/Family'
import { ForgotPassword } from './pages/ForgotPassword'
import { Home } from './pages/Home'
import { Library } from './pages/Library'
import { PhotoVault } from './pages/PhotoVault'
import { ResetPassword } from './pages/ResetPassword'
import { StorybookReader } from './pages/StorybookReader'
import { StorybookStudio } from './pages/StorybookStudio'
import { VerifyEmail } from './pages/VerifyEmail'

const colors = ['#ff8f72', '#7bcbb8', '#ffc85a', '#9486ee']

function toAppStory(story) {
  const date = new Date(story.created_at)
  return {
    ...story,
    progress: story.status === 'ready' ? 100 : 64,
    time: Number.isNaN(date.valueOf())
      ? 'Recently'
      : date.toLocaleDateString(undefined, { month: 'short', day: 'numeric' }),
  }
}
function toAppUser(user) {
  const initials = user.name
    .split(/\s+/)
    .map((part) => part[0])
    .join('')
    .slice(0, 2)
    .toUpperCase()
  return { ...user, role: 'Parent', initials, color: colors[user.name.length % colors.length] }
}

function AppShell() {
  const { token, user: authUser, loading: authLoading, logout } = useAuth()
  const [page, setPage] = useState('home')
  const [menuOpen, setMenuOpen] = useState(false)
  const [shareStory, setShareStory] = useState(null)
  const [stories, setStories] = useState([])
  const [storiesLoading, setStoriesLoading] = useState(false)
  const [circles, setCircles] = useState([])
  const [storybooks, setStorybooks] = useState([])
  const [storybookId, setStorybookId] = useState(null)
  const [notice, setNotice] = useState('')

  const refreshCircles = useCallback(async () => {
    if (!token) {
      setCircles([])
      return
    }
    try {
      setCircles(await listCircles(token))
    } catch (error) {
      setNotice(error.message)
    }
  }, [token])

  useEffect(() => { refreshCircles() }, [refreshCircles])

  const refreshStorybooks = useCallback(async () => {
    if (!token) {
      setStorybooks([])
      return
    }
    try {
      setStorybooks(await listStorybooks(token))
    } catch {
      // Storybook listing is non-critical for the shell.
    }
  }, [token])

  useEffect(() => { refreshStorybooks() }, [refreshStorybooks, page])

  useEffect(() => {
    if (!token) return undefined
    const timer = setInterval(refreshStorybooks, 5000)
    return () => clearInterval(timer)
  }, [token, refreshStorybooks])

  useEffect(() => {
    if (!token) return
    let active = true
    setStoriesLoading(true)
    listStories(token)
      .then((items) => { if (active) setStories(items.map(toAppStory)) })
      .catch((error) => { if (active) setNotice(error.message) })
      .finally(() => { if (active) setStoriesLoading(false) })
    return () => { active = false }
  }, [token])

  const user = useMemo(() => authUser ? toAppUser(authUser) : null, [authUser])

  if (authLoading) {
    return <div className="app-loading"><div className="loading-sprout">✦</div><span>Waking Story Sprout…</span></div>
  }
  if (!authUser) return <AuthPage />

  const finishStory = async (storyDraft) => {
    const savedStory = toAppStory(await createStory(token, storyDraft))
    setStories((current) => [savedStory, ...current])
    const storybook = await createStorybook(token, savedStory.id)
    setStorybookId(storybook.id)
    setPage('studio')
    return savedStory
  }

  const content = page === 'photos'
    ? <PhotoVault />
    : page === 'create'
      ? <CreateStory onDone={finishStory} />
      : page === 'studio'
        ? <StorybookStudio storybookId={storybookId} onBack={() => { refreshStorybooks(); setPage('library') }} onRead={(id) => { setStorybookId(id); setPage('reader') }} />
        : page === 'reader'
          ? <StorybookReader storybookId={storybookId} onBack={() => setPage('studio')} />
          : page === 'library'
            ? <Library stories={stories} storybooks={storybooks} loading={storiesLoading} onShare={setShareStory} setPage={setPage} onOpenStorybook={(book) => { setStorybookId(book.id); setPage(book.status === 'completed' ? 'reader' : 'studio') }} />
            : page === 'family'
              ? <Family circles={circles} stories={stories} refreshCircles={refreshCircles} />
              : <Home user={user} stories={stories.slice(0, 3)} loading={storiesLoading} setPage={setPage} onShare={setShareStory} />

  return (
    <div className="app-shell">
      <div className={menuOpen ? 'sidebar-wrap open' : 'sidebar-wrap'} onClick={() => setMenuOpen(false)}>
        <div onClick={(event) => event.stopPropagation()}>
          <Sidebar
            page={page}
            setPage={(next) => { setPage(next); setMenuOpen(false) }}
            user={user}
            onLogout={logout}
          />
        </div>
      </div>
      <Topbar user={user} onMenu={() => setMenuOpen(true)} />
      {notice ? <div className="app-notice" role="alert"><span>{notice}</span><button onClick={() => setNotice('')} aria-label="Dismiss message">×</button></div> : null}
      <div className="main-content">{content}</div>
      <ShareModal story={shareStory} circles={circles} onClose={() => setShareStory(null)} />
    </div>
  )
}

function normalizePath(pathname) {
  const trimmed = pathname.replace(/\/+$/, '')
  return trimmed || '/'
}

export default function Root() {
  const path = normalizePath(window.location.pathname)
  if (path === '/accept-invite') return <AcceptInvite />
  if (path === '/verify-email') return <VerifyEmail />
  if (path === '/forgot-password') return <ForgotPassword />
  if (path === '/reset-password') return <ResetPassword />
  return <AppShell />
}
