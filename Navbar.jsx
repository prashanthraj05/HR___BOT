import React, { useState } from "react";
import { NavLink } from "react-router-dom";
import ThemeToggle from "./ThemeToggle.jsx";
import HistoryPanel from "./HistoryPanel.jsx";

export default function Navbar() {
  const [open, setOpen] = useState(false);

  const close = () => setOpen(false);

  return (
    <>
      <nav className="topnav advanced-nav" aria-label="Primary">
        <div className="brand" title="HR Bot – Smart HR assistant">
          <img className="brand-logo" src="/src/assets/hr_logo.svg" alt="HR Bot" />
          <div className="brand-meta">
            <div className="brand-title gradient-text">HR&nbsp;Bot</div>
          </div>
        </div>

        <div className="links desktop-only">
          <NavLink to="/" end className="nav-link" onClick={close}>Chat</NavLink>
          <NavLink to="/search" className="nav-link" onClick={close}>Employee Search</NavLink>
          <ThemeToggle />
          <HistoryPanel />
        </div>

        <button
          className="nav-toggle mobile-only"
          aria-expanded={open}
          aria-controls="mobile-menu"
          onClick={() => setOpen(v => !v)}
        >
          <span className="sr-only">Toggle navigation</span>
          <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <line x1="3" y1="6" x2="21" y2="6"/>
            <line x1="3" y1="12" x2="21" y2="12"/>
            <line x1="3" y1="18" x2="21" y2="18"/>
          </svg>
        </button>
      </nav>

      <div id="mobile-menu" className={`mobile-menu ${open ? "open" : ""}`}>
        <div className="mobile-menu-inner">
          <NavLink to="/" end className="nav-link" onClick={close}>Chat</NavLink>
          <NavLink to="/search" className="nav-link" onClick={close}>Employee Search</NavLink>
          <div className="menu-actions">
            <ThemeToggle />
            <HistoryPanel />
          </div>
        </div>
      </div>
    </>
  );
}


