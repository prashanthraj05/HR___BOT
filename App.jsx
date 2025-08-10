import React from "react";
import { Routes, Route, NavLink } from "react-router-dom";
import Navbar from "./components/Navbar.jsx";
import Chat from "./pages/Chat.jsx";
import Search from "./pages/Search.jsx";

export default function App() {
  return (
    <div className="app">
      <Navbar />
      <div className="content">
        <Routes>
          <Route path="/" element={<Chat />} />
          <Route path="/search" element={<Search />} />
        </Routes>
      </div>
    </div>
  );
}
