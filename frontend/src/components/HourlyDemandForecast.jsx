import React,{useEffect,useState} from 'react'
import {Activity,CalendarDays,Clock,Sparkles,ChartColumn} from 'lucide-react'
import {useAuth} from '../context/Auth'

const timeZone='Asia/Kolkata'
const dateLabel=t=>new Date(t).toLocaleDateString('en-IN',{weekday:'short',day:'numeric',month:'short',timeZone})
const hourLabel=t=>new Date(t).toLocaleTimeString('en-GB',{hour:'2-digit',minute:'2-digit',hour12:false,timeZone})
const num=n=>Number(n).toLocaleString('en-IN',{maximumFractionDigits:2})
const metricNum=n=>Number(n).toFixed(3)
const pct=n=>n===null?'No open bays':n===0?'Keep base rate':(n>0?'+':'')+n+'% scenario'

function Metrics({title,unit,metrics}){
  return <div className="demand-metric-model">
    <h3>{title}</h3>
    <p className="muted">Selected · <strong>{metrics.selected}</strong></p>
    <div className="table-scroll">
      <table><thead><tr><th>Algorithm</th><th>Val MAE</th><th>Test MAE</th><th>Test RMSE</th></tr></thead>
        <tbody>{[['Random Forest','random_forest'],['Seasonal hourly mean','seasonal_mean']].map(([label,key])=>
          <tr key={key} className={metrics.selected===label?'demand-model-winner':''}>
            <td>{label}{metrics.selected===label&&<span className="demand-winner">Selected</span>}</td>
            <td>{metricNum(metrics.validation_mae[key])}</td><td>{metricNum(metrics.test[key].mae)}</td><td>{metricNum(metrics.test[key].rmse)}</td>
          </tr>)}</tbody>
      </table>
    </div>
    <small className="muted">Errors in {unit}. Lower is better.</small>
  </div>
}

export default function HourlyDemandForecast({revision}){
  const {request,user}=useAuth()
  const [report,setReport]=useState(null),[error,setError]=useState(''),[reload,setReload]=useState(0)
  const [day,setDay]=useState(0),[selected,setSelected]=useState(null),[mode,setMode]=useState('availability')
  useEffect(()=>{
    let current=true
    setReport(null);setError('');setDay(0);setSelected(null)
    request('/reports/demand-forecast').then(r=>{if(current)setReport(r)}).catch(e=>{if(current)setError(e.message)})
    return ()=>{current=false}
  },[user.id,revision,reload])
  return <section className="panel demand-panel" aria-labelledby="demand-heading">
    <div className="demand-heading"><div className="demand-title"><span className="metric-icon"><Activity size={21}/></span><div>
      <h2 id="demand-heading">Intelligent demand forecast</h2><p className="muted">Next 7 days · hourly estimates in IST</p></div></div>
      {report&&<span className={'demand-source '+(report.synthetic?'example':'history')}>{report.synthetic?'Synthetic example':'Booking history'}</span>}
    </div>
    {error?<div role="alert"><p>{error}</p><button className="secondary" onClick={()=>setReload(r=>r+1)}>Retry forecast</button></div>:
      !report?<p role="status">Training models and evaluating historical patterns…</p>:
      <ForecastContent {...{report,day,setDay,selected,setSelected,mode,setMode}}/>}
  </section>
}

