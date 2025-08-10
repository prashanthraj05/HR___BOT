import React, { useState } from "react";
import { searchEmployees } from "../api";
import RangeSlider from "../components/RangeSlider.jsx";
import { useChat } from "../context/ChatContext.jsx";

export default function Search() {
  // Example usage of history: we could surface a quick link to last saved chat (not rendering now)
  useChat();
  const [skillInput, setSkillInput] = useState("");
  const [skills, setSkills] = useState([]);
  const [minExp, setMinExp] = useState(0);
  const [maxExp, setMaxExp] = useState(20);
  const [availability, setAvailability] = useState("");
  const [domain, setDomain] = useState("");
  const [name, setName] = useState("");
  const [results, setResults] = useState(null);
  const [loading, setLoading] = useState(false);

  const addSkill = () => {
    const s = skillInput.trim();
    if (!s) return;
    if (!skills.includes(s)) setSkills([...skills, s]);
    setSkillInput("");
  };
  const removeSkill = (s) => setSkills(skills.filter(k => k !== s));

  const search = async () => {
    setLoading(true);
    try {
      const params = {};
      skills.forEach(s => { if (s) (params.skill ??= []).push(s); });
      if (minExp !== null && minExp !== undefined) params.min_experience = Number(minExp);
      if (maxExp !== null && maxExp !== undefined) params.max_experience = Number(maxExp);
      if (availability) params.availability = availability;
      if (domain) params.domain = domain;
      if (name) params.name = name;
      const data = await searchEmployees(params);
      setResults(data);
    } catch {
      setResults({ count: 0, results: [], error: "Failed to fetch" });
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="search-wrap">
      <div className="filters">
        <div className="field">
          <label>Skills</label>
          <div className="skills-row">
            <input
              placeholder="Add skill (Enter)"
              value={skillInput}
              onChange={e => setSkillInput(e.target.value)}
              onKeyDown={e => (e.key === "Enter" ? addSkill() : null)}
            />
        <button className="btn btn-secondary" onClick={addSkill}>Add</button>
          </div>
          <div className="chips">
            {skills.map(s => (
              <span key={s} className="chip" onClick={() => removeSkill(s)}>{s} ×</span>
            ))}
          </div>
        </div>

        <div className="field">
          <RangeSlider label="Minimum Experience" min={0} max={30} value={minExp} onChange={setMinExp} />
          <RangeSlider label="Maximum Experience" min={0} max={30} value={maxExp} onChange={setMaxExp} />
        </div>

        <div className="field">
          <label>Availability</label>
          <select value={availability} onChange={e => setAvailability(e.target.value)}>
            <option value="">Any</option>
            <option value="available">Available</option>
            <option value="busy">Busy</option>
          </select>
        </div>

        <div className="field">
          <label>Domain</label>
          <input value={domain} onChange={e => setDomain(e.target.value)} placeholder="e.g., healthcare" />
        </div>

        <div className="field">
          <label>Name contains</label>
          <input value={name} onChange={e => setName(e.target.value)} placeholder="e.g., Alice" />
        </div>

        <button className="btn btn-primary" onClick={search} disabled={loading}>
          {loading ? "Searching..." : "Search"}
        </button>
      </div>

      <div className="results">
        {!results ? (
          <div className="muted">Use filters and click Search.</div>
        ) : results.error ? (
          <div className="error">{results.error}</div>
        ) : (
          <>
            <div className="muted">Matches: {results.count}</div>
            <div className="cards">
              {results.results.map(emp => (
                <div key={emp.id} className="card">
                  <div className="card-title">{emp.name}</div>
                  <div className="card-row"><strong>Experience:</strong> {emp.experience_years} yrs</div>
                  <div className="card-row"><strong>Availability:</strong> <span className={`badge ${emp.availability === 'available' ? 'ok' : 'busy'}`}>{emp.availability}</span></div>
                  {emp.skills?.length ? <div className="card-row"><strong>Skills:</strong> {emp.skills.join(", ")}</div> : null}
                  {emp.projects?.length ? <div className="card-row"><strong>Projects:</strong> {emp.projects.join(", ")}</div> : null}
                  {emp.domains?.length ? <div className="card-row"><strong>Domains:</strong> {emp.domains.join(", ")}</div> : null}
                  {emp.certifications?.length ? <div className="card-row"><strong>Certs:</strong> {emp.certifications.join(", ")}</div> : null}
                </div>
              ))}
            </div>
          </>
        )}
      </div>
    </div>
  );
}
