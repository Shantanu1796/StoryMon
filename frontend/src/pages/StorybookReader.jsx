import { ArrowLeft, BookOpen, Download, LoaderCircle } from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import { useAuth } from '../context/AuthContext'
import { downloadStorybookPdf, getStorybook, storybookMediaUrl } from '../api/storybooks'

export function StorybookReader({ storybookId, onBack }) {
  const { token } = useAuth()
  const [book, setBook] = useState(null)
  const [error, setError] = useState('')
  const [downloading, setDownloading] = useState(false)
  const [downloadError, setDownloadError] = useState('')

  useEffect(() => {
    if (!token || !storybookId) return undefined
    let active = true
    getStorybook(token, storybookId)
      .then((detail) => { if (active) setBook(detail) })
      .catch((requestError) => { if (active) setError(requestError.message) })
    return () => { active = false }
  }, [token, storybookId])

  const pages = useMemo(
    () => [...(book?.pages || [])].sort((a, b) => a.page_number - b.page_number),
    [book?.pages],
  )
  const cover = pages.find((page) => page.page_number === book?.cover_page_number) || pages[0]

  const download = async () => {
    if (!token || !book) return
    setDownloading(true)
    setDownloadError('')
    try {
      await downloadStorybookPdf(token, book.id, book.title)
    } catch (requestError) {
      setDownloadError(requestError.message)
    } finally {
      setDownloading(false)
    }
  }

  if (error) {
    return (
      <div className="page reader-page">
        <button className="back-button" onClick={onBack}><ArrowLeft size={17} /> Back</button>
        <div className="form-error" role="alert">{error}</div>
      </div>
    )
  }

  if (!book) {
    return (
      <div className="page reader-page">
        <div className="content-state"><LoaderCircle className="spin" /> Opening your storybook…</div>
      </div>
    )
  }

  return (
    <div className="page reader-page">
      <div className="reader-head">
        <button className="back-button" onClick={onBack}><ArrowLeft size={17} /> Back to studio</button>
        <span className="eyebrow">STORYMON ORIGINAL</span>
        <button className="primary-button reader-download" onClick={download} disabled={downloading}>
          {downloading
            ? <LoaderCircle size={16} className="spin" />
            : <Download size={16} />}
          {downloading ? 'Preparing PDF…' : 'Download PDF'}
        </button>
      </div>
      {downloadError ? <div className="form-error" role="alert">{downloadError}</div> : null}

      <header className="reader-cover">
        <div className="reader-cover-art">
          {cover?.image_url
            ? <img src={storybookMediaUrl(cover.image_url)} alt={book.title} />
            : <span><BookOpen size={42} /></span>}
        </div>
        <div>
          <h1>{book.title}</h1>
          <p>{book.summary}</p>
          <small>{book.page_count} pages · Made from your family moments</small>
        </div>
      </header>

      <div className="reader-pages">
        {pages.map((page) => (
          <article key={page.page_number} className="reader-page-card">
            <div className="reader-page-art">
              {page.image_url
                ? <img src={storybookMediaUrl(page.image_url)} alt={`Page ${page.page_number}`} />
                : <span><BookOpen size={28} /></span>}
            </div>
            <div className="reader-page-text">
              <small>PAGE {page.page_number}</small>
              <p>{page.text}</p>
            </div>
          </article>
        ))}
      </div>
    </div>
  )
}
