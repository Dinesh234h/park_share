import React,{useState,useEffect} from 'react'
import {useAuth} from '../context/Auth'
import {CarFront,CalendarDays,Wallet,ChartColumn} from 'lucide-react'
import AnimatedValue from '../components/AnimatedValue'
import HourlyDemandForecast from '../components/HourlyDemandForecast'

const money = value => (value/100).toLocaleString('en-IN',{style:'currency',currency:'INR'})
const hour = h => String(h).padStart(2,'0')+':00'
const grid = {display:'grid',gap:16,gridTemplateColumns:'repeat(auto-fit,minmax(min(100%,210px),1fr))'}

function Bars({rows,format=String}){
  const max=Math.max(1,...rows.map(([,n])=>Math.abs(n)))
  return rows.map(([label,n])=><div key={label} className="analytics-row">
    <span>{label}</span>
    <div className="analytics-bar">
      <div className={'analytics-bar-fill'+(n<0?' negative':'')} style={{width:Math.abs(n)*100/max+'%'}}/>
    </div>
    <b>{format(n)}</b>
  </div>)
}

function Forecast({report}){
  const [show,setShow]=useState(false)
  return <section className="panel">
    <h2>Booking demand · next 7 days</h2>
    <p className="muted">Based on the last 56 complete days in IST, independent of the report period.</p>
    {report.synthetic&&<>
      <p>Insufficient history for a live forecast. Your spaces recorded {report.starts} qualifying starts across {report.active_days} days. At least 28 active days and activity in the first and last weeks are required.</p>
      <button className="secondary" aria-expanded={show} onClick={()=>setShow(!show)}>{show?'Hide synthetic example':'Show synthetic example'}</button>
    </>}
    {(!report.synthetic||show)&&<div style={{marginTop:16}}>
      <b>{report.synthetic?'Synthetic example · generated data only':'Estimated starts · your booking history'}</b>
      <Bars rows={report.values.map(v=>[v.date,v.expected])} format={n=>n.toFixed(2)}/>
      <p>Selected method · {report.method}</p>
      <p className="muted">Mean absolute error on the last 14 days, in starts per day · weekday model {report.model_mae} · historical mean {report.baseline_mae}</p>
      <small>Estimates reflect past booking patterns. Events, availability changes and future reservations are excluded.</small>
    </div>}
  </section>
}

export default function Analytics(){
  const {request,user,offline}=useAuth()
  const [days,setDays]=useState(7),[data,setData]=useState(null),[error,setError]=useState('')
  const [revision,reload]=useState(0)
  const allowed=!offline && user.roles.some(r=>['owner','admin','manager'].includes(r))
  useEffect(()=>{
    if(!allowed)return
    let live=true
    setError('');setData(null)
    request('/reports/analytics?days='+days).then(d=>{if(live)setData(d)}).catch(e=>{if(live)setError(e.message)})
    return ()=>{live=false}
  },[days,revision,allowed,user.id])
  if(!allowed)return <p>Analytics requires an operator account in the live application.</p>
  const total=k=>data.daily.reduce((sum,d)=>sum+d[k],0)
  const hours=data?.hourly.map((n,h)=>[hour(h),n]).filter(([,n])=>n).sort((a,b)=>b[1]-a[1])
  return <div style={{display:'grid',gap:18,minWidth:0}}>
    <div style={{display:'flex',alignItems:'center',gap:10,flexWrap:'wrap'}}>
      <div style={{flex:'1 1 240px'}}><h1>Parking analytics</h1><p className="muted">{user.roles.includes('admin')?'All operators':'Your spaces'} · India Standard Time</p></div>
      <select aria-label="Report period" style={{width:'auto'}} value={days} onChange={e=>setDays(Number(e.target.value))}>
        {[7,30,90].map(d=><option key={d} value={d}>Last {d} days</option>)}
      </select>
      <button className="secondary" onClick={()=>reload(revision+1)}>Refresh</button>
    </div>
    {error?<p role="alert">{error}</p>:!data?<p role="status">Loading analytics…</p>:<>
      <div style={grid}>
        {[
          ['Occupied now',data.live?Math.round(100*data.occupied/data.live)+'%':'—',data.occupied+' of '+data.live+' live bays',CarFront],
          ['Booking starts',total('bookings'),'Confirmed, active or completed',CalendarDays],
          ['Net collections',money(total('gross')),'Captures less refunds',Wallet],
          ['Operator payout',money(total('payout')),'After commission and refunds',ChartColumn]
        ].map(([title,value,note,Icon])=><section className="metric analytics-metric" key={title}><span className="metric-icon"><Icon size={20}/></span><span>{title}</span><strong><AnimatedValue value={value}/></strong><small>{note}</small></section>)}
      </div>
      <div style={{...grid,gridTemplateColumns:'repeat(auto-fit,minmax(min(100%,330px),1fr))',alignItems:'start'}}>
        <section className="panel"><h2>Daily net collections</h2><p className="muted">By posting date · sandbox payments</p>
          <div style={{maxHeight:360,overflowY:'auto'}} tabIndex={0}><Bars rows={[...data.daily].reverse().map(d=>[d.date,d.gross])} format={money}/></div>
        </section>
        <section className="panel"><h2>Peak start hours</h2><p className="muted">Booking starts by hour, busiest first</p>
          {hours.length?<Bars rows={hours}/>:<p>No qualifying starts in this period.</p>}
        </section>
        <section className="panel"><h2>Booking status</h2><p className="muted">All scheduled starts through now</p>
          {Object.keys(data.statuses).length?<Bars rows={Object.entries(data.statuses)}/>:<p>No bookings in this period.</p>}
        </section>
      </div>
      <HourlyDemandForecast revision={revision}/>
      <Forecast report={data.forecast}/>
      <small>Updated {new Date(data.as_of).toLocaleString('en-IN',{timeZone:'Asia/Kolkata'})} IST · Today is a partial day.</small>
    </>}
  </div>
}
