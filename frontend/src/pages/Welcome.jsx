import React from 'react'
import {Link} from 'react-router-dom'
import {ArrowRight,Building2,CalendarCheck,CarFront,MapPin,ShieldCheck,Wallet} from 'lucide-react'
import Brand from '../components/Brand'
import ThemeToggle from '../components/ThemeToggle'
import {openParking,coveredParking} from '../components/ParkingVisual'
import {useAuth} from '../context/Auth'

export default function Welcome(){
  const {user}=useAuth()
  const account=user?'/dashboard':'/login'
  const find=user?.roles.includes('driver')?'/dashboard/discover':account
  const share=!user?'/register':user.roles.some(r=>['owner','manager'].includes(r))?'/dashboard/spaces':'/dashboard/profile'
  return <main className="welcome-shell">
    <header className="welcome-nav"><Link to="/welcome" aria-label="ParkShare home"><Brand/></Link><div><ThemeToggle/><Link className="secondary" to={account}>{user?'Dashboard':'Sign in'}</Link>{!user&&<Link className="primary" to="/register">Create account <ArrowRight size={17}/></Link>}</div></header>
    <section className="welcome-hero">
      <div className="welcome-intro"><span className="welcome-location"><MapPin size={16}/> Bengaluru pilot</span><h1>Park closer.<br/><span>Go further.</span></h1><p>Find nearby residential and commercial parking, reserve a time that suits you and turn unused parking into a shared community resource.</p><div className="welcome-actions"><Link className="primary" to={find}>Explore parking <ArrowRight size={19}/></Link><Link className="secondary" to={share}>Share your space <Building2 size={17}/></Link></div><small>Demo platform · synthetic locations · no real payments</small></div>
      <figure className="welcome-photo"><img src={openParking} alt="Illustrative residential parking court with trees and parked cars" width="900" height="600"/><div className="welcome-photo-callout"><span className="metric-icon"><CarFront size={23}/></span><div><b>Parking, made simpler</b><small>Search. Reserve. Arrive.</small></div></div><figcaption>Illustrative parking image</figcaption></figure>
    </section>
    <section className="welcome-how"><div className="section-title"><h2>From search to parking in three steps</h2></div><div className="welcome-steps">{[[MapPin,'Find a space','Select a Bengaluru locality, vehicle and arrival time.'],[CalendarCheck,'Reserve a slot','Compare the spaces and confirm the server-calculated quote using sandbox checkout.'],[ShieldCheck,'Get your access pass','Use your booking QR or one-time code after confirmation.']].map(([Icon,title,body])=><article className="panel" key={title}><span className="metric-icon"><Icon size={24}/></span><h3>{title}</h3><p>{body}</p></article>)}</div></section>
    <section className="welcome-owner panel"><img src={coveredParking} alt="Illustrative covered parking garage" width="900" height="600" loading="lazy"/><div><span className="welcome-location"><Wallet size={16}/> For space owners</span><h2>Make your idle parking useful.</h2><p>Add your bays, choose availability, track reservations and see your demo ledger earnings.</p><Link to={share} className="primary fit">Get started <ArrowRight size={17}/></Link><small>Illustrative parking image · sandbox transactions only</small></div></section>
    <footer className="welcome-footer"><Brand/><p>Share space. Save time.</p><Link to={account}>{user?'Open your workspace':'Sign in to ParkShare'} <ArrowRight size={15}/></Link></footer>
  </main>
}
