export function Logo({ compact = false }) {
  return (
    <div className="logo" aria-label="StoryMon home">
      <span className="logo-mark"><span>★</span></span>
      {compact ? null : <span>Story<span>Mon</span></span>}
    </div>
  )
}
