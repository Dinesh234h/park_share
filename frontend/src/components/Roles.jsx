import React from 'react'
import {CarFront, House, Building2, ShieldCheck, KeyRound} from 'lucide-react'
export const roles = [
  {id:'driver',name:'Driver',description:'Find parking for your vehicle',icon:CarFront},
  {id:'owner',name:'Space owner',description:'Share an unused parking space',icon:House},
  {id:'manager',name:'Building manager',description:'Manage shared building parking',icon:Building2}
]
export const allRoles = [...roles,{id:'guard',name:'Gate guard',description:'Verify parking access',icon:KeyRound},{id:'admin',name:'Administrator',description:'Manage platform rules',icon:ShieldCheck}]
export function RoleChoices({selected,onChange,exclude=[]}){
 return <div className="role-choices">{roles.filter(r=>r.id!=="manager"&&!exclude.includes(r.id)).map(({id,name,description,icon:Icon})=><label className={'role-option '+(selected.includes(id)?'selected':'')} key={id}>
  <Icon size={21}/><span><strong>{name}</strong><small>{description}</small></span><input type="checkbox" checked={selected.includes(id)} onChange={e=>onChange(e.target.checked?[...selected,id]:selected.filter(r=>r!==id))}/>
 </label>)}</div>
}
