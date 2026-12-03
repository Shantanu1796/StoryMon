import { ArrowUpRight, Check, Rocket, Sparkles, TrendingUp, Users } from 'lucide-react'
import { useState } from 'react'
import { featureGroups, releaseWaves } from '../data'

export function Features() {
  const [group, setGroup] = useState('All')
  const [wave, setWave] = useState(1)
  const visible = group === 'All' ? featureGroups : featureGroups.filter((item) => item.name === group)
  return (
    <div className="page features-page">
      <section className="features-hero">
        <div><span className="eyebrow">THE STORYMON FEATURE UNIVERSE</span><h1>One memory engine. <em>Fifty ways</em> to make childhood last.</h1><p>From a parent’s camera roll to a living family archive—StoryMon is building the creative layer for childhood.</p></div>
        <div className="investor-card"><span><TrendingUp size={17} /> PRODUCT MOMENTUM</span><strong>50</strong><p>compounding product capabilities</p><div><i style={{ width: '78%' }} /></div><small>78% of 2027 foundation mapped</small></div>
      </section>
      <section className="metric-ribbon"><div><strong>12.4K</strong><span>families creating</span></div><div><strong>6.8×</strong><span>monthly story replay</span></div><div><strong>71%</strong><span>shared with family</span></div><div><strong>4.9★</strong><span>parent delight score</span></div></section>
      <section className="feature-section">
        <div className="section-head"><div><span className="eyebrow">THE PRODUCT MOAT</span><h2>Built around the whole memory lifecycle</h2></div></div>
        <div className="feature-tabs"><button className={group === 'All' ? 'active' : ''} onClick={() => setGroup('All')}>All 50</button>{featureGroups.map((item) => <button key={item.name} className={group === item.name ? 'active' : ''} onClick={() => setGroup(item.name)}>{item.name}</button>)}</div>
        <div className="feature-groups">{visible.map((item, groupIndex) => <article key={item.name} style={{ '--tone': item.tone }}><header><span>{String(groupIndex + 1).padStart(2, '0')}</span><h3>{item.name}</h3><small>{item.features.length} capabilities</small></header><div>{item.features.map((feature, index) => <button key={feature}><i><Check size={13} /></i><span>{feature}</span><small>{String(index + 1).padStart(2, '0')}</small></button>)}</div></article>)}</div>
      </section>
      <section className="release-section">
        <div className="release-title"><div><span className="eyebrow">DUMMY RELEASE GRAPH · 2026–27</span><h2>From story generator to family memory network.</h2></div><p>Each release creates more reasons to make, revisit, and share—turning one magical moment into a compounding family archive.</p></div>
        <div className="release-flow">
          <div className="flow-line"><i style={{ width: `${(wave / (releaseWaves.length - 1)) * 100}%` }} /></div>
          {releaseWaves.map((item, index) => <button key={item.quarter} className={wave === index ? 'active' : index < wave ? 'passed' : ''} onClick={() => setWave(index)}><span>{index < wave ? <Check size={15} /> : index === wave ? <Rocket size={15} /> : index + 1}</span><strong>{item.quarter}</strong><small>{item.label}</small></button>)}
        </div>
        <div className="wave-detail">
          <div className="wave-copy"><span>{releaseWaves[wave].quarter} RELEASE WAVE</span><h3>{releaseWaves[wave].label}</h3><p>Unlocking a projected <strong>{releaseWaves[wave].users} families</strong> through deeper creation, connection and retention loops.</p><div>{releaseWaves[wave].features.map((feature) => <small key={feature}><Check size={14} /> {feature}</small>)}</div></div>
          <div className="flow-graph" aria-label="Projected family growth graph"><div className="graph-label"><span><Users size={15} /> Active families</span><strong>{releaseWaves[wave].users}</strong></div><svg viewBox="0 0 500 180" role="img"><defs><linearGradient id="area" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#7767e8" stopOpacity=".35"/><stop offset="1" stopColor="#7767e8" stopOpacity="0"/></linearGradient></defs><path className="grid-line" d="M0 35H500M0 85H500M0 135H500"/><path className="area" d={`M0 155 C80 ${145-wave*8},130 ${135-wave*12},190 ${125-wave*14} S300 ${110-wave*18},350 ${85-wave*15} S440 ${65-wave*14},500 ${35-wave*7} V180H0Z`}/><path className="curve" d={`M0 155 C80 ${145-wave*8},130 ${135-wave*12},190 ${125-wave*14} S300 ${110-wave*18},350 ${85-wave*15} S440 ${65-wave*14},500 ${35-wave*7}`}/><circle cx="500" cy={35-wave*7} r="6" /></svg><div className="graph-axis"><span>Now</span><span>{releaseWaves[wave].quarter}</span></div></div>
        </div>
      </section>
      <section className="investor-cta"><div><Sparkles /><span>WHY STORYMON WINS</span><h2>Creation brings families in. Memory keeps them for years.</h2></div><button>View the product thesis <ArrowUpRight size={18} /></button></section>
    </div>
  )
}
