import React,{useEffect,useRef,useState} from 'react'
import jsQR from 'jsqr'
import {Camera,ScanLine,Upload,KeyRound} from 'lucide-react'

// Client validation is only to prevent selecting the wrong pass. The signed
// payload is verified by FastAPI under the physical bay lock on submission.
const PASS=/^PS1:([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}):([EX]):[A-Za-z0-9_-]{43}$/
const MAX_IMAGE_BYTES=8*1024*1024

function decode(source,width,height,limit=900){
  if(!width||!height)return null
  const ratio=Math.min(1,limit/Math.max(width,height))
  const canvas=document.createElement('canvas')
  canvas.width=Math.max(1,Math.round(width*ratio))
  canvas.height=Math.max(1,Math.round(height*ratio))
  const ctx=canvas.getContext('2d',{willReadFrequently:true})
  if(!ctx)return null
  ctx.fillStyle='white';ctx.fillRect(0,0,canvas.width,canvas.height)
  ctx.drawImage(source,0,0,canvas.width,canvas.height)
  const pixels=ctx.getImageData(0,0,canvas.width,canvas.height)
  return jsQR(pixels.data,canvas.width,canvas.height,{inversionAttempts:'attemptBoth'})?.data||null
}

function QrScanner({bookingId,purpose,onRead,onClose}){
  const video=useRef(null),stream=useRef(null),timer=useRef(null),generation=useRef(0),alive=useRef(true)
  const [state,setState]=useState('idle'),[message,setMessage]=useState('')
  function release(update=true){
    generation.current++
    if(timer.current!==null){clearTimeout(timer.current);timer.current=null}
    if(stream.current){stream.current.getTracks().forEach(track=>track.stop());stream.current=null}
    if(video.current){video.current.pause();video.current.srcObject=null}
    if(update&&alive.current)setState('idle')
  }
  useEffect(()=>{
    alive.current=true
    const onHidden=()=>{if(document.hidden){release();if(alive.current)setMessage('Camera stopped because the tab was hidden.')}}
    const onPageHide=()=>release(false)
    document.addEventListener('visibilitychange',onHidden)
    window.addEventListener('pagehide',onPageHide)
    return ()=>{alive.current=false;release(false);document.removeEventListener('visibilitychange',onHidden);window.removeEventListener('pagehide',onPageHide)}
  },[])
  function read(value){
    release()
    const match=PASS.exec(value)
    if(!match){setMessage('This is not a ParkShare signed pass. Open the latest access pass, or enter its OTP manually.');return}
    if(match[1]!==bookingId||match[2]!==purpose){setMessage('This QR belongs to another reservation or access direction. Select the matching booking.');return}
    onRead(value)
  }
  async function startCamera(){
    release()
    setMessage('')
    if(!window.isSecureContext||!navigator.mediaDevices?.getUserMedia){
      setMessage('Camera unavailable here. Use HTTPS or localhost, select a QR image, or enter the OTP.');return
    }
    setState('requesting')
    const attempt=generation.current
    try{
      const media=await navigator.mediaDevices.getUserMedia({video:{facingMode:{ideal:'environment'},width:{ideal:640},height:{ideal:480}},audio:false})
      if(!alive.current||attempt!==generation.current){media.getTracks().forEach(track=>track.stop());return}
      stream.current=media
      video.current.srcObject=media
      await video.current.play()
      if(!alive.current||attempt!==generation.current)return
      setState('scanning')
      const scan=()=>{
        if(!alive.current||attempt!==generation.current)return
        try{
          if(video.current?.readyState>=2){
            const value=decode(video.current,video.current.videoWidth,video.current.videoHeight,900)
            if(value){read(value);return}
          }
        }catch{
          release();setMessage('Unable to read the camera frame. Try an image or manual OTP.');return
        }
        timer.current=setTimeout(scan,180)
      }
      scan()
    }catch(error){
      if(!alive.current||attempt!==generation.current)return
      release()
      setMessage(error?.name==='NotAllowedError'?'Camera permission denied. Select a QR image or enter the OTP.':'Camera could not start. Select a QR image or enter the OTP.')
    }
  }
  async function readFile(file){
    if(!file)return
    release()
    setMessage('')
    if(file.size>MAX_IMAGE_BYTES||!/^image\/(png|jpeg|webp)$/.test(file.type)){setMessage('Choose a PNG, JPEG or WebP image under 8 MB.');return}
    const attempt=generation.current
    setState('reading')
    let bitmap
    try{
      bitmap=await createImageBitmap(file)
      if(!alive.current||attempt!==generation.current)return
      const value=decode(bitmap,bitmap.width,bitmap.height,1600)
      if(value)read(value)
      else{release();setMessage('No readable QR found. Use a clear image with the full white border, or enter the OTP.')}
    }catch{
      if(alive.current&&attempt===generation.current){release();setMessage('Unable to read the image. Try a different image or manual OTP.')}
    }finally{bitmap?.close()}
  }
  return <section className="qr-scanner" aria-label="QR scanner">
    <div className="section-title"><h3><ScanLine size={20}/> Scan access pass</h3><button type="button" className="secondary" onClick={onClose}>Close scanner</button></div>
    <p className="muted">Scan the driver's current {purpose==='E'?'entry':'exit'} QR for booking #{bookingId.slice(0,8)}. Camera frames and images are processed on this device, never uploaded.</p>
    <div className={'qr-view '+(state==='scanning'?'scanning':'')} hidden={state!=='scanning'&&state!=='requesting'}>
      <video ref={video} autoPlay playsInline muted aria-label="Camera preview"/>
      <div className="qr-reticle" aria-hidden="true"/>
    </div>
    {state==='idle'?<button type="button" className="primary" onClick={startCamera}><Camera size={17}/> Start camera</button>:<button type="button" className="secondary" onClick={()=>{release();setMessage('Scanner stopped.')}}>{state==='reading'?'Cancel image scan':'Stop camera'}</button>}
    <label className="qr-file"><Upload size={16}/> Choose QR image<input type="file" accept="image/png,image/jpeg,image/webp" onChange={e=>{const f=e.target.files?.[0];e.target.value='';readFile(f)}}/></label>
    <p role="status" className="muted">{state==='requesting'?'Waiting for camera permission…':state==='scanning'?'Looking for a QR code…':state==='reading'?'Reading image…':message}</p>
  </section>
}

