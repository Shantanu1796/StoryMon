import { CheckSquare, Heart, Square } from 'lucide-react'
import { mediaUrl } from '../../api/photos'

export function PhotoCard({ photo, selected, onToggle, onOpen, onFavorite }) {
  return (
    <article className={selected ? 'photo-card selected' : 'photo-card'}>
      <button type="button" className="photo-open" onClick={onOpen} aria-label={`Open ${photo.original_filename}`}>
        <img src={mediaUrl(photo.urls.thumb)} alt={photo.caption || photo.original_filename} loading="lazy" />
      </button>
      <button
        type="button"
        className={photo.favorite ? 'photo-fav active' : 'photo-fav'}
        onClick={(event) => { event.stopPropagation(); onFavorite() }}
        aria-label={photo.favorite ? 'Remove favorite' : 'Add favorite'}
      >
        <Heart size={16} fill={photo.favorite ? 'currentColor' : 'none'} />
      </button>
      <button
        type="button"
        className="photo-select"
        onClick={(event) => { event.stopPropagation(); onToggle() }}
        aria-label={selected ? 'Deselect photo' : 'Select photo'}
      >
        {selected ? <CheckSquare size={18} /> : <Square size={18} />}
      </button>
      <div className="photo-meta">
        <strong>{photo.caption || photo.original_filename}</strong>
        <small>{photo.album ? photo.album.name : 'Unfiled'}</small>
      </div>
    </article>
  )
}
