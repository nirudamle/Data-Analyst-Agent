import { useState, useEffect, useRef } from "react";
import "./App.css";

const API = "http://localhost:5000/api";
const SUGGESTIONS = [
  "Give me a summary of this data",
  "Which columns have missing values?",
  "What are the key trends?",
];


export default function App() {
  const [datasets, setDatasets] = useState([]);
  const [activeId, setActiveId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const fileRef = useRef();
  const endRef = useRef();
  const dictRef = useRef();

  const active = datasets.find((d) => d.datasetId === activeId);

  useEffect(() => {
    loadDatasets();
  }, []);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  async function loadDatasets() {
    try {
      const res = await fetch(`${API}/datasets`);
      setDatasets(await res.json());
    } catch {
      setError("Cannot reach the server. Is Express running?");
    }
  }

  async function openDataset(id) {
    setActiveId(id);
    setError("");
    const res = await fetch(`${API}/history/${id}`);
    setMessages(await res.json());
  }

  async function handleUpload(e) {
    const file = e.target.files[0];
    if (!file) return;
    setError("");
    const form = new FormData();
    form.append("file", file);
    try {
      const res = await fetch(`${API}/upload`, { method: "POST", body: form });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail);
      await loadDatasets();
      await openDataset(data.dataset_id);
    } catch (err) {
      setError(err.message);
    }
    e.target.value = "";
  }
  async function handleDictionary(e) {
  const file = e.target.files[0];
  if (!file || !activeId) return;
  setError("");
  const form = new FormData();
  form.append("file", file);
  try {
    const res = await fetch(`${API}/dictionary/${activeId}`, { method: "POST", body: form });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail);
    await loadDatasets();
  } catch (err) {
    setError(err.message);
  }
  e.target.value = "";
}

  async function ask(text) {
    const q = (text ?? input).trim();
    if (!q || !activeId || loading) return;
    setInput("");
    setError("");
    setLoading(true);
    setMessages((m) => [...m, { question: q, pending: true }]);
    try {
      const res = await fetch(`${API}/ask`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ dataset_id: activeId, question: q }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail);
      setMessages((m) => [
        ...m.slice(0, -1),
        { question: q, answer: data.answer, code: data.code, attempts: data.attempts },
      ]);
    } catch (err) {
      setMessages((m) => m.slice(0, -1));
      setError(err.message);
    }
    setLoading(false);
  }

  return (
    <div className="app">
      <aside className="sidebar">
        <div className="brand">📊 DataChat</div>
        <button className="new-btn" onClick={() => fileRef.current.click()}>
          + Upload CSV
        </button>
        <input ref={fileRef} type="file" accept=".csv" hidden onChange={handleUpload} />
        <div className="side-label">Your datasets</div>
        <ul>
          {datasets.map((d) => (
            <li
              key={d._id}
              className={d.datasetId === activeId ? "active" : ""}
              onClick={() => openDataset(d.datasetId)}
            >
              {d.filename}
              <small>{d.rows} rows</small>
            </li>
          ))}
        </ul>
      </aside>

      <main className="main">
        {!active ? (
          <div className="welcome">
            <h1>Ask your data anything</h1>
            <p>Upload a CSV and chat with it in plain English.</p>
            <button className="new-btn big" onClick={() => fileRef.current.click()}>
              Upload a CSV to start
            </button>
            {error && <div className="error">{error}</div>}
          </div>
        ) : (
          <>
            <div className="header">
              <h2>{active.filename}</h2>
              <p>
                {active.rows} rows · {active.columns.join(", ")}
              </p>
              <button className="dict-btn" onClick={() => dictRef.current.click()}>
                {active.hasDictionary ? "✓ Data dictionary added (replace)" : "+ Add data dictionary"}
              </button>
              <input ref={dictRef} type="file" accept=".txt,.md" hidden onChange={handleDictionary} />
            </div>

            <div className="chat">
              {messages.length === 0 && (
                <div className="chips">
                  {SUGGESTIONS.map((s) => (
                    <button key={s} onClick={() => ask(s)}>
                      {s}
                    </button>
                  ))}
                </div>
              )}

              {messages.map((m, i) => (
                <div className="row" key={i}>
                  <div className="bubble user">{m.question}</div>
                  <div className="bubble bot">
                    {m.pending ? (
                      <span className="dots">
                        <i></i><i></i><i></i>
                      </span>
                    ) : (
                      <>
                        {m.answer}
                        {m.attempts > 1 && (
                          <div className="badge">Self-corrected after {m.attempts} attempts</div>
                        )}
                        <details>
                          <summary>View generated code</summary>
                          <pre>{m.code}</pre>
                        </details>
                      </>
                    )}
                  </div>
                </div>
              ))}
              <div ref={endRef} />
            </div>

            {error && <div className="error">{error}</div>}

            <div className="composer">
              <div className="composer-box">
                <input
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  onKeyDown={(e) => e.key === "Enter" && ask()}
                  placeholder="Ask a question about your data..."
                />
                <button onClick={() => ask()} disabled={loading || !input.trim()}>
                  Send
                </button>
              </div>
            </div>
          </>
        )}
      </main>
    </div>
  );
}