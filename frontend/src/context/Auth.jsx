import React, {createContext, useContext, useEffect, useRef, useState} from 'react'
import {api} from '../services/api'

const AuthContext = createContext(null)
const offline = location.protocol === 'file:'
const demoToken = 'parkshare_token'
const sessionHeaders = id => ({'X-ParkShare-Session':'1', ...(id && {'X-ParkShare-Session-Id':id})})
const locked = fn => !offline && navigator.locks?.request ? navigator.locks.request('parkshare-auth-session', fn) : fn()
const changed = () => new Error('Your session changed. Please sign in again.')

export function AuthProvider({children}) {
  // Only the standalone, synthetic file preview uses sessionStorage.
  const [state,setState] = useState(() => ({token:offline ? sessionStorage.getItem(demoToken) : null,user:null,sessionId:null,loading:true}))
  const [error,setError] = useState('')
  const [demoEnabled,setDemoEnabled] = useState(offline)
  const current = useRef(state), epoch = useRef(0), flight = useRef(null)
  function update(fields) {
    current.current = {...current.current,...fields}
    setState(current.current)
  }
  function clear() {
    epoch.current++
    if(offline) sessionStorage.removeItem(demoToken)
    update({token:null,user:null,sessionId:null,loading:false})
    setError('')
  }
  function install(data) {
    if(offline) sessionStorage.setItem(demoToken,data.access_token)
    update({token:data.access_token,user:data.user,sessionId:data.session_id||null,loading:false})
    setError('')
  }
  function refresh(expected = current.current.sessionId) {
    const mark=epoch.current
    if(flight.current?.mark===mark) return flight.current.promise
    const promise=locked(async()=>{
      if(mark!==epoch.current) throw changed()
      const data=await api('/auth/refresh',{method:'POST',headers:sessionHeaders(expected)})
      if(mark!==epoch.current || (expected&&data.session_id!==expected)) throw changed()
      install(data)
      return data.access_token
    })
    flight.current={mark,promise}
    promise.finally(()=>{if(flight.current?.promise===promise)flight.current=null}).catch(()=>{})
    return promise
  }
  useEffect(()=>{
    if(offline) {
      if(!current.current.token) update({loading:false})
      else api('/users/me',{token:current.current.token}).then(user=>update({user,loading:false})).catch(clear)
      return
    }
    // Remove the legacy browser-stored bearer after upgrading.
    try {sessionStorage.removeItem(demoToken)} catch {}
    api('/auth/config').then(config=>setDemoEnabled(config.demo_enabled===true)).catch(()=>setDemoEnabled(false))
    const mark=epoch.current
    refresh(null).catch(e=>{
      if(mark!==epoch.current)return
      clear()
      if(e.status!==401)setError('Could not restore your session. Please try signing in again.')
    })
  },[])
  async function authenticate(path,body) {
    const mark=++epoch.current
    return locked(async()=>{
      const data=await api(path,{method:'POST',body})
      if(mark!==epoch.current)throw changed()
      install(data)
      return data
    })
  }
  async function request(path,options={}) {
    const data=await authorizedRequest(path,options)
    if(!offline&&options.method==='POST'&&path.startsWith('/bookings/')){
      window.dispatchEvent(new Event('parkshare:inbox'))
    }
    return data
  }
  async function authorizedRequest(path,options={}) {
    const {token,sessionId}=current.current, mark=epoch.current
    try {
      const result=await api(path,{...options,token})
      if(token&&mark!==epoch.current)throw changed()
      return result
    } catch(e) {
      if(e.status!==401||!token||mark!==epoch.current)throw e
      if(offline){clear();throw e}
      try {
        const renewed=current.current.token!==token ? current.current.token : await refresh(sessionId)
        if(mark!==epoch.current || current.current.sessionId!==sessionId)throw changed()
        return await api(path,{...options,token:renewed})
      } catch(retryError) {
        if(mark===epoch.current&&retryError.status===401)clear()
        throw retryError
      }
    }
  }
  async function logout() {
    if(offline){clear();return true}
    const {token,sessionId}=current.current
    const mark=++epoch.current
    try {
      await locked(()=>api('/auth/logout',{method:'POST',token,headers:sessionHeaders(sessionId)}))
      if(mark===epoch.current)clear()
      return true
    } catch(e) {
      if(mark===epoch.current)setError('Could not sign out. Please try again. '+e.message)
      return false
    }
  }
  async function logoutAll() {
    const mark=epoch.current
    await request('/auth/logout-all',{method:'POST',headers:sessionHeaders(current.current.sessionId)})
    if(mark===epoch.current)clear()
  }
  return <AuthContext.Provider value={{...state,error,demoEnabled,offline,authenticate,logout,logoutAll,setUser:user=>update({user}),request}}>{children}</AuthContext.Provider>
}
export const useAuth = () => useContext(AuthContext)
