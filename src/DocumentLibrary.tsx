import {apiURL} from "./workspace";
import { useEffect, useState } from "react";

type DocumentRecord = { id: string; name: string; page_count: number };
type Props = {
  selected: string[];
  select: (ids: string[]) => void;
  semantic: boolean;
  setSemantic: (enabled: boolean) => void;
};

export function DocumentLibrary({ selected, select, semantic, setSemantic }: Props) {
  const [documents, setDocuments] = useState<DocumentRecord[]>([]);
  const [available, setAvailable] = useState(false);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  useEffect(() => {
    let active = true;
    fetch(apiURL("/api/library")).then(async response => {
      if (!response.ok) throw Error("Could not open document library.");
      const inventory = await response.json();
      if (active) { setDocuments(inventory.documents); setAvailable(inventory.semantic); }
    }).catch(error => { if (active) setMessage(String(error)); });
    return () => { active = false; };
  }, []);

  async function add(file: File) {
    setBusy(true);
    setMessage("");
    try {
      if (file.size > 8 * 1024 ** 2) throw Error("Choose a file up to 8 MiB.");
      const content = await new Promise<string>((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(String(reader.result).split(",")[1]);
        reader.onerror = () => reject(Error("Could not read file."));
        reader.readAsDataURL(file);
      });
      const response = await fetch(apiURL("/api/library"), { method: "POST", headers: {"Content-Type":"application/json"},
        body: JSON.stringify({name:file.name, content}) });
      const doc = await response.json();
      if (!response.ok) throw Error(typeof doc.detail === "string" ? doc.detail : "Import failed.");
      setDocuments(list => [...list.filter(item => item.id !== doc.id), doc]);
      if (!selected.includes(doc.id) && selected.length < 6) select([...selected, doc.id]);
      setMessage("Imported " + doc.name);
    } catch (error) { setMessage(String(error)); }
    finally { setBusy(false); }
  }
  return <fieldset className="library"><legend>Private document library</legend>
    {documents.map(doc => <label key={doc.id}><input type="checkbox" checked={selected.includes(doc.id)}
      disabled={busy || (!selected.includes(doc.id) && selected.length === 6)}
      onChange={event => select(event.target.checked ? [...selected, doc.id] : selected.filter(id => id !== doc.id))}/>
      {doc.name} <small>{doc.page_count} text sections</small></label>)}
    <label className="upload">{busy ? "Importing…" : "Import PDF, Word or text"}
      <input type="file" disabled={busy} accept=".pdf,.docx,.txt,.md" onChange={event => {
        const file = event.target.files?.[0]; if (file) void add(file); event.target.value = "";
      }}/></label>
    {selected.length > 0 && <label><input type="checkbox" disabled={!available} checked={semantic && available}
      onChange={event => setSemantic(event.target.checked)}/> Semantic search
      {!available && <small>Run scripts/setup_embeddings.py to install the local model.</small>}</label>}
    <small aria-live="polite">{message}</small></fieldset>;
}

