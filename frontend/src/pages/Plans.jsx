import { Check, Sparkles } from 'lucide-react'
import { plans } from '../data'

export function Plans() {
  return <div className="page plans-page"><div className="plans-head"><span className="eyebrow">PLANS FOR EVERY KIND OF WONDER</span><h1>Keep more childhood <em>close.</em></h1><p>Start free. Upgrade when your family has more stories to tell.</p></div><div className="plans-grid">{plans.map((plan) => <article key={plan.name} className={plan.popular ? 'popular' : ''}>{plan.popular ? <span className="popular-tag"><Sparkles size={14} /> MOST LOVED</span> : null}<h2>{plan.name}</h2><p>{plan.note}</p><strong>{plan.price}<small>/month</small></strong><button className={plan.popular ? 'primary-button wide' : 'outline-button wide'}>{plan.name === 'Free' ? 'Current plan' : `Choose ${plan.name}`}</button><ul>{plan.features.map((feature) => <li key={feature}><Check size={16} />{feature}</li>)}</ul></article>)}</div><p className="plan-note">All plans include private photo handling, editable stories, and cancellation anytime.</p></div>
}
