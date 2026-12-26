import { useState } from "react";

const API_BASE = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

export default function IntelligencePage() {
  const [query, setQuery] = useState("sbi-kyc-urgent-verify.example");
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function handleAnalyze(e) {
    e.preventDefault();
    if (!query.trim()) return;
    setLoading(true);
    setError("");
    try {
      const res = await fetch(
        `${API_BASE}/api/intelligence/analyze?indicator=${encodeURIComponent(query.trim())}`
      );
      if (!res.ok) throw new Error("Failed to analyze indicator");
      const json = await res.json();
      setData(json);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <section style={{ maxWidth: 900, margin: "0 auto", padding: "1rem" }}>
      <h2>AI Risk Analysis, Timeline & Graph</h2>
      <p style={{ opacity: 0.8, marginBottom: "1rem" }}>
        Try demo indicators: <code>sbi-kyc-urgent-verify.example</code>,{" "}
        <code>+919876543210</code>, or <code>onlinesbi.sbi</code>
      </p>

      <form onSubmit={handleAnalyze} style={{ display: "flex", gap: "0.5rem", marginBottom: "1.5rem" }}>
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Enter URL, domain, or phone number..."
          style={{ flex: 1, padding: "0.75rem", borderRadius: 8, border: "1px solid #ccc" }}
        />
        <button type="submit" disabled={loading} style={{ padding: "0.75rem 1.25rem" }}>
          {loading ? "Analyzing..." : "Analyze"}
        </button>
      </form>

      {error && <p style={{ color: "crimson" }}>{error}</p>}

      {data && (
        <div style={{ display: "grid", gap: "1.25rem" }}>
          {/* Risk Card */}
          <div style={{ padding: "1rem", border: "1px solid #ddd", borderRadius: 10 }}>
            <h3>
              Risk Band:{" "}
              <span
                style={{
                  color:
                    data.risk.risk_band === "HIGH"
                      ? "#dc2626"
                      : data.risk.risk_band === "MEDIUM"
                      ? "#d97706"
                      : "#16a34a",
                }}
              >
                {data.risk.risk_band} ({data.risk.risk_score}/100)
              </span>
            </h3>
            <p>
              <strong>Normalized:</strong> {data.normalized_indicator} ({data.risk.indicator_type}) |{" "}
              <strong>ML Probability:</strong> {data.risk.ml_probability} |{" "}
              <strong>Confidence:</strong> {data.risk.confidence}
            </p>
            <ul>
              {data.risk.reasons.map((r, i) => (
                <li key={i}>{r}</li>
              ))}
            </ul>
            <p style={{ fontSize: "0.85rem", opacity: 0.75, marginTop: "0.5rem" }}>
              <em>{data.risk.uncertainty_notice}</em>
            </p>
          </div>

          {/* Historical Timeline */}
          <div style={{ padding: "1rem", border: "1px solid #ddd", borderRadius: 10 }}>
            <h3>Historical Timeline</h3>
            <p style={{ fontSize: "0.9rem" }}>
              <strong>First Seen:</strong> {data.first_seen || "N/A"} |{" "}
              <strong>Last Seen:</strong> {data.last_seen || "N/A"}
            </p>
            {data.timeline.length === 0 ? (
              <p>No historical records found in available sources.</p>
            ) : (
              <ul>
                {data.timeline.map((item) => (
                  <li key={item.id} style={{ marginBottom: "0.5rem" }}>
                    <strong>{new Date(item.observed_at).toLocaleDateString()}</strong> —{" "}
                    <strong>{item.source_name}</strong> [{item.status}]
                    <br />
                    <span>{item.summary}</span>
                  </li>
                ))}
              </ul>
            )}
          </div>

          {/* Graph Connections */}
          <div style={{ padding: "1rem", border: "1px solid #ddd", borderRadius: 10 }}>
            <h3>Graph Intelligence ({data.graph.nodes.length} Nodes, {data.graph.edges.length} Links)</h3>
            <div style={{ display: "flex", flexWrap: "wrap", gap: "0.5rem", marginBottom: "0.75rem" }}>
              {data.graph.nodes.map((node) => (
                <span
                  key={node.id}
                  style={{
                    padding: "0.35rem 0.75rem",
                    borderRadius: 999,
                    background:
                      node.type === "Indicator"
                        ? "#fee2e2"
                        : node.type === "Case"
                        ? "#dbeafe"
                        : "#f3f4f6",
                    color: "#111",
                    fontSize: "0.85rem",
                  }}
                >
                  <strong>{node.type}:</strong> {node.label}
                </span>
              ))}
            </div>
            <ul>
              {data.graph.edges.map((edge, idx) => (
                <li key={idx} style={{ fontSize: "0.9rem" }}>
                  <code>{edge.source}</code> — <em>{edge.relation}</em> → <code>{edge.target}</code>
                </li>
              ))}
            </ul>
            <p style={{ fontSize: "0.85rem", opacity: 0.75 }}>
              <em>{data.graph.note}</em>
            </p>
          </div>
        </div>
      )}
    </section>
  );
}