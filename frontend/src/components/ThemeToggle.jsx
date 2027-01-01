import React from 'react'
import {Moon,Sun} from 'lucide-react'
import {useTheme} from '../context/Theme'
export default function ThemeToggle(){
  const {theme,toggle}=useTheme()
  const dark=theme==='dark'
  const label=dark?'Switch to light theme':'Switch to dark theme'
  return <button type="button" className="theme-toggle" aria-label={label} title={label} onClick={toggle}>{dark?<Sun size={19}/>:<Moon size={19}/>}<span>{dark?'Light':'Dark'}</span></button>
}
