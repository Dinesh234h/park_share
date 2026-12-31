import React,{useState,useEffect} from 'react'
import {useAuth} from '../context/Auth'

const money = value => (value/100).toLocaleString('en-IN',{style:'currency',currency:'INR'})
const hour = h => String(h).padStart(2,'0')+':00'
const grid = {display:'grid',gap:16,gridTemplateColumns:'repeat(auto-fit,minmax(min(100%,210px),1fr))'}

function Bars({rows,format=String}){
  const max=Math.max(1,...rows.map(([,n])=>Math.abs(n)))
  return rows.map(([label,n])=><div key={label} style={{display:'grid',gridTemplateColumns:'auto 1fr auto',alignItems:'center',gap:12,margin:'12px 0',fontVariantNumeric:'tabular-nums'}}>
    <span>{label}</span>
    <div style={{background:'#eef2f6',borderRadius:8}}>
      <div style={{width:Math.abs(n)*100/max+'%',height:10,borderRadius:8,background:n<0?'#be3751':'#08796b'}}/>
    </div>
    <b>{format(n)}</b>
  </div>)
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
          ['Occupied now',data.live?Math.round(100*data.occupied/data.live)+'%':'—',data.occupied+' of '+data.live+' live bays'],
          ['Booking starts',total('bookings'),'Confirmed, active or completed'],
          ['Net collections',money(total('gross')),'Captures less refunds'],
          ['Operator payout',money(total('payout')),'After commission and refunds']
        ].map(([title,value,note])=><section className="panel" key={title}><b>{title}</b><h2 style={{margin:'10px 0',overflowWrap:'anywhere'}}>{value}</h2><small>{note}</small></section>)}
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
      <small>Updated {new Date(data.as_of).toLocaleString('en-IN',{timeZone:'Asia/Kolkata'})} IST · Today is a partial day.</small>
    </>}
  </div>
}