export default function GateAccess({booking,scannerOpen,openScanner,closeScanner,onSubmit,offline}){
  const [qr,setQr]=useState(''),[otp,setOtp]=useState(''),[vehicle,setVehicle]=useState(''),[busy,setBusy]=useState(false),[error,setError]=useState('')
  const purpose=booking.status==='CONFIRMED'?'entry':'exit'
  async function submit(event){
    event.preventDefault();setBusy(true);setError('')
    try{
      await onSubmit({...(qr?{qr_token:qr}:{otp}),vehicle:vehicle.trim(),purpose})
      setVehicle('')
    }catch(e){setError(e.message)}finally{setBusy(false);setQr('');setOtp('')}
  }
  return <div className="gate-access">
    <div className="gate-toolbar">
      <span><KeyRound size={16}/> {purpose==='entry'?'Check in':'Check out'} · {booking.vehicle}</span>
      {!offline&&!qr&&<button className="secondary" type="button" disabled={busy} onClick={openScanner}><ScanLine size={18}/> Scan QR</button>}
    </div>
    {!offline&&scannerOpen&&<QrScanner bookingId={booking.id} purpose={purpose==='entry'?'E':'X'} onClose={closeScanner} onRead={token=>{setQr(token);setOtp('');setError('');closeScanner()}}/>}
    {qr&&<div className="qr-read"><span role="status">QR read. Not yet verified — confirm the actual vehicle and submit.</span><button type="button" className="secondary" onClick={()=>setQr('')} disabled={busy}>Use OTP instead</button></div>}
    <form className="inline-form gate-form" onSubmit={submit}>
      {!qr&&<label>One-time code<input name="otp" value={otp} onChange={e=>setOtp(e.target.value)} inputMode="numeric" pattern="[0-9]{6}" maxLength={6} placeholder="6-digit code" required disabled={busy}/></label>}
      <label>Vehicle label<input name="vehicle" value={vehicle} onChange={e=>setVehicle(e.target.value)} placeholder="Enter actual vehicle label" maxLength={80} required disabled={busy}/></label>
      <button className="primary" disabled={busy||(!qr&&!/^\d{6}$/.test(otp))||!vehicle.trim()}>{busy?'Verifying…':purpose==='entry'?'Check in':'Check out'}</button>
    </form>
    {offline&&<p className="muted">Offline simulation: use the displayed one-time code. Camera scanning is available in the FastAPI app.</p>}
    {error&&<p role="alert" className="alert">{error}</p>}
  </div>
}
