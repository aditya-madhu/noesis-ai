import {useEffect,useState} from 'react'
import {workspace} from './workspace'

export function WorkspacePicker(){
  const [items,setItems]=useState<{id:string,name:string}[]>([]),[adding,setAdding]=useState(false)
  const [name,setName]=useState(''),[error,fail]=useState('')
  useEffect(()=>{fetch('/api/workspaces').then(r=>{if(!r.ok)throw Error('Could not list workspaces');return r.json()}).then(setItems).catch(e=>fail(String(e)))},[])
  const switchTo=(id:string)=>{location.assign(id?'/?workspace='+encodeURIComponent(id):'/')}
  return <div className="workspace-picker"><label>Workspace<select value={workspace} onChange={e=>{
    if(e.target.value==='+')setAdding(true);else switchTo(e.target.value)
  }}><option value="">Local workspace</option>{items.map(item=><option key={item.id} value={item.id}>{item.name}</option>)}<option value="+">Create workspace…</option></select></label>
  {adding&&<form onSubmit={async e=>{e.preventDefault();try{
    const r=await fetch('/api/workspaces',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({name})})
    const item=await r.json();if(!r.ok)throw Error(typeof item.detail==='string'?item.detail:'Check the workspace name.')
    switchTo(item.id)
  }catch(e){fail(String(e))}}}><label>Name<input autoFocus required maxLength={80} value={name} onChange={e=>setName(e.target.value)}/></label><button>Create</button><button type="button" onClick={()=>setAdding(false)}>Cancel</button></form>}
  {error&&<small role="alert">{error}</small>}</div>
}
