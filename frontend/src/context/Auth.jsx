import React, {createContext, useContext, useEffect, useState} from 'react'
import {api} from '../services/api'
const AuthContext = createContext(null)
export function AuthProvider({children}) {
  // Session storage keeps the token for refreshes in the current tab only.
  const [token,setToken] = useState(() => sessionStorage.getItem('parkshare_token'))
  const [user,setUser] = useState(null)
  const [loading,setLoading] = useState(Boolean(token))
  const [error,setError] = useState('')
  function logout() {
    sessionStorage.removeItem('parkshare_token')
    setToken(null); setUser(null); setLoading(false); setError('')
  }
  useEffect(() => {
    if (!token) return
    let live = true
    api('/users/me',{token}).then(u => {if(live){setUser(u);setLoading(false)}}).catch(e => {
      if (!live) return
      if(e.status === 401) logout()
      else {setError(e.message);setLoading(false)}
    })
    return () => {live=false}
  },[token])
  function signIn(data) {
    sessionStorage.setItem('parkshare_token',data.access_token)
    setToken(data.access_token);setUser(data.user);setLoading(false);setError('')
  }
  async function request(path, options={}) {
    try { return await api(path,{...options,token}) }
    catch(e) {if(e.status===401) logout();throw e}
  }
  return <AuthContext.Provider value={{user,token,loading,error,signIn,logout,setUser,request}}>{children}</AuthContext.Provider>
}
export const useAuth = () => useContext(AuthContext)
