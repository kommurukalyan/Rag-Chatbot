import { useEffect } from "react";
import UploadForm from "./UploadForm";

interface Props {
  open: boolean;
  onClose: () => void;
  onUploaded?: () => void;
}

export default function UploadModal({ open, onClose, onUploaded }: Props) {
  useEffect(() => {
    if (!open) return;
    const h = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, [open, onClose]);

  if (!open) return null;
  return (
    <div className="overlay" onClick={onClose}>
      <div className="modal" role="dialog" aria-modal="true" onClick={(e) => e.stopPropagation()}>
        <div className="modal-head">
          <h3>Add company documents</h3>
          <button className="ghost" onClick={onClose}>Close</button>
        </div>
        <p className="muted">Files are chunked, embedded locally with Ollama and added to the knowledge base immediately.</p>
        <UploadForm onUploaded={onUploaded} />
      </div>
    </div>
  );
}