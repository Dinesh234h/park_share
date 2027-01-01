import React,{createContext,useContext,useLayoutEffect,useState} from 'react'
const ThemeContext=createContext(null)
const preferenceKey='parkshare-appearance'
function initialTheme(){
  try{return localStorage.getItem(preferenceKey)==='dark'?'dark':'light'}catch{return 'light'}
}
export function ThemeProvider({children}){
  const [theme,setTheme]=useState(initialTheme)
  useLayoutEffect(()=>{
    document.documentElement.dataset.theme=theme
    document.querySelector('meta[name="theme-color"]')?.setAttribute('content',theme==='dark'?'#0b1825':'#075343')
    try{localStorage.setItem(preferenceKey,theme)}catch{/* Keep working when storage is blocked. */}
  },[theme])
  return <ThemeContext.Provider value={{theme,toggle:()=>setTheme(v=>v==='light'?'dark':'light')}}>{children}</ThemeContext.Provider>
}
export function useTheme(){return useContext(ThemeContext)}
