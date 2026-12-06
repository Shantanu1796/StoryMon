import { Folder, Heart, Image, Inbox, Plus } from 'lucide-react'

export function AlbumRail({ albums, unfiledCount, selected, onSelect, onNew, onRename, onDelete }) {
  return (
    <div className="album-rail">
      <div className="album-chips">
        <button type="button" className={selected === 'all' ? 'album-chip active' : 'album-chip'} onClick={() => onSelect('all')}>
          <Image size={15} /> All photos
        </button>
        <button type="button" className={selected === 'favorites' ? 'album-chip active' : 'album-chip'} onClick={() => onSelect('favorites')}>
          <Heart size={15} /> Favorites
        </button>
        <button type="button" className={selected === 'unfiled' ? 'album-chip active' : 'album-chip'} onClick={() => onSelect('unfiled')}>
          <Inbox size={15} /> Unfiled <small>{unfiledCount}</small>
        </button>
        {albums.map((album) => (
          <span key={album.id} className={selected === album.id ? 'album-chip-wrap active' : 'album-chip-wrap'}>
            <button type="button" className="album-chip" onClick={() => onSelect(album.id)}>
              <Folder size={15} /> {album.name} <small>{album.photo_count}</small>
            </button>
            {selected === album.id ? (
              <span className="album-actions">
                <button type="button" onClick={() => onRename(album)}>Rename</button>
                <button type="button" onClick={() => onDelete(album)}>Delete</button>
              </span>
            ) : null}
          </span>
        ))}
        <button type="button" className="album-chip album-new" onClick={onNew}>
          <Plus size={15} /> New album
        </button>
      </div>
    </div>
  )
}
