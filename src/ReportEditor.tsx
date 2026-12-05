import {apiURL} from "./workspace";
import {useEffect,useRef,useState} from 'react'
import {Editor,type JSONContent} from '@tiptap/core'
import StarterKit from '@tiptap/starter-kit'
type Span={text:string,bold:boolean,italic:boolean}
type Block={level:number,spans:Span[]}

function editorContent(blocks:Block[]):JSONContent {
  return {type:'doc', content:blocks.map(block=>({
    type:block.level?'heading':'paragraph',
    attrs:block.level?{level:block.level}:undefined,
    content:block.spans.filter(span=>span.text).map(span=>({
      type:'text', text:span.text,
      marks:[...(span.bold?[{type:'bold'}]:[]),...(span.italic?[{type:'italic'}]:[])],
    })),
  }))};
}
export function ReportEditor({id}:{id:string}){
  const mount=useRef<HTMLDivElement>(null),controller=useRef<Editor|null>(null)
  const [version,setVersion]=useState(0),[status,note]=useState('Loading draft…'),[dirty,changed]=useState(false),[saving,wait]=useState(false)
  const [versions,setVersions]=useState<number[]>([])
  useEffect(()=>{
    let active=true
    if(version>1) fetch(apiURL('/api/runs/'+id+'/draft/history')).then(async response=>{
      if(!response.ok)throw Error('Could not load revision history.')
      const revisions=await response.json()
      if(active)setVersions(revisions)
    }).catch(error=>{if(active)note(String(error))})
    return ()=>{active=false}
  },[id,version])

  async function loadRevision(revision:number){
    wait(true)
    try {
      const response=await fetch(apiURL('/api/runs/'+id+'/draft/history/'+revision))
      if(!response.ok)throw Error('Could not open draft revision.')
      const prior=await response.json()
      controller.current?.commands.setContent(editorContent(prior.blocks))
      changed(true)
      note('Revision loaded. Save to create a new draft version.')
    } catch(error) {note(String(error))}
    finally {wait(false)}
  }

  useEffect(()=>{
    let active=true
    async function load(){
      const r=await fetch(apiURL('/api/runs/'+id+'/draft'))
      if(!r.ok)throw Error('Could not load the draft.')
      const draft=await r.json()
      if(!active||!mount.current)return
      const editor=new Editor({element:mount.current,extensions:[StarterKit.configure({
        heading:{levels:[1,2,3]},link:false,bulletList:false,orderedList:false,listItem:false,listKeymap:false,
        code:false,codeBlock:false,blockquote:false,horizontalRule:false,hardBreak:false,strike:false,underline:false,
        dropcursor:false,trailingNode:false
      })],editorProps:{attributes:{'aria-label':'Report draft',role:'textbox','aria-multiline':'true'}},
      content:editorContent(draft.blocks),
      onUpdate:()=>{changed(true);note('Unsaved changes')}})
      controller.current=editor;setVersion(draft.version);note(draft.version?'Saved draft':'Draft from evidence brief')
    }
    load().catch(e=>{if(active)note(String(e))})
    return ()=>{active=false;controller.current?.destroy();controller.current=null}
  },[id])
  useEffect(()=>{if(!dirty)return;const warn=(e:BeforeUnloadEvent)=>{e.preventDefault();e.returnValue=''};window.addEventListener('beforeunload',warn);return ()=>window.removeEventListener('beforeunload',warn)},[dirty])
  async function save(){
    const ed=controller.current;if(!ed)return
    wait(true);ed.setEditable(false, false)
    try{const blocks=(ed.getJSON().content||[]).map((b:JSONContent)=>({level:b.type==='heading'?b.attrs?.level:0,spans:(b.content||[]).map(s=>({text:s.text||'',bold:s.marks?.some(m=>m.type==='bold')||false,italic:s.marks?.some(m=>m.type==='italic')||false}))}))
      const r=await fetch(apiURL('/api/runs/'+id+'/draft'),{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({version,blocks})})
      const data=await r.json();if(!r.ok)throw Error(typeof data.detail==='string'?data.detail:'Draft exceeds editor limits.')
      setVersion(data.version);changed(false);note('Saved draft')
    }catch(e){note(String(e))}finally{ed.setEditable(true, false);wait(false)}
  }
  return <section className="panel draft"><header><h2>Report editor</h2><small aria-live="polite">{status}</small></header>
    <div className="tools"><button onClick={()=>controller.current?.chain().focus().toggleBold().run()}>Bold</button><button onClick={()=>controller.current?.chain().focus().toggleItalic().run()}>Italic</button><button onClick={()=>controller.current?.chain().focus().toggleHeading({level:2}).run()}>Heading</button><button onClick={()=>controller.current?.chain().focus().undo().run()}>Undo</button></div>
    {!!versions.length&&<label>Draft history<select aria-label="Draft history" value="" disabled={dirty||saving}
      onChange={event=>{if(event.target.value)void loadRevision(Number(event.target.value))}}>
      <option value="">Open a saved revision…</option>
      {versions.map(revision=><option key={revision} value={revision}>Version {revision}</option>)}
    </select></label>}
    <div ref={mount}/><div className="exports"><button className="primary" onClick={save} disabled={saving||!dirty}>Save draft</button>{!dirty&&version>0&&['md','html','docx','pdf'].map(fmt=><a key={fmt} href={apiURL('/api/runs/'+id+'/draft/'+fmt)}>Draft {fmt.toUpperCase()}</a>)}</div>
  </section>
}

