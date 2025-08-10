import { useState } from "react";
import { useChat } from "../context/ChatContext.jsx";

export default function HistoryPanel() {
  const { history, loadHistorySession, deleteHistorySession } = useChat();
  const [open, setOpen] = useState(false);

  return (
    <div className="history">
      <button className="btn btn-ghost" onClick={() => setOpen(v => !v)} aria-expanded={open} aria-controls="history-list">
        {open ? "Hide" : "History"}
      </button>
      {open && (
        <div id="history-list" className="history-list" role="list">
          {history.length === 0 ? (
            <div className="muted">No saved conversations yet.</div>
          ) : (
            history.map(h => (
              <div key={h.id} className="history-item" role="listitem">
                <button className="history-load" onClick={() => loadHistorySession(h.id)}>{h.title}</button>
                <button className="history-del" onClick={() => deleteHistorySession(h.id)} aria-label="Delete">
                  ×
                </button>
              </div>
            ))
          )}
        </div>
      )}
    </div>
  );
}


