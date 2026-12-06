import { ArrowLeft, ArrowRight, Check, ImagePlus, Images, LoaderCircle, Sparkles, Upload, X } from 'lucide-react'
import { useEffect, useMemo, useRef, useState } from 'react'
import { AgentOrb } from '../components/AgentOrb'
import { useAuth } from '../context/AuthContext'
import { listPhotos, mediaUrl, uploadPhoto } from '../api/photos'
import { questions, themes } from '../data'

export function CreateStory({ onDone }) {
  const { token } = useAuth()
  const [step, setStep] = useState(0)
  const [photos, setPhotos] = useState([])
  const [vaultPhotos, setVaultPhotos] = useState([])
  const [libraryOpen, setLibraryOpen] = useState(false)
  const [loadingLibrary, setLoadingLibrary] = useState(false)
  const [theme, setTheme] = useState('forest')
  const [answers, setAnswers] = useState({ hero: '', people: '', place: '' })
  const [generating, setGenerating] = useState(false)
  const [error, setError] = useState('')
  const [photoError, setPhotoError] = useState('')
  const inputRef = useRef(null)
  const question = questions[step]
  const completion = Math.round((Object.values(answers).filter(Boolean).length / questions.length) * 100)
  const reasoning = useMemo(() => {
    const lines = ['Looking for a warm emotional thread…']
    if (answers.hero) lines.push(`Casting ${answers.hero.split(',')[0]} as our brave lead.`)
    if (answers.people) lines.push('Building a companion bond into the middle act.')
    if (answers.place) lines.push('Turning your special place into a magical setting.')
    if (answers.lesson) lines.push('Weaving the lesson in gently—not preaching it.')
    return lines
  }, [answers])

  useEffect(() => {
    if (!token || !libraryOpen) return
    let cancelled = false
    setLoadingLibrary(true)
    listPhotos(token, { limit: 50, sort: 'newest' })
      .then((page) => { if (!cancelled) setVaultPhotos(page.items) })
      .catch((requestError) => { if (!cancelled) setPhotoError(requestError.message) })
      .finally(() => { if (!cancelled) setLoadingLibrary(false) })
    return () => { cancelled = true }
  }, [token, libraryOpen])

  const addFiles = async (event) => {
    const files = Array.from(event.target.files || [])
    event.target.value = ''
    if (!files.length) return
    setPhotoError('')
    for (const file of files) {
      if (photos.length >= 8) break
      const form = new FormData()
      form.append('file', file)
      try {
        const uploaded = await uploadPhoto(token, form)
        setPhotos((old) => old.some((item) => item.id === uploaded.id) ? old : [...old, { id: uploaded.id, url: mediaUrl(uploaded.urls.thumb), name: uploaded.caption || file.name }].slice(0, 8))
      } catch (requestError) {
        setPhotoError(requestError.message)
      }
    }
  }

  const toggleVaultPhoto = (photo) => {
    setPhotos((old) => {
      if (old.some((item) => item.id === photo.id)) return old.filter((item) => item.id !== photo.id)
      if (old.length >= 8) return old
      return [...old, { id: photo.id, url: mediaUrl(photo.urls.thumb), name: photo.caption || photo.original_filename }]
    })
  }

  const create = async () => {
    const hero = answers.hero?.split(',')[0]?.trim()
    if (!hero) {
      setError('Tell us who the hero is before creating the story.')
      setStep(0)
      return
    }
    const selectedTheme = themes.find((item) => item.id === theme)
    setError('')
    setGenerating(true)
    try {
      await onDone({
        title: `${hero}'s ${selectedTheme.title} Adventure`,
        child: hero,
        theme: selectedTheme.title,
        cover: theme,
        answers,
        photo_ids: photos.map((photo) => photo.id),
      })
    } catch (requestError) {
      setError(requestError.message)
      setGenerating(false)
    }
  }
  return (
    <div className="page create-page">
      <div className="create-header"><div><span className="eyebrow">STORY WORKSHOP</span><h1>Let’s grow a new adventure.</h1><p>Every answer gives Story Sprout a little more magic to work with.</p></div><div className="progress-ring" style={{ '--progress': `${completion * 3.6}deg` }}><span>{completion}%</span></div></div>
      <div className="workshop-layout">
        <main className="workshop-main">
          <section className="upload-card">
            <div className="card-title"><span><ImagePlus /></span><div><h2>Add your favorite moments</h2><p>3–8 photos work beautifully. Faces, places and candid moments are best.</p></div></div>
            <button className="dropzone" onClick={() => inputRef.current?.click()}><Upload /><strong>Choose photos</strong><span>JPG or PNG · Up to 10MB each</span></button>
            <button type="button" className="vault-photo-link" onClick={() => setLibraryOpen(true)}><Images size={15} /> Choose from your vault</button>
            <input ref={inputRef} type="file" accept="image/*" multiple hidden onChange={addFiles} />
            {photoError ? <div className="form-error" role="alert">{photoError}</div> : null}
            <div className="photo-strip">
              {photos.map((photo, index) => <div key={photo.id || photo.url}><img src={photo.url} alt={photo.name} /><button onClick={() => setPhotos((old) => old.filter((_, i) => i !== index))}><X size={13} /></button></div>)}
              {photos.length === 0 ? <><div className="dummy-photo one">👦🏽</div><div className="dummy-photo two">👵🏽</div><div className="dummy-photo three">🐕</div></> : null}
            </div>
          </section>
          <section className="interview-card">
            <div className="question-count"><span>QUESTION {step + 1} OF {questions.length}</span><div>{questions.map((item, index) => <i key={item.id} className={index <= step ? 'done' : ''} />)}</div></div>
            <h2>{question.label}</h2><p>{question.hint}</p>
            <textarea value={answers[question.id] || ''} onChange={(event) => setAnswers({ ...answers, [question.id]: event.target.value })} placeholder={question.placeholder} />
            {error ? <div className="form-error" role="alert">{error}</div> : null}<div className="question-nav"><button className="back-button" disabled={step === 0} onClick={() => setStep((old) => old - 1)}><ArrowLeft size={17} /> Back</button>{step < questions.length - 1 ? <button className="primary-button" onClick={() => setStep((old) => old + 1)}>Next question <ArrowRight size={17} /></button> : <button className="primary-button" onClick={create}><Sparkles size={17} /> Create my story</button>}</div>
          </section>
          <section className="theme-card"><span className="eyebrow">CHOOSE A STORY WORLD</span><h2>Where should the adventure unfold?</h2><div className="theme-grid">{themes.map((item) => <button key={item.id} className={theme === item.id ? 'selected' : ''} onClick={() => setTheme(item.id)} style={{ '--theme': item.color }}><span>{item.icon}</span><strong>{item.title}</strong><small>{item.copy}</small>{theme === item.id ? <i><Check size={13} /></i> : null}</button>)}</div></section>
        </main>
        <aside className="agent-panel">
          <div className="agent-panel-head"><AgentOrb small thinking /><div><span>STORY SPROUT</span><strong>Imagining alongside you</strong></div></div>
          <div className="thought-stream">
            {reasoning.map((line, index) => <div key={line} className={index === reasoning.length - 1 ? 'active' : ''}><i>{index === reasoning.length - 1 ? <LoaderCircle size={14} /> : <Check size={13} />}</i><p>{line}</p></div>)}
          </div>
          <div className="story-blueprint"><span>STORY BLUEPRINT</span><dl><div><dt>Hero</dt><dd>{answers.hero || 'Waiting to meet them'}</dd></div><div><dt>World</dt><dd>{themes.find((item) => item.id === theme)?.title}</dd></div><div><dt>Heart</dt><dd>{answers.lesson || 'Curiosity & family'}</dd></div></dl></div>
          <p className="privacy-note">🔒 Your family photos stay private and are never used to train AI.</p>
        </aside>
      </div>
      {libraryOpen ? (
        <div className="modal-backdrop">
          <div className="picker-modal" role="dialog" aria-modal="true" aria-label="Choose photos from your vault">
            <header><div><h2>Choose from your vault</h2><p>{photos.length} of 8 selected · images stay private to your account.</p></div><button type="button" onClick={() => setLibraryOpen(false)} aria-label="Close"><X /></button></header>
            {loadingLibrary ? <div className="content-state"><LoaderCircle className="spin" /> Loading your vault…</div> : (
              <div className="picker-grid">
                {vaultPhotos.map((photo) => {
                  const active = photos.some((item) => item.id === photo.id)
                  return (
                    <button key={photo.id} type="button" className={active ? 'picker-photo active' : 'picker-photo'} onClick={() => toggleVaultPhoto(photo)}>
                      <img src={mediaUrl(photo.urls.thumb)} alt={photo.caption || photo.original_filename} />
                      {active ? <span><Check size={11} /> Selected</span> : null}
                    </button>
                  )
                })}
                {!vaultPhotos.length ? <div className="picker-empty">Your vault is empty. Add photos from the Photo Vault page first.</div> : null}
              </div>
            )}
            <footer><button type="button" className="primary-button" onClick={() => setLibraryOpen(false)}>Done</button></footer>
          </div>
        </div>
      ) : null}
      {generating ? <div className="generating-overlay"><AgentOrb thinking /><span className="eyebrow">STORY SPROUT IS CREATING</span><h2>Finding the magic in your memories…</h2><div className="generation-steps"><span className="done">Reading your moments</span><span className="active">Writing the adventure</span><span>Painting every page</span><span>Directing your mini-film</span></div></div> : null}
    </div>
  )
}
