import { useEffect, useRef, useState } from "react";
import { apiURL } from "./workspace";

type Inventory = { models: string[]; available: boolean };
type LoadedModel = { name: string; size_vram: number };
const choices = [
  { name: "qwen3:1.7b", size: "1.4 GB" },
  { name: "qwen3:4b-instruct", size: "2.5 GB" },
];

export function ModelManager({ inventory, refresh }: {
  inventory: Inventory;
  refresh: () => Promise<unknown>;
}) {
  const [loaded, setLoaded] = useState<LoadedModel[]>([]);
  const [status, setStatus] = useState("");
  const [progress, setProgress] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const controller = useRef<AbortController | null>(null);

  async function refreshLoaded() {
    const response = await fetch(apiURL("/api/models/loaded"));
    if (!response.ok) throw Error("Could not read Ollama's loaded models.");
    setLoaded(await response.json());
  }

  useEffect(() => {
    if (inventory.available) void refreshLoaded().catch(error => setStatus(error.message));
    else setLoaded([]);
  }, [inventory.available]);
  useEffect(() => () => controller.current?.abort(), []);

  async function download(model: string) {
    const transfer = new AbortController();
    controller.current = transfer;
    setBusy(true);
    setProgress(null);
    setStatus("Connecting to the model registry…");
    try {
      const response = await fetch(apiURL("/api/models/download"), {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ model }), signal: transfer.signal,
      });
      if (!response.ok || !response.body) throw Error("Could not start model download.");
      const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
      let pending = "";
      let complete = false;
      try {
        while (true) {
          const { value, done } = await reader.read();
          if (done) break;
          const lines = (pending + value).split("\n");
          pending = lines.pop() ?? "";
          for (const line of lines.filter(Boolean)) {
            const event = JSON.parse(line);
            if (event.error) throw Error(event.error);
            complete = event.status === "success";
            setStatus(complete ? model + " is installed." : String(event.status));
            setProgress(event.total > 0 ? 100 * Math.min(1, event.completed / event.total) : null);
          }
        }
      } finally {
        await reader.cancel().catch(() => undefined);
      }
      if (!complete) throw Error("Download closed before completion.");
    } catch (error) {
      setStatus(transfer.signal.aborted ? "Download cancelled." : String(error));
    } finally {
      controller.current = null;
      setBusy(false);
      setProgress(null);
      if (!transfer.signal.aborted) await refresh();
    }
  }

  async function unload(model: string) {
    setBusy(true);
    try {
      const response = await fetch(apiURL("/api/models/unload"), {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ model }),
      });
      if (!response.ok) throw Error((await response.json()).detail);
      await refreshLoaded();
      setStatus(model + " unloaded from memory.");
    } catch (error) {
      setStatus(String(error));
    } finally {
      setBusy(false);
    }
  }

  return <section className="panel">
    <header><h2>Ollama inventory</h2><button disabled={busy} onClick={async () => {
      await refresh();
      await refreshLoaded().catch(error => setStatus(error.message));
    }}>Refresh</button></header>
    <p>{inventory.available ? "Ollama connected on this device." : "Start Ollama to manage local models."}</p>
    {inventory.models.map(name => {
      const resident = loaded.find(model => model.name === name);
      return <div className="stage" key={name}><div><strong>{name}</strong>
        <small>{resident ? "Loaded · " + Math.round(resident.size_vram / 1048576) + " MiB GPU" : "Installed"}</small></div>
        {resident && <button disabled={busy} onClick={() => void unload(name)}>Unload</button>}
      </div>;
    })}
    {inventory.available && <><h3>Download a local model</h3>
      <p className="muted">Downloads use Ollama’s public registry. Inference runs on this device.</p>
      {choices.map(choice => <button key={choice.name} disabled={busy}
        onClick={() => void download(choice.name)}>
        {inventory.models.includes(choice.name) ? "Check " : "Download "}{choice.name} · {choice.size}
      </button>)}
    </>}
    <p aria-live="polite">{status}</p>
    {progress !== null && <progress aria-label="Download progress" value={progress} max={100}/>}
    {controller.current && <button onClick={() => controller.current?.abort()}>Cancel download</button>}
  </section>;
}
