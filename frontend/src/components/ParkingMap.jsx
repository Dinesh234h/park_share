import React,{useEffect,useRef,useState} from 'react'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'

export const localities={
  Indiranagar:[12.9784,77.6408],Koramangala:[12.9352,77.6245],
  Jayanagar:[12.9250,77.5838],Whitefield:[12.9698,77.7500],
  Mallathahalli:[12.9528,77.5031]
}
export const offlinePreview=window.location.protocol==='file:'
export const validPin=([lat,lon])=>Number.isFinite(lat)&&Number.isFinite(lon)&&lat>=12.75&&lat<=13.20&&lon>=77.35&&lon<=77.90
const rupees=n=>'₹'+(n/100).toLocaleString('en-IN')
const markerIcon=(text,style)=>{
  const node=document.createElement('span')
  node.className=style
  node.textContent=text
  return L.divIcon({className:'parking-map-icon',html:node,iconSize:[64,32],iconAnchor:[32,16]})
}

export default function ParkingMap({origin,radius,rows,onReserve,onPin,picking,draft}){
  const host=useRef(null),map=useRef(null),layer=useRef(null),tiles=useRef(null),callbacks=useRef({})
  const [tileError,setTileError]=useState(false),[showTiles,setShowTiles]=useState(false)
  callbacks.current={onReserve,onPin,picking}
  useEffect(()=>{
    if(offlinePreview)return
    const m=L.map(host.current,{
      maxZoom:18,minZoom:9,maxBounds:[[12.60,77.15],[13.35,78.10]],scrollWheelZoom:false
    }).setView(origin,12)
    map.current=m
    layer.current=L.layerGroup().addTo(m)
    m.on('click',e=>{
      if(callbacks.current.picking)callbacks.current.onPin([e.latlng.lat,e.latlng.lng])
    })
    const observer=new ResizeObserver(()=>m.invalidateSize())
    observer.observe(host.current)
    return ()=>{observer.disconnect();m.remove();map.current=null;layer.current=null;tiles.current=null}
  },[])
  useEffect(()=>{
    const m=map.current
    if(!m||!showTiles)return
    const t=L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{
      maxZoom:18,attribution:'&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener noreferrer">OpenStreetMap contributors</a>'
    }).addTo(m)
    tiles.current=t
    let failed=false
    t.on('tileerror',()=>{failed=true;setTileError(true)})
    t.on('loading',()=>{failed=false})
    t.on('load',()=>{if(!failed)setTileError(false)})
    return ()=>{t.remove();tiles.current=null}
  },[showTiles])
  useEffect(()=>{
    if(!map.current)return
    const bounds=L.latLng(origin).toBounds(radius*2000)
    map.current.fitBounds(bounds,{padding:[24,24],maxZoom:15,animate:false})
  },[origin[0],origin[1],radius])
  useEffect(()=>{
    if(!layer.current)return
    const g=layer.current
    g.clearLayers()
    L.circle(origin,{radius:radius*1000,color:'#13795b',weight:2,fillOpacity:.06,interactive:false}).addTo(g)
    L.marker(origin,{icon:markerIcon('Target','target-pin'),interactive:false,zIndexOffset:-100}).addTo(g)
    if(draft&&(draft[0]!==origin[0]||draft[1]!==origin[1])){
      L.marker(draft,{icon:markerIcon('New pin','target-pin'),interactive:false}).addTo(g)
    }
    const groups=new Map()
    rows.forEach(row=>{
      if(!Number.isFinite(row.lat)||!Number.isFinite(row.lon))return
      const key=row.lat+','+row.lon
      if(!groups.has(key))groups.set(key,[])
      groups.get(key).push(row)
    })
    groups.forEach(group=>{
      const first=group[0],price=Math.min(...group.map(x=>x.rate))
      const marker=L.marker([first.lat,first.lon],{icon:markerIcon(group.length>1?group.length+' bays':rupees(price),'parking-price-pin'),title:group.length+' approximate parking spaces',alt:'Approximate parking location',keyboard:true})
      const popup=document.createElement('div')
      popup.className='map-popup'
      group.forEach(row=>{
        const button=document.createElement('button')
        button.type='button';button.textContent=row.name+' · '+rupees(row.rate)+'/hr'
        button.onclick=()=>callbacks.current.onReserve(row)
        popup.append(button)
      })
      marker.bindPopup(popup,{maxHeight:220}).addTo(g)
    })
  },[origin[0],origin[1],radius,rows,draft?.[0],draft?.[1]])
  return <aside className="map-panel">
    <div className="map-header">Parking map <span>{offlinePreview?'Offline preview':'Approximate locations'}</span></div>
    {offlinePreview?<div className="map-canvas"><div className="map-park"/><div className="map-road r1"/><div className="map-road r2"/><div className="map-center">Illustrative area</div>{rows.slice(0,9).map((row,i)=><button key={row.id} className="map-marker" style={{left:(12+(i*23)%73)+'%',top:(14+(i*17)%66)+'%'}} onClick={()=>onReserve(row)}>{rupees(row.rate)}</button>)}</div>:<>
      <div className={'parking-map '+(picking?'picking':'')} ref={host} aria-label="Map of approximate parking locations"/>
      <div className="map-tools">
        {!showTiles?<button className="secondary" type="button" onClick={()=>{setTileError(false);setShowTiles(true)}}>Load street map</button>:<button className="secondary" type="button" onClick={()=>{setShowTiles(false);setTileError(false)}}>Hide street map</button>}
        <a href="https://www.openstreetmap.org/fixthemap" target="_blank" rel="noopener noreferrer">Report a map issue</a>
      </div>
      {!showTiles&&<p>Street tiles are optional and sent by OpenStreetMap for the viewed area.</p>}
      {tileError&&<p role="status">Street tiles unavailable. Parking markers and the list still work.</p>}
      {picking&&<p role="status">Click the map to set a destination, then press Search.</p>}
    </>}
    <p>{offlinePreview?'Illustrative offline locations only.':'Pins and distances use an approximately 1 km grid, not private addresses. Click a parking marker to choose a bay.'}</p>
  </aside>
}
