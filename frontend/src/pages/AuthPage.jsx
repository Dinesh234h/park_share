import React,{useState} from 'react'
import {Link,Navigate,useNavigate} from 'react-router-dom'
import {ArrowRight, MapPin, LockKeyhole, Building2, CarFront, CircleCheck, AlertCircle, Eye, EyeOff, UserRound, ShieldCheck, Settings} from 'lucide-react'
import Brand from '../components/Brand'
import ThemeToggle from '../components/ThemeToggle'
import {openParking} from '../components/ParkingVisual'
import {RoleChoices} from '../components/Roles'
import {useAuth} from '../context/Auth'

export default function AuthPage({register=false}){
 const {user,loading,demoEnabled,authenticate,error:authError}=useAuth()
 const navigate=useNavigate()
 const [name,setName]=useState(''), [email,setEmail]=useState(''), [password,setPassword]=useState('')
 const [showPassword,setShowPassword]=useState(false)
 const [roles,setRoles]=useState(['driver']),[consent,setConsent]=useState(false)
 const [error,setError]=useState(''),[busy,setBusy]=useState(false)
 if(loading) return <div className="centered">Loading your account…</div>
 if(user) return <Navigate to="/dashboard" replace/>
 async function demo(role){setBusy(true);setError("");try{await authenticate("/auth/login",{email:role+"@parkshare.example.com",password:"ParkShareDemo123!"});navigate("/dashboard")}catch(e){setError(e.message)}finally{setBusy(false)}}
 async function submit(e){
  e.preventDefault();setError('');setBusy(true)
  try{
   await authenticate(register?'/auth/register':'/auth/login',register?{name,email,password,roles,consent}:{email,password})
   navigate('/dashboard')
  }catch(e){setError(e.message)}finally{setBusy(false)}
 }
 return <main className="auth-shell">
  <aside className="intro">
   <div className="intro-top"><Brand/><span className="pilot"><MapPin size={13}/> Bengaluru pilot</span></div>
   <div className="intro-content">
    <figure className="intro-photo"><img src={openParking} alt="Illustrative residential parking with tree-lined bays" width="900" height="600"/><div className="intro-photo-pill"><span><CarFront size={23}/></span><div><b>Better parking starts nearby</b><small>Browse spaces in the Bengaluru pilot</small></div></div><figcaption>Illustrative parking image</figcaption></figure>
    <h1>More parking.<br/><span>Less searching.</span></h1>
    <p>Connect people who have unused parking with people who need it.</p>
    <div className="intro-benefits"><span><LockKeyhole size={17}/> Secure accounts</span><span><Building2 size={17}/> Built for local communities</span></div>
   </div>
  </aside>
  <section className="auth-side">
   <div className="mobile-brand"><Brand/></div>
   <div className="auth-top"><Link className="explore-link" to="/welcome">Explore ParkShare</Link><ThemeToggle/><span>{register?'Already registered?':'New to ParkShare?'}</span><Link to={register?'/login':'/register'}>{register?'Sign in':'Create an account'} <ArrowRight size={15}/></Link></div>
   <div className="auth-form-wrap">
    <h2>{register?'Create your account':'Welcome back'}</h2>
    <p className="muted">{register?'Choose how you want to use ParkShare.':'Sign in to manage your ParkShare account.'}</p>
    <form onSubmit={submit} className="form" aria-busy={busy}>
     {register&&<label>Full name<input autoComplete="name" value={name} onChange={e=>setName(e.target.value)} minLength={2} maxLength={100} placeholder="Your full name" required/></label>}
     <label>Email address<input type="email" autoComplete="email" value={email} onChange={e=>setEmail(e.target.value)} placeholder="you@example.com" required/></label>
     <label htmlFor="auth-password">Password</label>
     <div className="password-field"><input id="auth-password" type={showPassword?'text':'password'} autoComplete={register?'new-password':'current-password'} value={password} onChange={e=>setPassword(e.target.value)} minLength={register?10:1} maxLength={128} placeholder={register?'At least 10 characters':'Enter your password'} required/><button type="button" aria-label={showPassword?'Hide password':'Show password'} aria-pressed={showPassword} onClick={()=>setShowPassword(!showPassword)}>{showPassword?<EyeOff size={19}/>:<Eye size={19}/>}</button></div>
     {register&&<><fieldset><legend>I want to use ParkShare as</legend><RoleChoices selected={roles} onChange={setRoles}/></fieldset>
     <label className="checkbox"><input type="checkbox" checked={consent} onChange={e=>setConsent(e.target.checked)} required/><span>I consent to ParkShare storing my account details for this prototype. I can request deletion from my profile.</span></label></>}
     {(error||authError)&&<div role="alert" className="alert"><AlertCircle size={18}/>{error||authError}</div>}
     <button className="primary" disabled={busy||(register&&!roles.length)}>{busy?'Please wait…':register?'Create account':'Sign in'}<ArrowRight size={18}/></button>
    </form>
    {!register&&demoEnabled&&<div className="demo-login"><h3>Explore a demo account</h3><p className="muted">Synthetic data · no real payments</p><div>{[["driver","Driver",CarFront],["owner","Owner",UserRound],["manager","Building manager",Building2],["guard","Guard",ShieldCheck],["admin","Admin",Settings]].map(([role,label,Icon])=><button key={role} className="secondary" disabled={busy} aria-label={role==="manager"?"Building manager":role} onClick={()=>demo(role)}><Icon size={18} aria-hidden="true"/><span>{label}</span></button>)}</div></div>}<div className="auth-note"><LockKeyhole size={16}/> Passwords are securely hashed. No real payments are collected.</div>
   </div>
  </section>
 </main>
}
