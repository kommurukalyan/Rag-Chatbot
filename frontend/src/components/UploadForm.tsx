import { useRef, useState, type FormEvent } from "react";
import { uploadDoc } from "../api";

interface Props {
  onUploaded?: () => void;
}

interface UploadStatus {
  ok: boolean;
  msg: string;
}

export default function UploadForm({ onUploaded }: Props) {
  const [files, setFiles] = useState<File[]>([]);
  const [status, setStatus] = useState<UploadStatus[]>([]);
  const [busy, setBusy] = useState(false);
  const [drag, setDrag] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  function pick(list: FileList | null) {
    setFiles(list ? Array.from(list) : []);
    setStatus([]);
  }

  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!files.length) return;
    setBusy(true);
    setStatus([]);
    const out: UploadStatus[] = [];
    for (const f of files) {
      try {
        const r = await uploadDoc(f);
        out.push({ ok: true, msg: `${r.filename}: ${r.chunks_added} chunks indexed` });
      } catch (err) {
        const reason = err instanceof Error ? err.message : String(err);
        out.push({ ok: false, msg: `${f.name}: ${reason}` });
      }
      setStatus([...out]);
    }
    setBusy(false);
    setFiles([]);
    if (inputRef.current) inputRef.current.value = "";
    onUploaded?.();
  }

  return (
    <form onSubmit={submit} className="upload">
      <div
        className={`drop ${drag ? "over" : ""}`}
        onClick={() => inputRef.current?.click()}
        onDragOver={(e) => { e.preventDefault(); setDrag(true); }}
        onDragLeave={() => setDrag(false)}
        onDrop={(e) => { e.preventDefault(); setDrag(false); pick(e.dataTransfer.files); }}
      >
        {files.length
          ? files.map((f) => f.name).join(", ")
          : "Drop files here or click to browse (.pdf .txt .md .docx)"}
      </div>
      <input ref={inputRef} type="file" multiple hidden accept=".pdf,.txt,.md,.docx"
             onChange={(e) => pick(e.target.files)} />
      <button type="submit" disabled={busy || !files.length}>
        {busy ? "Indexing…" : "Upload & Index"}
      </button>
      {status.map((s, i) => (
        <p key={i} className={`note ${s.ok ? "ok" : "bad"}`}>{s.msg}</p>
      ))}
    </form>
  );
}
