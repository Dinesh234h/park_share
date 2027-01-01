import React,{useEffect,useRef,useState} from 'react'
import {Link,useLocation} from 'react-router-dom'
import {Bell,CalendarCheck,Clock,CheckCheck,CircleAlert,RefreshCw} from 'lucide-react'
import {useAuth} from '../context/Auth'

const updated='parkshare:inbox'
const formatTime=value=>new Date(value).toLocaleString('en-IN',{
  timeZone:'Asia/Kolkata',day:'numeric',month:'short',year:'numeric',hour:'numeric',minute:'2-digit'
})+' IST'

export function NotificationBell(){
  const {request,user}=useAuth()
  const {pathname}=useLocation()
  const [count,setCount]=useState(null)
  useEffect(()=>{
    let active=true,version=0
    async function check(){
      if(document.hidden)return
      const current=++version
      try{
        const data=await request('/notifications/unread')
        if(active&&current===version)setCount(data.unread)
      }catch{if(active&&current===version)setCount(null)}
    }
    check()
    const timer=setInterval(check,30000)
    window.addEventListener(updated,check)
    document.addEventListener('visibilitychange',check)
    return ()=>{
      active=false
      clearInterval(timer)
      window.removeEventListener(updated,check)
      document.removeEventListener('visibilitychange',check)
    }
  },[user.id,pathname])
  return <Link to="/dashboard/notifications" className="inbox-bell" title="Notifications"
    aria-label={count===null?'Notifications':'Notifications, '+count+' unread'}>
    <Bell size={19}/>{count>0&&<span>{count>99?'99+':count}</span>}
  </Link>
}

export default function Notifications(){
  const {request,offline}=useAuth()
  const [data,setData]=useState(null),[error,setError]=useState(''),[busy,setBusy]=useState(false)
  const version=useRef(0)
  async function load(before=null,action=null){
    const current=++version.current
    setBusy(true);setError('')
    try{
      if(action)await request('/notifications/'+action,{method:'POST'})
      const page=await request('/notifications'+(before?'?before='+before:''))
      if(current!==version.current)return
      setData(previous=>before?{...page,items:[...previous.items,...page.items]}:page)
      window.dispatchEvent(new Event(updated))
    }catch(e){if(current===version.current)setError(e.message)}
    finally{if(current===version.current)setBusy(false)}
  }
  async function mark(item){
    const current=++version.current
    setBusy(true);setError('')
    try{
      const result=await request('/notifications/'+item.id+'/read',{method:'POST'})
      if(current!==version.current)return
      setData(old=>({...old,unread:result.unread,items:old.items.map(x=>x.id===item.id?{...x,read_at:true}:x)}))
      window.dispatchEvent(new Event(updated))
    }catch(e){if(current===version.current)setError(e.message)}
    finally{if(current===version.current)setBusy(false)}
  }
  useEffect(()=>{
    if(!offline)load()
    return ()=>{version.current++}
  },[])
  if(offline)return <p>Open the running ParkShare app to see your notifications.</p>
  return <section className="inbox" aria-labelledby="inbox-title">
    <div className="inbox-tools">
      <div><h1 id="inbox-title">Notifications</h1>
        <p className="muted" aria-live="polite">{data?data.unread+' unread':'Booking updates and reminders'}</p>
      </div>
      <div>
        <button className="secondary" disabled={busy} onClick={()=>load()}><RefreshCw size={16}/> Refresh</button>
        <button className="primary" disabled={busy||!data?.unread} onClick={()=>load(null,'read-all')}><CheckCheck size={17}/> Mark all as read</button>
      </div>
    </div>
    {error&&<p role="alert" className="alert">{error}</p>}
    {busy&&!data&&<p role="status">Loading notifications…</p>}
    {data&&!data.items.length&&<div className="panel empty"><Bell size={30}/><h2>No notifications yet</h2><p>Booking updates and parking reminders will appear here.</p></div>}
    {data?.items.map(item=>{
      const reminder=['arrival','ending'].includes(item.kind)
      const positive=['new_reservation','confirmed'].includes(item.kind)
      const Icon=reminder?Clock:positive?CalendarCheck:CircleAlert
      return <article key={item.id} className={'panel inbox-item '+(item.read_at?'':'unread')}>
        <span className={'inbox-symbol '+(positive?'positive':reminder?'reminder':'change')}><Icon size={20}/></span>
        <div><h2>{item.title}{!item.read_at&&<span className="inbox-dot" aria-label="Unread" role="img"/>}</h2>
          <p>{item.message}</p><time dateTime={item.created_at}>{formatTime(item.created_at)}</time>
        </div>
        {!item.read_at&&<button className="secondary" disabled={busy} onClick={()=>mark(item)}>Mark as read</button>}
      </article>
    })}
    {data?.next&&<button className="secondary fit" disabled={busy} onClick={()=>load(data.next)}>Load older notifications</button>}
    <Link to="/dashboard/bookings">View bookings →</Link>
  </section>
}
