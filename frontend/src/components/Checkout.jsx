import React,{useEffect,useRef,useState} from 'react'
import {Link} from 'react-router-dom'
import {ArrowRight,CalendarDays,Check,Clock,CreditCard,Info,LockKeyhole,MapPin,X} from 'lucide-react'

const money=n=>'₹'+(n/100).toLocaleString('en-IN',{minimumFractionDigits:2,maximumFractionDigits:2})
const date=d=>new Date(d).toLocaleString('en-IN',{timeZone:'Asia/Kolkata',day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'})

// The timer is only a display hint. The API validates all hold deadlines.
function useHoldTime(held){
  const deadline=held?.length?Math.min(...held.map(x=>Date.parse(x.expires))):null
  const [now,setNow]=useState(()=>Date.now())
  useEffect(()=>{
    if(deadline===null)return
    setNow(Date.now())
    const timer=setInterval(()=>setNow(Date.now()),1000)
    return ()=>clearInterval(timer)
  },[deadline])
  const remaining=deadline===null?null:Math.max(0,Math.ceil((deadline-now)/1000))
  return {remaining,deadline}
}

export function PaymentSetupHint({offline=false}){
  return <details className="payment-setup"><summary>Want to try Razorpay checkout?</summary>
    <p>{offline?'Open the live ParkShare application to connect a Razorpay Test Mode account. The standalone preview is a simulation.':'Configure your Razorpay Test Mode keys on the server with SETUP_RAZORPAY_TEST.bat, then restart ParkShare. No real money is charged in test mode.'}</p>
  </details>
}

export default function Checkout({chosen,start,end,held,quote,vehicles,vehicle,setVehicle,nights,setNights,config,busy,error,action,onClose,offline}){
  const panel=useRef(null),heading=useRef(null)
  const mode=config.error?null:config.data?.mode
  const allowed=['local_demo','razorpay_test'].includes(mode)
  const {remaining,deadline}=useHoldTime(held)
  const expired=remaining!==null&&remaining<=0
  const amount=held?held.reduce((s,x)=>s+x.gross,0):quote?.gross
  const commission=held?held.reduce((s,x)=>s+x.commission,0):quote?.commission
  const payout=held?held.reduce((s,x)=>s+x.payout,0):quote?.payout
  const count=held?.length||Number(nights)||1
  const busyNow=Boolean(busy)

  useEffect(()=>{
    const before=document.activeElement
    heading.current?.focus()
    const overflow=document.body.style.overflow
    document.body.style.overflow='hidden'
    return ()=>{document.body.style.overflow=overflow;if(before?.isConnected)before.focus()}
  },[])
  useEffect(()=>{heading.current?.focus()},[Boolean(held)])

  function handleKey(e){
    // The Razorpay hosted dialog manages its own focus while the order is open.
    if(busyNow)return
    if(e.key==='Escape'){e.preventDefault();onClose();return}
    if(e.key!=='Tab')return
    const nodes=[...panel.current.querySelectorAll('button:not(:disabled),a[href],select:not(:disabled),input:not(:disabled),summary')]
      .filter(x=>x.getClientRects().length)
    if(!nodes.length)return
    if(e.shiftKey && (document.activeElement===nodes[0]||document.activeElement===heading.current)){e.preventDefault();nodes.at(-1).focus()}
    else if(!e.shiftKey && document.activeElement===nodes.at(-1)){e.preventDefault();nodes[0].focus()}
  }

  return <div className="modal-backdrop checkout-backdrop"><section ref={panel} role="dialog" aria-modal="true" aria-label="Reservation checkout" className="checkout checkout-panel" onKeyDown={handleKey}>
    <header className="checkout-header">
      <div><div className="checkout-progress" aria-label={held?'Step 2 of 2':'Step 1 of 2'}><span className="done">{held?<Check size={13}/>:1}</span><b>Reservation</b><i/><span className={held?'done':''}>2</span><b>Payment</b></div>
      <h2 ref={heading} tabIndex={-1}>{held?(mode==='razorpay_test'?'Razorpay test checkout':'Sandbox checkout'):'Reserve '+chosen.name}</h2></div>
      <button type="button" className="icon-button checkout-close" aria-label="Close" title="Close" disabled={busyNow} onClick={onClose}><X size={22}/></button>
    </header>
    <div className="checkout-location">
      <span className="checkout-location-icon"><MapPin size={21}/></span>
      <div><b>{chosen.name}</b><small>{chosen.area} · {chosen.kind}</small></div>
    </div>
    <div className="checkout-dates"><CalendarDays size={19}/><div><small>Arrival (IST)</small><b>{date(start)}</b></div><ArrowRight size={17}/><div><small>Departure (IST)</small><b>{date(end)}</b></div></div>
    {error&&<p className="alert" role="alert">{error}</p>}
    {!held&&<>
      <label>Vehicle<select value={vehicle} disabled={busyNow} onChange={e=>setVehicle(e.target.value)}><option value="">Select compatible vehicle</option>{vehicles?.map(v=><option key={v.id} value={v.id}>{v.label}</option>)}</select></label>
      {!vehicle&&<Link to="/dashboard/vehicles">Add a vehicle first</Link>}
      {chosen.kind==='Commercial'&&<label>Consecutive nights<input type="number" min="1" max="31" value={nights} disabled={busyNow} onChange={e=>setNights(e.target.value)}/></label>}
      <button className="secondary" disabled={!vehicle||busyNow} onClick={()=>action('quote')}>{busy==='quote'?'Calculating…':'Calculate server quote'}</button>
    </>}
    {(held||quote)&&<div className="quote-box checkout-quote">
      <div><span>Parking charge {count>1?'· '+count+' nights':''}</span><b>{money(amount)}</b></div>
      <details><summary>Price breakdown</summary><div><span>Commission (deducted from owner)</span><b>{money(commission)}</b></div><div><span>Owner share</span><b>{money(payout)}</b></div></details>
      <hr/><div><div><b>Total to pay · INR</b><small>For {count} {count===1?'reservation':'reservations'}</small></div><strong>{money(amount)}</strong></div>
    </div>}
    {held&&<div className={'payment-hold '+(expired?'expired':'')}>
      <Clock size={18}/><div><b>{expired?'Hold may have expired':'Reservation held · payment pending'}</b><small>{expired?'Check booking status or search again.':'Expires '+date(deadline)}</small></div>
      {!expired&&<strong aria-label="Approximate time remaining">{Math.floor(remaining/60)}:{String(remaining%60).padStart(2,'0')}</strong>}
    </div>}
    {mode==='razorpay_test'?<div className="payment-method"><CreditCard size={23}/><div><b>Razorpay hosted checkout</b><small>Test Mode · supported payment methods appear in Razorpay. No real money is charged.</small></div><LockKeyhole size={17}/></div>:
     mode==='local_demo'?<div className="payment-method test"><Info size={22}/><div><b>Local simulation only</b><small>No gateway is connected. A simulated success confirms the booking without moving money.</small></div></div>:
     <div className="payment-method"><Info size={22}/><div><b>{mode==='disabled'?'Payments disabled':'Checking payment configuration'}</b><small>{config.error?'Could not load payment settings. Retry to continue.':mode==='disabled'?'Contact your administrator before reserving.':'Please wait or retry to continue.'}</small></div>{mode!=='disabled'&&<button className="secondary" disabled={busyNow||config.loading} onClick={()=>config.refresh()}>Retry</button>}</div>}
    {mode==='local_demo'&&<PaymentSetupHint offline={offline}/>}
    {!held&&<p className="muted">A quote does not reserve the bay. A temporary hold is created before payment.</p>}
    {held&&<p className="muted">{mode==='razorpay_test'?'The booking is confirmed only after the server verifies a captured test payment.':'Demo cancellation policy: full refund 2 hours before arrival, otherwise 50% before entry.'}</p>}
    <div className="checkout-actions">
      {!held?<button className="primary" disabled={!quote||busyNow||!allowed} onClick={()=>action('hold')}>{busy==='hold'?'Reserving…':'Acquire hold & continue'}<ArrowRight size={18}/></button>:
       mode==='razorpay_test'?<><button className="primary" disabled={busyNow||expired} onClick={()=>action('gateway')}>{busy==='gateway'?'Opening or verifying checkout…':'Pay with Razorpay (test)'}<LockKeyhole size={17}/></button><button className="secondary" disabled={busyNow} onClick={()=>action('reconcile')}>{busy==='reconcile'?'Checking…':'Check payment status'}</button></>:
       mode==='local_demo'?<><button className="primary" disabled={busyNow||expired} onClick={()=>action('pay')}>{busy==='pay'?'Confirming demo payment…':'Simulate successful payment'}</button><button className="secondary" disabled={busyNow||expired} onClick={()=>action('fail')}>{busy==='fail'?'Releasing hold…':'Simulate failed payment'}</button></>:null}
      {held&&<button className="secondary checkout-later" disabled={busyNow} onClick={onClose}>{expired?'Back to search':'Close and pay later'}</button>}
    </div>
  </section></div>
}
