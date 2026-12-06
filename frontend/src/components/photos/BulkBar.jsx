import { Heart, Trash2, X } from 'lucide-react'

export function BulkBar({ count, albums, onMove, onFavorite, onUnfavorite, onDelete, onClear }) {
  return (
    <div className="bulk-bar" role="region" aria-label="Bulk photo actions">
      <strong>{count} selected</strong>
      <select
        defaultValue=""
        onChange={(event) => {
          if (event.target.value) {
            onMove(event.target.value === 'unfiled' ? null : event.target.value)
            event.target.value = ''
          }
        }}
        aria-label="Move to album"
      >
        <option value="">Move to…</option>
        <option value="unfiled">Unfiled</option>
        {albums.map((album) => <option key={album.id} value={album.id}>{album.name}</option>)}
      </select>
      <button type="button" onClick={onFavorite}><Heart size={15} /> Favorite</button>
      <button type="button" onClick={onUnfavorite}><Heart size={15} /> Unfavorite</button>
      <button type="button" className="danger" onClick={onDelete}><Trash2 size={15} /> Delete</button>
      <button type="button" className="bulk-clear" onClick={onClear} aria-label="Clear selection"><X size={16} /></button>
    </div>
  )
}
