import { ArrowLeft, BookOpen, Check, Download, LoaderCircle, RefreshCw, Sparkles, X } from 'lucide-react'
import { useCallback, useEffect, useMemo, useState } from 'react'
import { AgentOrb } from '../components/AgentOrb'
import { useAuth } from '../context/AuthContext'
import {
  downloadStorybookPdf,
  getStorybook,
  retryStorybook,
  storybookEventsUrl,
  storybookMediaUrl,
} from '../api/storybooks'
import { useStorybookEvents } from '../hooks/useStorybookEvents'

const ACTIVE_TYPES = new Set(['page.generating', 'tool.started', 'agent.started'])

function EventIcon({ event }) {
  if (event.type === 'storybook.completed') return <BookOpen size={13} />
  if (event.type === 'run.failed') return <X size={13} />
  if (event.type === 'page.ready' || event.type === 'tool.finished') return <Check size={13} />
  if (ACTIVE_TYPES.has(event.type)) return <LoaderCircle size={13} className="spin" />
  return <Sparkles size={13} />
}

export function StorybookStudio({ storybookId, onRead, onBack }) {
  const { token } = useAuth()
  const [book, setBook] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [downloading, setDownloading] = useState(false)
  const [eventsUrl, setEventsUrl] = useState(null)

  const refresh = useCallback(async () => {
    if (!token || !storybookId) return
    try {
      const detail = await getStorybook(token, storybookId)
      setBook(detail)
      setError('')
    } catch (requestError) {
      setError(requestError.message)
    }
  }, [token, storybookId])

  useEffect(() => {
    refresh()
  }, [refresh])

  const status = book?.status
  useEffect(() => {
    if (!status || ['completed', 'failed'].includes(status)) return undefined
    if (!book?.events_url) return undefined
    const timer = setInterval(refresh, 2500)
    return () => clearInterval(timer)
  }, [status, book?.events_url, refresh])

  useEffect(() => {
    if (!eventsUrl && book?.events_url) {
      setEventsUrl(storybookEventsUrl(book.events_url))
    }
  }, [book?.events_url, eventsUrl])

  const { events, state: streamState } = useStorybookEvents(eventsUrl, (event) => {
    if (['plan.updated', 'page.ready', 'storybook.completed', 'run.failed'].includes(event.type)) {
      refresh()
    }
  })

  const pages = useMemo(
    () => [...(book?.pages || [])].sort((a, b) => a.page_number - b.page_number),
    [book?.pages],
  )
  const readyCount = pages.filter((page) => page.status === 'ready').length
  const total = book?.page_count || pages.length || 8
  const progress = Math.round((readyCount / Math.max(total, 1)) * 100)
  const running = ['queued', 'running'].includes(book?.status)
  const failed = book?.status === 'failed'

  const retry = async () => {
    if (!token) return
    setBusy(true)
    try {
      await retryStorybook(token, storybookId)
      await refresh()
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setBusy(false)
    }
  }

  const downloadPdf = async () => {
    if (!token || !book) return
    setDownloading(true)
    setError('')
    try {
      await downloadStorybookPdf(token, book.id, book.title)
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setDownloading(false)
    }
  }

  const latest = events[events.length - 1]
  const trace = events.slice(-40)

  return (
    <div className="page studio-page">
      <div className="studio-head">
        <button className="back-button" onClick={onBack}>
          <ArrowLeft size={17} /> Back to bookshelf
        </button>
        <div className="studio-title">
          <span className="eyebrow">STORY SPROUT STUDIO</span>
          <h1>{book?.title || 'Growing your storybook…'}</h1>
          <p>{book?.summary || 'Reading your moments, choosing a path, and painting each page.'}</p>
        </div>
        <div className={`studio-status ${book?.status || 'queued'}`}>
          {running ? <LoaderCircle size={14} className="spin" /> : null}
          {book?.status === 'completed' ? <Check size={14} /> : null}
          {failed ? <X size={14} /> : null}
          <span>{book?.status || 'queued'}</span>
        </div>
      </div>

      {error ? <div className="form-error" role="alert">{error}</div> : null}

      <div className="studio-layout">
        <aside className="studio-trace">
          <div className="agent-panel-head">
            <AgentOrb small thinking={running || streamState === 'streaming'} />
            <div>
              <span>REASONING TRACE</span>
              <strong>{running ? 'Chain of thought' : failed ? 'Run stopped' : 'Run complete'}</strong>
            </div>
          </div>
          <div className="trace-stream">
            {trace.length ? (
              trace.map((event, index) => (
                <div
                  key={`${event.seq}-${event.type}-${index}`}
                  className={index === trace.length - 1 && running ? 'active' : ''}
                >
                  <i><EventIcon event={event} /></i>
                  <div>
                    <p>{event.title || event.type}</p>
                    {event.agent ? <small>{event.agent.replaceAll('_', ' ')}</small> : null}
                  </div>
                </div>
              ))
            ) : (
              <div className="trace-empty">
                <LoaderCircle size={16} className="spin" /> Connecting to the studio…
              </div>
            )}
          </div>
          {book?.style_guide ? (
            <div className="story-blueprint">
              <span>ART DIRECTION</span>
              <p>{book.style_guide}</p>
            </div>
          ) : null}
        </aside>

        <main className="studio-pages">
          <div className="studio-progress">
            <div>
              <span className="eyebrow">PROGRESS</span>
              <strong>{readyCount} of {total} pages painted</strong>
            </div>
            <div className="progress-ring" style={{ '--progress': `${progress * 3.6}deg` }}>
              <span>{progress}%</span>
            </div>
          </div>

          <div className="studio-grid">
            {pages.length
              ? pages.map((page) => (
                <article key={page.page_number} className={`studio-page-card ${page.status}`}>
                  <div className="studio-page-art">
                    {page.image_url ? (
                      <img src={storybookMediaUrl(page.image_url)} alt={`Page ${page.page_number}`} />
                    ) : (
                      <span><LoaderCircle size={20} className="spin" /></span>
                    )}
                  </div>
                  <small>PAGE {page.page_number}</small>
                  <p>{page.text || 'Painting this page…'}</p>
                </article>
              ))
              : Array.from({ length: Math.min(total, 8) }).map((_, index) => (
                <article key={index} className="studio-page-card pending">
                  <div className="studio-page-art"><span><Sparkles size={20} /></span></div>
                  <small>PAGE {index + 1}</small>
                  <p>Waiting for the art director…</p>
                </article>
              ))}
          </div>

          <div className="studio-actions">
            {book?.status === 'completed' ? (
              <>
                <button className="primary-button" onClick={() => onRead?.(book.id)}>
                  <BookOpen size={17} /> Read the storybook
                </button>
                <button className="outline-button" onClick={downloadPdf} disabled={downloading}>
                  {downloading
                    ? <LoaderCircle size={17} className="spin" />
                    : <Download size={17} />}
                  {downloading ? 'Preparing PDF…' : 'Download PDF'}
                </button>
              </>
            ) : null}
            {failed ? (
              <button className="primary-button" onClick={retry} disabled={busy}>
                <RefreshCw size={17} /> Try again
              </button>
            ) : null}
            {running && latest ? (
              <span className="studio-live">Live · {latest.title || latest.type}</span>
            ) : null}
          </div>
        </main>
      </div>
    </div>
  )
}
