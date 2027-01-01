import React,{useEffect,useState} from 'react'

// Animate presentation only, never the actual value used in pricing or bookings.
// Assistive technology reads the final value; reduced motion renders it immediately.
export default function AnimatedValue({value}){
  const [shown,setShown]=useState(value)
  const numeric=typeof value==='number'&&Number.isFinite(value)&&value>=0&&Number.isInteger(value)
  useEffect(()=>{
    if(!numeric){setShown(value);return}
    const media=window.matchMedia('(prefers-reduced-motion: reduce)')
    if(media.matches||value===0){setShown(value);return}
    let frame,started
    function tick(now){
      if(media.matches){setShown(value);return}
      if(started===undefined)started=now
      const progress=Math.min(1,(now-started)/420)
      setShown(Math.round(value*(1-(1-progress)**3)))
      if(progress<1)frame=requestAnimationFrame(tick)
    }
    frame=requestAnimationFrame(tick)
    return()=>cancelAnimationFrame(frame)
  },[value,numeric])
  if(!numeric)return value
  return <><span className="sr-only">{value}</span><span aria-hidden="true">{typeof shown==='number'?shown:value}</span></>
}
