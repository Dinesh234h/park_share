import React,{useEffect,useState} from 'react'
import {Link,NavLink,Navigate,Outlet} from 'react-router-dom'
import {LayoutDashboard,UserRound,Settings,LogOut,ShieldCheck,CheckCircle2,ArrowUpRight,Clock,Users} from 'lucide-react'
import {useAuth} from '../context/Auth'
import Brand from '../components/Brand'
import {allRoles,RoleChoices,roles} from '../components/Roles'

export function DashboardLayout(){
 const {user,loading,error,logout}=useAuth()
 if(loading) return <div className="centered">Loading your account…</div>
 if(!user&&error) return <div className="centered"><p>{error}</p><button className="primary" onClick={()=>location.reload()}>Retry</button></div>
 if(!user) return <Navigate to="/login" replace/>
 return <div className="dashboard">
  <aside className="sidebar">
   <Brand/>
   <nav aria-label="Account navigation"><NavLink end to="/dashboard"><LayoutDashboard size={20}/>Overview</NavLink><NavLink to="/dashboard/profile"><UserRound size={20}/>Profile and roles</NavLink>{user.roles.includes('admin')&&<NavLink to="/dashboard/configuration"><Settings size={20}/>Configuration</NavLink>}</nav>
   <div className="sidebar-bottom"><span className="avatar">{user.name[0].toUpperCase()}</span><div><b>{user.name}</b><small>{user.email}</small></div><button className="icon-button" title="Sign out" aria-label="Sign out" onClick={logout}><LogOut size={20}/></button></div>
  </aside>
  <main className="main-content"><header className="topbar"><span>ParkShare workspace</span><span className="small-tag"><ShieldCheck size={15}/> Signed in securely</span></header><Outlet/></main>
 </div>
}
export function Overview(){
 const {user,request}=useAuth()
 const [stats,setStats]=useState(null),[error,setError]=useState('')
 useEffect(()=>{if(user.roles.includes('admin'))request('/admin/overview').then(setStats).catch(e=>setError(e.message))},[])
 return <div className="page-content">
  <div className="page-heading"><div><p className="eyebrow">YOUR ACCOUNT</p><h1>Welcome, {user.name.split(' ')[0]}.</h1><p>Your ParkShare account is ready.</p></div><Link to="/dashboard/profile" className="secondary">Manage profile <ArrowUpRight size={17}/></Link></div>
  <div className="stats-grid"><article className="panel stat"><span className="stat-icon"><CheckCircle2/></span><span>Account status</span><strong>Active</strong></article><article className="panel stat"><span className="stat-icon"><Users/></span><span>Assigned roles</span><strong>{user.roles.length}</strong></article><article className="panel stat"><span className="stat-icon"><Clock/></span><span>Identity verification</span><strong className="smaller">{user.kyc_status.replaceAll('_',' ')}</strong></article></div>
  <h2>Account roles</h2>
  <div className="roles-grid">{allRoles.filter(x=>user.roles.includes(x.id)).map(({id,name,description,icon:Icon})=><article className="panel role-card" key={id}><span className="stat-icon"><Icon/></span><h3>{name}</h3><p>{description}</p><span className="small-tag"><CheckCircle2 size={15}/> Assigned</span></article>)}</div>
  {user.roles.includes('admin')&&<><h2>Account administration</h2>{error&&<p role="alert" className="alert">{error}</p>}{!stats&&!error&&<p>Loading account totals…</p>}{stats&&<div className="stats-grid"><article className="panel stat"><span>Total accounts</span><strong>{stats.total_users}</strong></article><article className="panel stat"><span>Deletion requests</span><strong>{stats.deletion_requests}</strong></article></div>}<Link className="secondary" to="/dashboard/configuration">Edit marketplace configuration <ArrowUpRight size={17}/></Link></>}
 </div>
}
export function Profile(){
 const {user,setUser,request,offline,logoutAll}=useAuth()
 const [name,setName]=useState(user.name),[selected,setSelected]=useState([]),[busy,setBusy]=useState(false),[notice,setNotice]=useState(''),[error,setError]=useState('')
 const [sessions,setSessions]=useState(null),[sessionError,setSessionError]=useState(''),[signingOut,setSigningOut]=useState(false)
 useEffect(()=>{if(!offline)request('/auth/sessions').then(setSessions).catch(e=>setSessionError(e.message))},[user.id,offline])
 async function signOutEverywhere(){if(!window.confirm('Sign out of every ParkShare session, including this one?'))return;setSigningOut(true);setSessionError('');try{await logoutAll()}catch(e){setSessionError(e.message)}finally{setSigningOut(false)}}
 async function action(path,method,body){
  setBusy(true);setError('');setNotice('')
  try{const result=await request(path,{method,body});setUser(result);setSelected([]);setNotice('Your account has been updated.')}
  catch(e){setError(e.message)}finally{setBusy(false)}
 }
 const canAdd=!user.roles.some(r=>['admin','guard'].includes(r))&&roles.some(r=>!user.roles.includes(r.id))
 return <div className="page-content">
  <div className="page-heading"><div><h1>Profile and roles</h1><p>Manage your account details and permissions.</p></div></div>
  {error&&<div className="alert" role="alert">{error}</div>}{notice&&<div className="success" role="status">{notice}</div>}
  <section className="panel form-panel"><h2>Personal information</h2><form className="form" onSubmit={e=>{e.preventDefault();action('/users/me','PATCH',{name})}}><label>Full name<input value={name} onChange={e=>setName(e.target.value)} minLength={2} maxLength={100} required/></label><label>Email address<input value={user.email} readOnly/></label><button className="primary fit" disabled={busy||name===user.name}>Save changes</button></form></section>
  {canAdd&&<section className="panel form-panel"><h2>Add a marketplace role</h2><p className="muted">One account can be both a driver and a parking space owner.</p><RoleChoices selected={selected} onChange={setSelected} exclude={user.roles}/><button className="primary fit" disabled={busy||!selected.length} onClick={()=>action('/users/me/roles','POST',{roles:selected})}>Add roles</button></section>}
  {!offline&&<section className="panel form-panel"><h2>Session security</h2><p className="muted">Active sessions can be revoked if you lose access to a device.</p>{sessionError&&<p className="alert" role="alert">{sessionError}</p>}{sessions===null&&!sessionError&&<p>Loading sessions…</p>}{sessions?.map(s=><div className="panel" key={s.id}><b>{s.current?'Current session':'Other session'}</b><p className="muted">Signed in {new Date(s.created_at).toLocaleString()} · Last refreshed {new Date(s.refreshed_at).toLocaleString()}</p></div>)}<button className="danger fit" disabled={signingOut} onClick={signOutEverywhere}>{signingOut?'Signing out…':'Sign out all sessions'}</button></section>}
  <section className="panel form-panel"><h2>Privacy</h2><p className="muted">Your signup consent was recorded on {new Date(user.consent_at).toLocaleDateString('en-IN',{timeZone:'Asia/Kolkata'})}.</p>
   {user.deletion_requested_at?<div className="success">Deletion requested on {new Date(user.deletion_requested_at).toLocaleDateString('en-IN',{timeZone:'Asia/Kolkata'})}. Your account is pending administrative review.</div>:<><p className="muted">Request that an administrator review and delete your account data.</p><button className="danger fit" disabled={busy} onClick={()=>{if(window.confirm('Submit a request to delete your account data?'))action('/users/me/deletion-request','POST')}}>Request account deletion</button></>}
  </section>
 </div>
}
