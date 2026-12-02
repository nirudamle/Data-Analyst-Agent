import { useState } from "react";

const API = "http://localhost:5000/api";

export default function App() {
  const [datasetId, setDatasetId] = useState(null);
  const [info, setInfo] = useState(null);
  const [question, setQuestion] = useState("");
  const [response, setResponse] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function handleUpload(e) {
    const file = e.target.files[0];
    if (!file) return;
    setError("");
    const form = new FormData();
    form.append("file", file);
    try {
      const res = await fetch(`${API}/upload`, { method: "POST", body: form });
      if (!res.ok) throw new Error((await res.json()).detail);
      const data = await res.json();
      setDatasetId(data.dataset_id);
      setInfo(data);
      setResponse(null);
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleAsk() {
    if (!question.trim()) return;
    setLoading(true);
    setError("");
    setResponse(null);
    try {
      const res = await fetch(`${API}/ask`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ dataset_id: datasetId, question }),
      });
      if (!res.ok) throw new Error((await res.json()).detail);
      setResponse(await res.json());
    } catch (err) {
      setError(err.message);
    }
    setLoading(false);
  }

  return (
    <div style={{ maxWidth: 700, margin: "40px auto", fontFamily: "sans-serif" }}>
      <h1>Data Analyst Agent</h1>

      <input type="file" accept=".csv" onChange={handleUpload} />
      {info && (
        <p>
          Loaded {info.rows} rows. Columns: {info.columns.join(", ")}
        </p>
      )}

      {datasetId && (
        <div style={{ marginTop: 20 }}>
          <input
            style={{ width: "70%", padding: 8 }}
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && handleAsk()}
            placeholder="Ask a question about your data..."
          />
          <button onClick={handleAsk} disabled={loading} style={{ padding: 8, marginLeft: 8 }}>
            {loading ? "Thinking..." : "Ask"}
          </button>
        </div>
      )}

      {error && <p style={{ color: "red" }}>Error: {error}</p>}

      {response && (
        <div style={{ marginTop: 20 }}>
          <h3>Answer</h3>
          <p>{response.answer}</p>
          <details>
            <summary>Show generated code (attempts: {response.attempts})</summary>
            <pre style={{ background: "#f4f4f4", padding: 10, overflowX: "auto" }}>
              {response.code}
            </pre>
          </details>
        </div>
      )}
    </div>
  );
}