function ForecastContent({report,day,setDay,selected,setSelected,mode,setMode}){
  const rows=report.values.slice(day*24,(day+1)*24)
  const peakIndex=rows.reduce((p,r,i)=>r.starts>rows[p].starts?i:p,0)
  const active=selected??peakIndex,record=rows[active]
  const peak=rows[peakIndex]
  const maxCapacity=Math.max(...rows.map(r=>r.eligible_bays)),capacity=Math.max(1,maxCapacity)
  const peakStarts=Math.max(...rows.map(r=>r.starts)),maxStarts=Math.max(1,peakStarts)
  return <>
    <div className={'demand-insight '+(report.synthetic?'example':'history')}>
      <Sparkles size={18} aria-hidden="true"/>
      <div>{report.synthetic?<><strong>Demonstration using a fictional 20-bay car park.</strong> Your eligible inventory recorded {report.observed_starts} starts across {report.active_days} of 56 days. At least 28 active days, including the first and last weeks, are required for a history-based forecast. These example predictions and scores are not real demand.</>:<><strong>Trained on your scoped booking history.</strong> {report.observed_starts} starts across {report.active_days} active days for {report.inventory_count} currently verified live bays. Historical scheduled reservations are not actual occupancy.</>}</div>
    </div>
    <div className="demand-days" aria-label="Forecast day">{Array.from({length:7},(_,i)=>
      <button key={i} type="button" className={day===i?'demand-day active':'demand-day'} aria-pressed={day===i} onClick={()=>{setDay(i);setSelected(null)}}>{dateLabel(report.values[i*24].time)}</button>)}</div>
    <div className="demand-kpis">
      <div><Clock size={17}/><span>Peak start hour</span><strong>{hourLabel(peak.time)}</strong><small>{num(peak.starts)} expected starts</small></div>
      <div><CalendarDays size={17}/><span>Estimated free bays · {hourLabel(record.time)}</span><strong>{num(record.available)} <small>/ {record.eligible_bays}</small></strong><small>Full-hour eligible inventory</small></div>
      <div><ChartColumn size={17}/><span>Price scenario · {hourLabel(record.time)}</span><strong>{pct(record.price_hint_pct)}</strong><small>Advisory rule · never changes rates</small></div>
    </div>
    <div className="demand-chart-head">
      <div><h3>{mode==='availability'?'Reserved vs estimated free bays':'Expected booking starts'}</h3><small className="muted">{dateLabel(rows[0].time)} · choose an hour to inspect</small></div>
      <div className="demand-tabs" aria-label="Forecast chart">
        {[['availability','Availability'],['starts','Booking starts']].map(([key,label])=><button key={key} type="button" aria-pressed={mode===key} className={mode===key?'active':''} onClick={()=>setMode(key)}>{label}</button>)}
      </div>
    </div>
    <div className="demand-chart-scroll" tabIndex={0} aria-label="Hourly forecast chart, scroll on small screens">
      <div className="demand-chart">
        {rows.map((r,i)=><div key={r.time} className="demand-column">
          <button type="button" className={'demand-hour '+(i===active?'selected':'')} aria-pressed={i===active}
            aria-label={hourLabel(r.time)+': '+(mode==='availability'?num(r.reserved)+' estimated reserved, '+num(r.available)+' estimated free of '+r.eligible_bays+' eligible bays':num(r.starts)+' expected booking starts')}
            title={hourLabel(r.time)+' · '+num(mode==='availability'?r.available:r.starts)+(mode==='availability'?' estimated free':' expected starts')}
            onClick={()=>setSelected(i)}>
            {mode==='availability'?<span className="demand-stack" style={{height:r.eligible_bays/capacity*100+'%'}}>
              <span className="demand-free" style={{flex:r.available}}/><span className="demand-reserved" style={{flex:r.reserved}}/>
            </span>:<span className="demand-starts" style={{height:r.starts/maxStarts*100+'%'}}/>}
          </button>
          <small>{i%3===0?hourLabel(r.time):'\u00a0'}</small>
        </div>)}
      </div>
    </div>
    <div className="demand-legend">{mode==='availability'?<><span><i className="demand-free"/> Estimated free</span><span><i className="demand-reserved"/> Estimated reserved</span><span>Maximum eligible bays: {maxCapacity}</span></>:<><span><i className="demand-starts"/> Expected booking starts</span><span>Max. forecast: {num(peakStarts)}</span></>}</div>
    <div className="demand-detail" aria-live="polite">
      <strong>{hourLabel(record.time)} – {String((active+1)%24).padStart(2,'0')}:00 IST</strong>
      <span>{num(record.starts)} expected starts</span><span>{num(record.reserved)} estimated reserved</span>
      <span>{num(record.available)} estimated free</span>
      {record.known_reserved!==null&&<span>{record.known_reserved} currently blocking eligible bays</span>}
    </div>
    <p className="muted demand-note">Availability estimates assume the current inventory and schedules. The model learns scheduled booking patterns, not walk-in demand. Actual availability and quotes are checked separately. The ±10% pricing scenario is a simple utilization rule, not an automatic price change or learned optimal price.</p>
    <details className="demand-evaluation" open>
      <summary>Model evaluation · chronological backtest</summary>
      <p className="muted">42 days train → 7 days select by validation MAE → 7 unseen days test → refit the winner on all 56 days. {report.synthetic?'All scores use generated example data.':'Scores are retrospective; they do not guarantee future accuracy.'}</p>
      <div className="demand-model-grid">
        <Metrics title="Booking starts" unit="starts per hour" metrics={report.metrics.starts}/>
        <Metrics title="Reserved bays" unit="bays per hour" metrics={report.metrics.reserved}/>
      </div>
    </details>
  </>
}
