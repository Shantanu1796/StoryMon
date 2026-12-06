import { useCallback, useEffect, useState } from 'react'
import { Images, LoaderCircle, Plus, Search } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import {
  bulkPhotos, createAlbum, deleteAlbum, deletePhoto, getUsage, listAlbums, listPhotos,
  renameAlbum, updatePhoto, uploadPhoto,
} from '../api/photos'
import { AlbumDialog } from '../components/photos/AlbumDialog'
import { AlbumRail } from '../components/photos/AlbumRail'
import { BulkBar } from '../components/photos/BulkBar'
import { PhotoCard } from '../components/photos/PhotoCard'
import { PhotoDetailModal } from '../components/photos/PhotoDetailModal'
import { UploadDropzone } from '../components/photos/UploadDropzone'

const PAGE_SIZE = 50
const emptyFilters = { album: 'all', q: '', favorite: false, dateFrom: '', dateTo: '', sort: 'newest' }

export function PhotoVault() {
  const { token } = useAuth()
  const toast = useToast()
  const [filters, setFilters] = useState(emptyFilters)
  const [search, setSearch] = useState('')
  const [photos, setPhotos] = useState([])
  const [albums, setAlbums] = useState([])
  const [unfiledCount, setUnfiledCount] = useState(0)
  const [usage, setUsage] = useState({ used: 0, limit: 500 })
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [selected, setSelected] = useState(() => new Set())
  const [detail, setDetail] = useState(null)
  const [albumDialog, setAlbumDialog] = useState(null)
  const [uploading, setUploading] = useState([])
  const [uploadError, setUploadError] = useState('')

  useEffect(() => {
    const id = window.setTimeout(() => setFilters((current) => ({ ...current, q: search.trim() })), 300)
    return () => window.clearTimeout(id)
  }, [search])

  useEffect(() => { setSelected(new Set()) }, [filters])

  const query = useCallback((offset) => {
    const params = { limit: PAGE_SIZE, offset, sort: filters.sort }
    if (filters.q) params.q = filters.q
    if (filters.album === 'unfiled') params.album_id = 'unfiled'
    else if (filters.album !== 'all' && filters.album !== 'favorites') params.album_id = filters.album
    if (filters.favorite || filters.album === 'favorites') params.favorite = true
    if (filters.dateFrom) params.date_from = filters.dateFrom
    if (filters.dateTo) params.date_to = filters.dateTo
    return params
  }, [filters])

  const refresh = useCallback(async () => {
    if (!token) return
    setLoading(true)
    setError('')
    try {
      const [page, albumData, usageData] = await Promise.all([
        listPhotos(token, query(0)),
        listAlbums(token),
        getUsage(token),
      ])
      setPhotos(page.items)
      setTotal(page.total)
      setAlbums(albumData.items)
      setUnfiledCount(albumData.unfiled_count)
      setUsage(usageData)
    } catch (requestError) {
      setError(requestError.message)
      toast.error(requestError.message)
    } finally {
      setLoading(false)
    }
  }, [token, query, toast])

  useEffect(() => { refresh() }, [refresh])

  const loadMore = async () => {
    if (!token || loading) return
    setLoading(true)
    try {
      const page = await listPhotos(token, query(photos.length))
      setPhotos((current) => [...current, ...page.items])
      setTotal(page.total)
    } catch (requestError) {
      setError(requestError.message)
      toast.error(requestError.message)
    } finally {
      setLoading(false)
    }
  }

  const toggleSelected = (id) => {
    setSelected((current) => {
      const next = new Set(current)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })
  }

  const toggleFavorite = async (photo) => {
    setPhotos((current) => current.map((item) => item.id === photo.id ? { ...item, favorite: !item.favorite } : item))
    try {
      await updatePhoto(token, photo.id, { favorite: !photo.favorite })
      toast.success(photo.favorite ? 'Removed from favorites.' : 'Added to favorites.')
    } catch (requestError) {
      setPhotos((current) => current.map((item) => item.id === photo.id ? { ...item, favorite: photo.favorite } : item))
      setError(requestError.message)
      toast.error(requestError.message)
    }
  }

  const handleFiles = async (fileList) => {
    if (!token) return
    const files = Array.from(fileList)
    if (!files.length) return
    setUploadError('')
    const queue = files.map((file) => ({ name: file.name, progress: 0, status: 'waiting' }))
    setUploading(queue)
    let failed = 0
    const update = (index, patch) => setUploading((current) => current.map((item, i) => i === index ? { ...item, ...patch } : item))
    for (let start = 0; start < files.length; start += 3) {
      await Promise.all(files.slice(start, start + 3).map(async (file, offset) => {
        const index = start + offset
        if (file.size > 10 * 1024 * 1024) {
          failed += 1
          update(index, { status: 'error', message: 'Larger than 10 MB' })
          return
        }
        const form = new FormData()
        form.append('file', file)
        if (filters.album !== 'all' && filters.album !== 'favorites' && filters.album !== 'unfiled') {
          form.append('album_id', filters.album)
        }
        update(index, { status: 'uploading' })
        try {
          await uploadPhoto(token, form, (progress) => update(index, { progress }))
          update(index, { status: 'done', progress: 100 })
        } catch (requestError) {
          failed += 1
          update(index, { status: 'error', message: requestError.message })
          setUploadError(requestError.message)
        }
      }))
    }
    setUploading((current) => current.filter((item) => item.status !== 'done'))
    const added = files.length - failed
    if (added > 0) toast.success(`${added} photo${added === 1 ? '' : 's'} added to your vault.`)
    if (failed > 0) toast.error(`${failed} photo${failed === 1 ? '' : 's'} could not be added.`)
    await refresh()
  }

  const handleBulk = async (action, albumId = null) => {
    if (!token || !selected.size) return
    const count = selected.size
    try {
      await bulkPhotos(token, { ids: [...selected], action, album_id: action === 'move' ? albumId : undefined })
      setSelected(new Set())
      const labels = { move: 'moved', favorite: 'favorited', unfavorite: 'unfavorited', delete: 'deleted' }
      toast.success(`${count} photo${count === 1 ? '' : 's'} ${labels[action] || 'updated'}.`)
      await refresh()
    } catch (requestError) {
      setError(requestError.message)
      toast.error(requestError.message)
    }
  }

  const saveAlbum = async (name) => {
    try {
      if (albumDialog?.album) {
        await renameAlbum(token, albumDialog.album.id, name)
        toast.success('Album renamed.')
      } else {
        await createAlbum(token, name)
        toast.success('Album created.')
      }
      setAlbumDialog(null)
      await refresh()
    } catch (requestError) {
      setError(requestError.message)
      toast.error(requestError.message)
    }
  }

  const removeAlbum = async (album) => {
    if (!window.confirm(`Delete “${album.name}”? Its photos will move to Unfiled.`)) return
    try {
      await deleteAlbum(token, album.id)
      toast.success(`“${album.name}” deleted. Its photos are now unfiled.`)
      if (filters.album === album.id) setFilters((current) => ({ ...current, album: 'all' }))
      await refresh()
    } catch (requestError) {
      setError(requestError.message)
      toast.error(requestError.message)
    }
  }

  const savePhoto = async (id, updates) => {
    const updated = await updatePhoto(token, id, updates)
    setDetail(updated)
    toast.success('Photo details saved.')
    await refresh()
    return updated
  }

  const removePhoto = async (id) => {
    await deletePhoto(token, id)
    setDetail(null)
    setSelected((current) => { const next = new Set(current); next.delete(id); return next })
    toast.success('Photo deleted.')
    await refresh()
  }

  const activeAlbum = albums.find((album) => album.id === filters.album) || null
  const headerTitle = filters.album === 'all' ? 'All photos' : filters.album === 'favorites' ? 'Favorites' : filters.album === 'unfiled' ? 'Unfiled' : activeAlbum?.name || 'Photo Vault'

  return (
    <div className="page vault-page">
      <header className="vault-head">
        <div>
          <span className="eyebrow">PRIVATE PHOTO REPOSITORY</span>
          <h1>{headerTitle}</h1>
          <p>{usage.used} of {usage.limit} photos used · only you can see these images.</p>
        </div>
        <button type="button" className="primary-button" onClick={() => document.getElementById('vault-upload')?.click()}>
          <Plus size={17} /> Add photos
        </button>
      </header>

      <UploadDropzone onFiles={handleFiles} inputId="vault-upload" />
      {uploading.length ? (
        <div className="upload-queue" aria-live="polite">
          {uploading.map((item, index) => (
            <div key={`${item.name}-${index}`} className={item.status === 'error' ? 'upload-row error' : 'upload-row'}>
              <span>{item.name}</span>
              <small>{item.status === 'done' ? 'Done' : item.status === 'error' ? item.message : `${item.progress}%`}</small>
              <div className="upload-track"><i style={{ width: `${item.progress}%` }} /></div>
            </div>
          ))}
        </div>
      ) : null}
      {uploadError ? <div className="form-error" role="alert">{uploadError}</div> : null}
      {error ? <div className="form-error" role="alert">{error}</div> : null}

      <div className="vault-toolbar">
        <label className="vault-search"><Search size={16} /><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search captions, tags, places…" /></label>
        <button type="button" className={filters.favorite || filters.album === 'favorites' ? 'vault-filter active' : 'vault-filter'} onClick={() => setFilters((current) => ({ ...current, favorite: !current.favorite, album: current.album === 'favorites' ? 'all' : current.album }))}>Favorites</button>
        <label className="vault-date">From <input type="date" value={filters.dateFrom} onChange={(event) => setFilters((current) => ({ ...current, dateFrom: event.target.value }))} /></label>
        <label className="vault-date">To <input type="date" value={filters.dateTo} onChange={(event) => setFilters((current) => ({ ...current, dateTo: event.target.value }))} /></label>
        <select value={filters.sort} onChange={(event) => setFilters((current) => ({ ...current, sort: event.target.value }))} aria-label="Sort photos">
          <option value="newest">Newest first</option>
          <option value="oldest">Oldest first</option>
          <option value="taken">Date taken</option>
        </select>
        <button type="button" className="vault-clear" onClick={() => { setSearch(''); setFilters(emptyFilters) }}>Clear</button>
      </div>

      <AlbumRail
        albums={albums}
        unfiledCount={unfiledCount}
        selected={filters.album}
        onSelect={(album) => setFilters((current) => ({ ...current, album, favorite: album === 'favorites' }))}
        onNew={() => setAlbumDialog({ mode: 'create' })}
        onRename={(album) => setAlbumDialog({ mode: 'rename', album })}
        onDelete={removeAlbum}
      />

      {selected.size ? <BulkBar count={selected.size} albums={albums} onMove={(albumId) => handleBulk('move', albumId)} onFavorite={() => handleBulk('favorite')} onUnfavorite={() => handleBulk('unfavorite')} onDelete={() => { if (window.confirm(`Delete ${selected.size} photos?`)) handleBulk('delete') }} onClear={() => setSelected(new Set())} /> : null}

      {loading && !photos.length ? <div className="content-state"><LoaderCircle className="spin" /> Loading photos…</div> : photos.length ? (
        <div className="photo-grid">
          {photos.map((photo) => (
            <PhotoCard key={photo.id} photo={photo} selected={selected.has(photo.id)} onToggle={() => toggleSelected(photo.id)} onOpen={() => setDetail(photo)} onFavorite={() => toggleFavorite(photo)} />
          ))}
        </div>
      ) : (
        <div className="content-state">
          <Images size={30} />
          <strong>{filters.q || filters.favorite || filters.album !== 'all' ? 'No photos match these filters.' : 'Your vault is empty.'}</strong>
          <span>{filters.q || filters.favorite || filters.album !== 'all' ? 'Try clearing the search or filters.' : 'Add your first photos and they will appear here.'}</span>
        </div>
      )}

      {photos.length < total ? <button type="button" className="outline-button vault-more" onClick={loadMore} disabled={loading}>{loading ? 'Loading…' : 'Load more'}</button> : null}

      {detail ? <PhotoDetailModal photo={detail} albums={albums} onClose={() => setDetail(null)} onSave={savePhoto} onDelete={removePhoto} /> : null}
      {albumDialog ? <AlbumDialog album={albumDialog.album} onSave={saveAlbum} onClose={() => setAlbumDialog(null)} /> : null}
    </div>
  )
}
