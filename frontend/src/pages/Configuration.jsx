import React,{useEffect,useState} from 'react'
import {Navigate} from 'react-router-dom'
import {useAuth} from '../context/Auth'

const groups = [
 ['Pricing and commission',[['commission_bps','Commission (basis points)'],['tax_bps','Tax (basis points)'],['min_hourly_paise','Minimum hourly price (paise)'],['max_hourly_paise','Maximum hourly price (paise)']]],
 ['Search and ranking',[['default_radius_m','Default search radius (metres)'],['default_rating_tenths','Default rating (tenths of a star)'],['distance_weight','Distance weight (%)'],['price_weight','Price weight (%)'],['rating_weight','Rating weight (%)'],['verified_weight','Verification weight (%)']]],
 ['Booking and cancellations',[['min_booking_minutes','Minimum booking (minutes)'],['hold_minutes','Payment hold (minutes)'],['cancellation_full_minutes','Full refund notice (minutes)'],['cancellation_partial_bps','Partial refund (basis points)'],['no_show_minutes','No-show timeout (minutes)']]],
 ['Access and utilisation',[['overstay_multiplier_bps','Overstay multiplier (basis points)'],['overstay_grace_minutes','Overstay grace (minutes)'],['overstay_rounding_minutes','Overstay rounding (minutes)'],['otp_max_attempts','Maximum OTP attempts'],['low_utilisation_percent','Low utilisation threshold (%)']]]
]
export default function Configuration(){
 const {user,request}=useAuth()
 const [config,setConfig]=useState(null),[error,setError]=useState(''),[notice,setNotice]=useState(''),[busy,setBusy]=useState(false)
 useEffect(()=>{if(user.roles.includes('admin'))request('/configuration').then(setConfig).catch(e=>setError(e.message))},[])
 if(!user.roles.includes('admin'))return <Navigate to="/dashboard" replace/>
 async function save(e){
  e.preventDefault();setBusy(true);setError('');setNotice('')
  try{setConfig(await request('/admin/configuration',{method:'PUT',body:config}));setNotice('Marketplace configuration saved.')}
  catch(e){setError(e.message)}finally{setBusy(false)}
 }
 return <div className="page-content"><div className="page-heading"><div><h1>Marketplace configuration</h1><p>Adjust platform rules. 100 paise = ₹1; 100 basis points = 1%.</p></div></div>
 {error&&<p className="alert" role="alert">{error}</p>}{notice&&<p role="status" className="success">{notice}</p>}
 {!config&&!error&&<p>Loading configuration…</p>}
 {config&&<form onSubmit={save} className="config-form">{groups.map(([title,fields])=><section className="panel form-panel" key={title}><h2>{title}</h2><div className="config-grid">{fields.map(([key,label])=><label key={key}>{label}<input type="number" min={0} step={1} value={config[key]} onChange={e=>setConfig({...config,[key]:e.target.value===''?'':Number(e.target.value)})} required/></label>)}</div></section>)}
 <p className="muted">Tax is a prototype setting; confirm applicable real tax rules before production use.</p><button className="primary fit" disabled={busy}>{busy?'Saving…':'Save configuration'}</button></form>}
 </div>
}
