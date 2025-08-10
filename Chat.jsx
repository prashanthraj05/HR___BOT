import React, { useState, useRef, useEffect } from "react";
import { chatAsk } from "../api";
import MessageBubble from "../components/MessageBubble.jsx";
import Loader from "../components/Loader.jsx";
import { useChat } from "../context/ChatContext.jsx";

export default function Chat() {
  const { messages, setMessages, saveCurrentToHistory } = useChat();
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const endRef = useRef(null);
  const inputRef = useRef(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  // clear on full refresh naturally; we no longer persist current session in localStorage

  const send = async () => {
    const q = input.trim();
    if (!q || loading) return;
    setMessages(prev => [...prev, { role: "user", text: q }]);
    setInput("");
    setLoading(true);
    try {
      const res = await chatAsk(q);
      const text = res.answer ?? "No response from model.";
      setMessages(prev => [...prev, { role: "bot", text }]);
    } catch {
      setMessages(prev => [...prev, { role: "bot", text: "⚠️ Could not reach backend." }]);
    } finally {
      setLoading(false);
    }
  };

  const onKey = (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      send();
    }
  };

  // auto-resize textarea
  useEffect(() => {
    if (!inputRef.current) return;
    inputRef.current.style.height = "auto";
    inputRef.current.style.height = Math.min(inputRef.current.scrollHeight, 180) + "px";
  }, [input]);

  const suggestions = [
    "List available React + Node developers",
    "Who has 5+ yrs in Data Engineering?",
    "Policies on remote work",
    "People with AWS + Terraform",
  ];

  const saveConversation = () => {
    const saved = saveCurrentToHistory();
    // Provide quick feedback via a tiny ephemeral message bubble
    if (saved) {
      setMessages(prev => [...prev, { role: "bot", text: "Conversation saved to history." }]);
    }
  };

  return (
    <div className="chat-wrap">
      <div className="chat-box" aria-live="polite">
        {messages.map((m, i) => <MessageBubble key={i} role={m.role} text={m.text} />)}
        {loading && <Loader />}
        <div ref={endRef} />
      </div>

      <div className="suggestions" aria-label="Suggestions">
        {suggestions.map((s, idx) => (
          <button key={idx} className="tag" onClick={() => setInput(s)}>{s}</button>
        ))}
      </div>

      <div className="input-panel">
        <textarea
          ref={inputRef}
          placeholder="e.g., Find Python + AWS developers with 3+ years"
          value={input}
          onChange={e => setInput(e.target.value)}
          onKeyDown={onKey}
          rows={2}
          aria-label="Message"
        />
        <button className="btn btn-primary send-btn" onClick={send} disabled={loading} aria-label="Send message">
          <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="m22 2-7 20-4-9-9-4Z"/><path d="M22 2 11 13"/></svg>
          Send
        </button>
        <button className="btn btn-secondary" onClick={saveConversation} aria-label="Save conversation">Save</button>
      </div>
      <div className="kbd-hint">Press Enter to send • Shift+Enter for new line</div>
    </div>
  );
}
