import React from 'react'
import {Sparkles,Wallet,MapPin} from 'lucide-react'

const modes=[
  ['balanced','Balanced',Sparkles],
  ['budget','Lower cost',Wallet],
  ['nearby','Closer first',MapPin]
]

export default function RecommendationControls({active,priority,summary,busy,change}){
  const count=summary?.history_count
  return <section className="match-panel" aria-label="Parking preferences">
    <div className="match-switch">
      <div>
        <strong><Sparkles size={17} aria-hidden="true"/> For you</strong>
        <p aria-live="polite">{!active?'Use your recent completed trips to rank these spaces.':
          !summary?(busy?'Finding matches…':'Search again to see matches.'):
          count===0?'No recent trips for this vehicle type. Using search criteria and your selected priority.':
          'Based on '+count+' recent completed '+(count===1?'trip':'trips')+' for this vehicle type.'}</p>
      </div>
      <button className="secondary" type="button" disabled={busy} aria-pressed={active}
        onClick={()=>change(active?'recommended':'personal', 'balanced')}>
        {active?'Use standard ranking':'Personalize results'}
      </button>
    </div>
    {active&&<div className="match-priorities" role="group" aria-label="Ranking priority">
      {modes.map(([key,label,Icon])=><button key={key} type="button" disabled={busy}
        aria-pressed={key===priority} onClick={()=>change('personal',key)}><Icon size={15} aria-hidden="true"/>{label}</button>)}
    </div>}
    {active&&summary?.city_availability&&<small>Estimated citywide availability at arrival is {summary.city_availability} across all vehicle types. Each result is checked separately.</small>}
  </section>
}

export function MatchExplanation({row}){
  const {match,components,score}=row
  return <details className="match-explanation">
    <summary>Why this result?</summary>
    {match&&<>
      <ul>{match.reasons.map(reason=><li key={reason}>{reason}</li>)}</ul>
      <small>Ranking weights · Search {Math.round(100*(1-match.history_weight-match.priority_weight))}%
        {' · '}Trip history {Math.round(100*match.history_weight)}%
        {' · '}Priority {Math.round(100*match.priority_weight)}%</small>
    </>}
    <small>{match?'Final score':'Score'} {score.toFixed(3)}{match&&' · Base score '+match.base_score.toFixed(3)}</small>
    <small>Base breakdown · Distance {components[0].toFixed(3)} · Price {components[1].toFixed(3)} · Rating {components[2].toFixed(3)} · Verified {components[3].toFixed(3)}</small>
  </details>
}
