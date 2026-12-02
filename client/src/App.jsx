import { useState, useEffect, useRef } from "react";
import "./App.css";

const API = "http://localhost:5000/api";
const SUGGESTIONS = [
  "Give me a summary of this data",
  "Which columns have missing values?",
  "What are the key trends?",
];

/* ---------------- Login / Signup ---------------- */
function AuthScreen({ onAuth }) {
  const [mode, setMode] = useState("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit() {
    setError("");
    setBusy(true);
    try {
      const res = await fetch(`${API}/${mode}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail);
      onAuth(data);
    } catch (e) {
      setError(e.message === "Failed to fetch" ? "Cannot reach the server" : e.message);
    }
    setBusy(false);
  }

  return (
    <div className="auth-page">
      <div className="auth-card">
        <div className="logo">📊</div>
        <h1>DataChat</h1>
        <p className="muted">Ask your data anything, in plain English.</p>
        <input placeholder="Email" value={email} onChange={(e) => setEmail(e.target.value)} />
        <input
          type="password"
          placeholder="Password (min 6 characters)"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && submit()}
        />
        {error && <div className="error">{error}</div>}
        <button className="primary" onClick={submit} disabled={busy}>
          {busy ? "Please wait..." : mode === "login" ? "Log in" : "Create account"}
        </button>
        <p className="muted small">
          {mode === "login" ? "New here? " : "Already have an account? "}
          <a onClick={() => { setMode(mode === "login" ? "signup" : "login"); setError(""); }}>
            {mode === "login" ? "Sign up" : "Log in"}
          </a>
        </p>
      </div>
    </div>
  );
}

/* ---------------- Main app ---------------- */
export default function App() {
  const [auth, setAuth] = useState(() => {
    try { return JSON.parse(localStorage.getItem("auth")); } catch { return null; }
  });

  if (!auth)
    return (
      <AuthScreen
        onAuth={(a) => { localStorage.setItem("auth", JSON.stringify(a)); setAuth(a); }}
      />
    );
  return (
    <Chat
      auth={auth}
      onLogout={() => { localStorage.removeItem("auth"); setAuth(null); }}
    />
  );
}

function Chat({ auth, onLogout }) {
  const [datasets, setDatasets] = useState([]);
  const [activeId, setActiveId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [preview, setPreview] = useState(null);
  const [showPreview, setShowPreview] = useState(false);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [theme, setTheme] = useState(localStorage.getItem("theme") || "light");
  const fileRef = useRef();
  const dictRef = useRef();
  const endRef = useRef();

  const active = datasets.find((d) => d.datasetId === activeId);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    localStorage.setItem("theme", theme);
  }, [theme]);

  useEffect(() => { loadDatasets(); }, []);
  useEffect(() => { endRef.current?.scrollIntoView({ behavior: "smooth" }); }, [messages]);

  // fetch wrapper that adds the token and logs out on 401
  async function api(path, opts = {}) {
    const res = await fetch(`${API}${path}`, {
      ...opts,
      headers: { ...(opts.headers || {}), Authorization: `Bearer ${auth.token}` },
    });
    if (res.status === 401) onLogout();
    return res;
  }

  async function loadDatasets() {
    try {
      const res = await api("/datasets");
      setDatasets(await res.json());
    } catch {
      setError("Cannot reach the server. Is Express running?");
    }
  }

  async function openDataset(id) {
    setActiveId(id);
    setError("");
    setShowPreview(false);
    setPreview(null);
    const [h, p] = await Promise.all([api(`/history/${id}`), api(`/preview/${id}`)]);
    if (h.ok) setMessages(await h.json());
    if (p.ok) setPreview(await p.json());
  }

  async function handleUpload(e) {
    const file = e.target.files[0];
    if (!file) return;
    setError("");
    const form = new FormData();
    form.append("file", file);
    try {
      const res = await api("/upload", { method: "POST", body: form });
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
      const res = await api(`/dictionary/${activeId}`, { method: "POST", body: form });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail);
      await loadDatasets();
    } catch (err) {
      setError(err.message);
    }
    e.target.value = "";
  }

  async function deleteDataset(id, ev) {
    ev.stopPropagation();
    if (!window.confirm("Delete this dataset and its chat history?")) return;
    await api(`/datasets/${id}`, { method: "DELETE" });
    if (id === activeId) { setActiveId(null); setMessages([]); }
    loadDatasets();
  }

  async function ask(text) {
    const q = (text ?? input).trim();
    if (!q || !activeId || loading) return;
    setInput("");
    setError("");
    setLoading(true);
    setMessages((m) => [...m, { question: q, pending: true, status: "Starting...", trace: [] }]);
    const patch = (fn) =>
      setMessages((m) => m.map((x, i) => (i === m.length - 1 ? { ...x, ...fn(x) } : x)));

    try {
      const res = await api("/ask/stream", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ dataset_id: activeId, question: q }),
      });
      if (!res.ok) throw new Error((await res.json()).detail);

      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const parts = buffer.split("\n\n");
        buffer = parts.pop();
        for (const part of parts) {
          if (!part.startsWith("data: ")) continue;
          const evt = JSON.parse(part.slice(6));
          if (evt.type === "status") patch(() => ({ status: evt.text }));
          else if (evt.type === "code")
            patch((x) => ({ trace: [...x.trace, { kind: "code", text: evt.code, attempt: evt.attempt }] }));
          else if (evt.type === "retry")
            patch((x) => ({ trace: [...x.trace, { kind: "error", text: evt.error }] }));
          else if (evt.type === "error") throw new Error(evt.detail);
          else if (evt.type === "final")
            patch(() => ({ pending: false, answer: evt.answer, code: evt.code, attempts: evt.attempts }));
        }
      }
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
        <button className="primary" onClick={() => fileRef.current.click()}>+ Upload CSV</button>
        <input ref={fileRef} type="file" accept=".csv" hidden onChange={handleUpload} />
        <div className="side-label">Your datasets</div>
        <ul>
          {datasets.map((d) => (
            <li key={d._id} className={d.datasetId === activeId ? "active" : ""} onClick={() => openDataset(d.datasetId)}>
              <div>
                <div className="fname">{d.filename}</div>
                <small>{d.rows} rows{d.hasDictionary ? " · dictionary" : ""}</small>
              </div>
              <button className="icon" title="Delete" onClick={(ev) => deleteDataset(d.datasetId, ev)}>✕</button>
            </li>
          ))}
          {datasets.length === 0 && <small className="empty">No datasets yet</small>}
        </ul>
        <div className="user-box">
          <div className="email" title={auth.email}>{auth.email}</div>
          <div className="user-actions">
            <button className="ghost" onClick={() => setTheme(theme === "light" ? "dark" : "light")}>
              {theme === "light" ? "🌙 Dark" : "☀️ Light"}
            </button>
            <button className="ghost" onClick={onLogout}>Log out</button>
          </div>
        </div>
      </aside>

      <main className="main">
        {!active ? (
          <div className="welcome">
            <h1>Ask your data anything</h1>
            <p className="muted">Upload a CSV and chat with it in plain English.</p>
            <button className="primary big" onClick={() => fileRef.current.click()}>Upload a CSV to start</button>
            {error && <div className="error">{error}</div>}
          </div>
        ) : (
          <>
            <div className="header">
              <div>
                <h2>{active.filename}</h2>
                <p className="muted small">{active.rows} rows · {active.columns.join(", ")}</p>
              </div>
              <div className="header-actions">
                <button className="soft" onClick={() => setShowPreview(!showPreview)}>
                  {showPreview ? "Hide preview" : "Preview data"}
                </button>
                <button className="soft" onClick={() => dictRef.current.click()}>
                  {active.hasDictionary ? "✓ Dictionary added (replace)" : "+ Add data dictionary"}
                </button>
                <input ref={dictRef} type="file" accept=".txt,.md" hidden onChange={handleDictionary} />
              </div>
            </div>

            {showPreview && preview && (
              <div className="preview">
                <table>
                  <thead><tr>{preview.columns.map((c) => <th key={c}>{c}</th>)}</tr></thead>
                  <tbody>
                    {preview.rows.map((r, i) => (
                      <tr key={i}>{preview.columns.map((c) => <td key={c}>{r[c]}</td>)}</tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            <div className="chat">
              {messages.length === 0 && (
                <div className="chips">
                  {SUGGESTIONS.map((s) => (
                    <button key={s} onClick={() => ask(s)}>{s}</button>
                  ))}
                </div>
              )}

              {messages.map((m, i) => (
                <div className="row" key={i}>
                  <div className="bubble user">{m.question}</div>
                  <div className="bubble bot">
                    {m.pending ? (
                      <div>
                        <span className="dots"><i></i><i></i><i></i></span>
                        <span className="status">{m.status}</span>
                        {(m.trace || []).map((t, j) =>
                          t.kind === "code" ? (
                            <details key={j} open>
                              <summary>Attempt {t.attempt}: code written</summary>
                              <pre>{t.text}</pre>
                            </details>
                          ) : (
                            <div key={j} className="trace-error">Failed: {t.text}</div>
                          )
                        )}
                      </div>
                    ) : (
                      <>
                        {m.answer}
                        {m.attempts > 1 && <div className="badge">Self-corrected after {m.attempts} attempts</div>}
                        {m.code && (
                          <details>
                            <summary>View generated code</summary>
                            <button className="copy" onClick={() => navigator.clipboard.writeText(m.code)}>Copy</button>
                            <pre>{m.code}</pre>
                          </details>
                        )}
                      </>
                    )}
                  </div>
                </div>
              ))}
              <div ref={endRef} />
            </div>

            {error && <div className="error wide">{error}</div>}

            <div className="composer">
              <div className="composer-box">
                <input
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  onKeyDown={(e) => e.key === "Enter" && ask()}
                  placeholder="Ask a question about your data..."
                />
                <button onClick={() => ask()} disabled={loading || !input.trim()}>Send</button>
              </div>
            </div>
          </>
        )}
      </main>
    </div>
  );
}