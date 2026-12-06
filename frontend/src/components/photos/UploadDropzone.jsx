import { useRef, useState } from 'react'
import { Upload } from 'lucide-react'

export function UploadDropzone({ onFiles, inputId = 'photo-upload' }) {
  const inputRef = useRef(null)
  const [dragging, setDragging] = useState(false)
  const choose = () => inputRef.current?.click()

  return (
    <div
      className={dragging ? 'vault-dropzone dragging' : 'vault-dropzone'}
      onDragOver={(event) => { event.preventDefault(); setDragging(true) }}
      onDragLeave={() => setDragging(false)}
      onDrop={(event) => { event.preventDefault(); setDragging(false); onFiles(event.dataTransfer.files) }}
      onClick={choose}
      role="button"
      tabIndex={0}
      onKeyDown={(event) => {
        if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); choose() }
      }}
    >
      <input
        id={inputId}
        ref={inputRef}
        type="file"
        accept="image/jpeg,image/png,image/webp,image/heic,image/heif"
        multiple
        hidden
        onChange={(event) => { onFiles(event.target.files); event.target.value = '' }}
      />
      <Upload size={22} />
      <strong>Drop photos here or choose files</strong>
      <span>JPEG, PNG, WebP, HEIC · up to 10 MB each · 500 photos per account</span>
    </div>
  )
}
