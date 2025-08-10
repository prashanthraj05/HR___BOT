import React, { createContext, useContext, useMemo, useState, useCallback, useEffect } from "react";

const ChatContext = createContext(null);

const DEFAULT_GREETING = { role: "bot", text: "Hi! Ask me about people, skills, domains, or policies." };

const HISTORY_KEY = "hr_chat_history";

function loadHistory() {
  try {
    const raw = localStorage.getItem(HISTORY_KEY);
    const list = raw ? JSON.parse(raw) : [];
    return Array.isArray(list) ? list : [];
  } catch {
    return [];
  }
}

function saveHistory(list) {
  try {
    localStorage.setItem(HISTORY_KEY, JSON.stringify(list));
  } catch {}
}

export function ChatProvider({ children }) {
  const [messages, setMessages] = useState([DEFAULT_GREETING]);
  const [history, setHistory] = useState(() => loadHistory());

  const appendMessage = useCallback((msg) => {
    setMessages((prev) => [...prev, msg]);
  }, []);

  const clearMessages = useCallback(() => {
    setMessages([DEFAULT_GREETING]);
  }, []);

  const saveCurrentToHistory = useCallback((title) => {
    let createdItem = null;
    setHistory((prev) => {
      const now = new Date();
      const display = title ||
        (messages.find((m) => m.role === "user")?.text?.slice(0, 60) || `Session ${now.toLocaleString()}`);
      const item = {
        id: now.getTime(),
        title: display,
        createdAt: now.toISOString(),
        messages,
      };
      createdItem = item;
      const list = [item, ...prev].slice(0, 50);
      saveHistory(list);
      return list;
    });
    return createdItem;
  }, [messages]);

  const loadHistorySession = useCallback((id) => {
    const item = history.find((h) => h.id === id);
    if (item && Array.isArray(item.messages) && item.messages.length) {
      setMessages(item.messages);
    }
  }, [history]);

  const deleteHistorySession = useCallback((id) => {
    setHistory((prev) => {
      const list = prev.filter((h) => h.id !== id);
      saveHistory(list);
      return list;
    });
  }, []);

  // keep history in sync if it changes elsewhere
  useEffect(() => {
    const onStorage = (e) => {
      if (e.key === HISTORY_KEY) setHistory(loadHistory());
    };
    window.addEventListener("storage", onStorage);
    return () => window.removeEventListener("storage", onStorage);
  }, []);

  const value = useMemo(() => ({
    messages,
    setMessages,
    appendMessage,
    clearMessages,
    history,
    saveCurrentToHistory,
    loadHistorySession,
    deleteHistorySession,
  }), [messages, appendMessage, clearMessages, history, saveCurrentToHistory, loadHistorySession, deleteHistorySession]);

  return (
    <ChatContext.Provider value={value}>{children}</ChatContext.Provider>
  );
}

export function useChat() {
  const ctx = useContext(ChatContext);
  if (!ctx) throw new Error("useChat must be used within ChatProvider");
  return ctx;
}


