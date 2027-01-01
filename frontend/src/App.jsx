import Notifications from './pages/Notifications'
import Analytics from './pages/Analytics'
import React from 'react'
import {HashRouter,Routes,Route,Navigate} from 'react-router-dom'
import {AuthProvider} from './context/Auth'
import AuthPage from './pages/AuthPage'
import Welcome from './pages/Welcome'
import {ThemeProvider} from './context/Theme'
import {Profile} from './pages/Dashboard'
import Configuration from './pages/Configuration'
import {MarketLayout,Home,Discover,Vehicles,Spaces,Bookings,Earnings,Disputes,Audit} from './pages/Marketplace'
export default function App(){return <ThemeProvider><HashRouter><AuthProvider><Routes>
 <Route path="/" element={<Navigate to="/login" replace/>}/>
 <Route path="/welcome" element={<Welcome/>}/>
 <Route path="/login" element={<AuthPage key="login"/>}/>
 <Route path="/register" element={<AuthPage key="register" register/>}/>
 <Route path="/dashboard" element={<MarketLayout/>}>
 <Route path="notifications" element={<Notifications/>}/>
 <Route path="analytics" element={<Analytics/>}/><Route index element={<Home/>}/><Route path="discover" element={<Discover/>}/><Route path="vehicles" element={<Vehicles/>}/><Route path="spaces" element={<Spaces/>}/><Route path="bookings" element={<Bookings/>}/><Route path="earnings" element={<Earnings/>}/><Route path="disputes" element={<Disputes/>}/><Route path="audit" element={<Audit/>}/><Route path="profile" element={<Profile/>}/><Route path="configuration" element={<Configuration/>}/>
 </Route><Route path="*" element={<Navigate to="/" replace/>}/></Routes></AuthProvider></HashRouter></ThemeProvider>}
