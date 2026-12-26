import { useState } from "react";

const API_BASE =
  import.meta.env.VITE_API_URL ||
  import.meta.env.VITE_API_BASE_URL ||
  "http://127.0.0.1:8000";

function authHeaders(extra = {}) {
  const token = localStorage.getItem("scamgraph_access_token");
  return token ? { Authorization: `Bearer ${token}`, ...extra } : { ...extra };
}

const NODE_COLORS = {
  Indicator: { fill: "#7f1d1d", stroke: "#f87171", badge: "#f87171" },
  Source: { fill: "#0c4a6e", stroke: "#38bdf8", badge: "#38bdf8" },
  Case: { fill: "#3b0764", stroke: "#a78bfa", badge: "#a78bfa" },
  Report: { fill: "#78350f", stroke: "#fbbf24", badge: "#fbbf24" },
};

const RISK_STYLES = {
  HIGH: { color: "#f87171", bg: "rgba(248, 113, 113, 0.14)", border: "#ef4444" },
  MEDIUM: { color: "#fbbf24", bg: "rgba(251, 191, 36, 0.14)", border: "#f59e0b" },
  LOW: { color: "#4ade80", bg: "rgba(74, 222, 128, 0.14)", border: "#22c55e" },
};

function truncateLabel(text, max = 20) {
  if (!text) return "";
  return text.length > max ? `${text.slice(0, max - 1)}…` : text;
}

function formatDate(iso) {
  if (!iso) return "N/A";
  const normalized = /([zZ]|[+-]\d{2}:\d{2})$/.test(iso) ? iso : `${iso}Z`;
  const d = new Date(normalized);
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleString("en-IN");
}

function IndicatorGraph({ graph, centerId }) {
  const nodes = graph?.nodes || [];
  const edges = graph?.edges || [];

  if (nodes.length === 0) return null;

  const width = 680;
  const height = 320;
  const cx = width / 2;
  const cy = height / 2;
  const radius = Math.min(width, height) / 2 - 60;

  const positions = {};
  const centerNode = nodes.find((n) => n.id === centerId) || nodes[0];
  positions[centerNode.id] = { x: cx, y: cy };

  const others = nodes.filter((n) => n.id !== centerNode.id);
  others.forEach((node, idx) => {
    const angle = (2 * Math.PI * idx) / others.length - Math.PI / 2;
    positions[node.id] = {
      x: cx + radius * Math.cos(angle),
      y: cy + radius * Math.sin(angle),
    };
  });

  return (
    <div>
      <svg
        viewBox={`0 0 ${width} ${height}`}
        style={{
          width: "100%",
          height: "auto",
          background: "#09111c",
          border: "1px solid #243447",
          borderRadius: 10,
          marginBottom: "0.75rem",
        }}
      >
        {edges.map((edge, idx) => {
          const from = positions[edge.source];
          const to = positions[edge.target];
          if (!from || !to) return null;
          const mx = (from.x + to.x) / 2;
          const my = (from.y + to.y) / 2;
          return (
            <g key={`edge-${idx}`}>
              <line
                x1={from.x}
                y1={from.y}
                x2={to.x}
                y2={to.y}
                stroke="#3b5169"
                strokeWidth={1.8}
              />
              <text
                x={mx}
                y={my - 5}
                textAnchor="middle"
                fill="#94a3b8"
                fontSize={10}
              >
                {edge.relation}
              </text>
            </g>
          );
        })}

        {nodes.map((node) => {
          const pos = positions[node.id];
          if (!pos) return null;
          const palette = NODE_COLORS[node.type] || NODE_COLORS.Source;
          const isCenter = node.id === centerNode.id;
          const r = isCenter ? 30 : 22;

          return (
            <g key={node.id}>
              <title>{`${node.type}: ${node.label}`}</title>
              <circle
                cx={pos.x}
                cy={pos.y}
                r={r}
                fill={palette.fill}
                stroke={palette.stroke}
                strokeWidth={isCenter ? 3 : 2}
              />
              <text
                x={pos.x}
                y={pos.y + 3}
                textAnchor="middle"
                fill="#f8fafc"
                fontSize={isCenter ? 9 : 8}
                fontWeight="bold"
              >
                {node.type.toUpperCase()}
              </text>
              <text
                x={pos.x}
                y={pos.y + r + 14}
                textAnchor="middle"
                fill="#cbd5e1"
                fontSize={10}
              >
                {truncateLabel(node.label, isCenter ? 28 : 22)}
              </text>
            </g>
          );
        })}
      </svg>

      <div style={{ display: "flex", flexWrap: "wrap", gap: "0.5rem", marginBottom: "0.75rem" }}>
        {nodes.map((node) => {
          const palette = NODE_COLORS[node.type] || NODE_COLORS.Source;
          return (
            <span
              key={`pill-${node.id}`}
              style={{
                padding: "0.25rem 0.65rem",
                borderRadius: 999,
                fontSize: "0.78rem",
                background: "#111c2d",
                border: `1px solid ${palette.badge}`,
                color: "#e2e8f0",
              }}
            >
              <strong style={{ color: palette.badge }}>{node.type}:</strong> {node.label}
            </span>
          );
        })}
      </div>

      <p style={{ fontSize: "0.82rem", color: "#94a3b8", margin: 0 }}>
        <em>{graph.note}</em>
      </p>
    </div>
  );
}

export default function DashboardPage({ user }) {
  const isAdmin = user?.role === "admin";
  const [mode, setMode] = useState("website");
  const [query, setQuery] = useState("");
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [seeding, setSeeding] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  async function runAnalysis(target) {
    const trimmed = target.trim();
    if (!trimmed) return;
    setLoading(true);
    setError("");
    setNotice("");
    try {
      const res = await fetch(
        `${API_BASE}/api/intelligence/analyze?indicator=${encodeURIComponent(trimmed)}`
      );
      if (!res.ok) {
        throw new Error(`API returned ${res.status}. Check that the backend is running on port 8000.`);
      }
      const json = await res.json();
      setData(json);
    } catch (err) {
      setError(err.message || "Failed to analyze indicator.");
    } finally {
      setLoading(false);
    }
  }

  function handleSubmit(e) {
    e.preventDefault();
    runAnalysis(query);
  }

  async function handleSeedDemo() {
    setSeeding(true);
    setError("");
    setNotice("");
    try {
      const res = await fetch(`${API_BASE}/api/intelligence/seed-demo`, {
        method: "POST",
        headers: authHeaders(),
      });
      if (!res.ok) {
        const errBody = await res.json().catch(() => ({}));
        throw new Error(errBody.detail || `Could not seed demo data (HTTP ${res.status}).`);
      }
      const json = await res.json();
      setNotice(json.message || "Demo data ready.");
      if (query.trim()) {
        await runAnalysis(query);
      }
    } catch (err) {
      setError(err.message || "Failed to seed demo data.");
    } finally {
      setSeeding(false);
    }
  }

  function applyDemo(type, value) {
    setMode(type);
    setQuery(value);
    runAnalysis(value);
  }

  const riskStyle =
    data?.risk?.risk_band && RISK_STYLES[data.risk.risk_band]
      ? RISK_STYLES[data.risk.risk_band]
      : RISK_STYLES.LOW;

  return (
    <section
      style={{
        background: "#101a2a",
        border: "1px solid #223247",
        borderRadius: 14,
        padding: "1.75rem",
        color: "#e2e8f0",
      }}
    >
      <p
        style={{
          fontSize: "0.72rem",
          letterSpacing: "0.14em",
          textTransform: "uppercase",
          color: "#5adbb5",
          fontWeight: 700,
          margin: "0 0 0.4rem",
        }}
      >
        SCAM DETECTION SYSTEM
      </p>

      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "flex-start",
          flexWrap: "wrap",
          gap: "0.75rem",
          marginBottom: "1rem",
        }}
      >
        <div>
          <h2 style={{ margin: "0 0 0.3rem", fontSize: "1.5rem", color: "#f8fafc" }}>
            Verify suspicious activity
          </h2>
          <p style={{ margin: 0, fontSize: "0.9rem", color: "#94a3b8" }}>
            Unified check across historical threat records, official directories, approved community reports, and graph links.
          </p>
        </div>

        {isAdmin && (
          <button
            type="button"
            onClick={handleSeedDemo}
            disabled={seeding}
            style={{
              padding: "0.45rem 0.85rem",
              borderRadius: 8,
              border: "1px solid #334a66",
              background: "#162438",
              color: "#cbd5e1",
              fontSize: "0.82rem",
              cursor: "pointer",
            }}
          >
            {seeding ? "Loading Demo Data..." : "Load Demo Data"}
          </button>
        )}
      </div>

      {/* Mode toggle */}
      <div style={{ display: "inline-flex", gap: "0.35rem", marginBottom: "1rem" }}>
        <button
          type="button"
          onClick={() => setMode("website")}
          style={{
            padding: "0.45rem 0.9rem",
            borderRadius: 8,
            border: "1px solid #2b3f57",
            background: mode === "website" ? "#1e324a" : "transparent",
            color: mode === "website" ? "#f8fafc" : "#94a3b8",
            fontWeight: 600,
            cursor: "pointer",
          }}
        >
          Website
        </button>
        <button
          type="button"
          onClick={() => setMode("phone")}
          style={{
            padding: "0.45rem 0.9rem",
            borderRadius: 8,
            border: "1px solid #2b3f57",
            background: mode === "phone" ? "#1e324a" : "transparent",
            color: mode === "phone" ? "#f8fafc" : "#94a3b8",
            fontWeight: 600,
            cursor: "pointer",
          }}
        >
          Phone Number
        </button>
      </div>

      {/* Search bar */}
      <form
        onSubmit={handleSubmit}
        style={{ display: "flex", gap: "0.65rem", marginBottom: "0.85rem", flexWrap: "wrap" }}
      >
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder={
            mode === "website"
              ? "Enter website URL or domain (e.g., sbi-kyc-urgent-verify.example)"
              : "Enter phone number (e.g., +919876543210)"
          }
          style={{
            flex: 1,
            minWidth: 240,
            padding: "0.75rem 0.95rem",
            borderRadius: 8,
            border: "1px solid #2a3d54",
            background: "#09111c",
            color: "#f8fafc",
            fontSize: "0.95rem",
          }}
        />
        <button
          type="submit"
          disabled={loading}
          style={{
            padding: "0.75rem 1.35rem",
            borderRadius: 8,
            border: "none",
            background: "#5adbb5",
            color: "#06201a",
            fontWeight: 700,
            cursor: "pointer",
          }}
        >
          {loading ? "Checking..." : "Verify Now"}
        </button>
      </form>

      {/* Quick demo pills */}
      <div
        style={{
          display: "flex",
          flexWrap: "wrap",
          alignItems: "center",
          gap: "0.5rem",
          marginBottom: "1.25rem",
          fontSize: "0.8rem",
          color: "#94a3b8",
        }}
      >
        <span>Try demo:</span>
        <button
          type="button"
          onClick={() => applyDemo("website", "sbi-kyc-urgent-verify.example")}
          style={{
            padding: "0.25rem 0.65rem",
            borderRadius: 999,
            border: "1px solid #334a66",
            background: "#0d1624",
            color: "#f87171",
            cursor: "pointer",
            fontSize: "0.78rem",
          }}
        >
          sbi-kyc-urgent-verify.example
        </button>
        <button
          type="button"
          onClick={() => applyDemo("phone", "+919876543210")}
          style={{
            padding: "0.25rem 0.65rem",
            borderRadius: 999,
            border: "1px solid #334a66",
            background: "#0d1624",
            color: "#fbbf24",
            cursor: "pointer",
            fontSize: "0.78rem",
          }}
        >
          +919876543210
        </button>
        <button
          type="button"
          onClick={() => applyDemo("website", "onlinesbi.sbi")}
          style={{
            padding: "0.25rem 0.65rem",
            borderRadius: 999,
            border: "1px solid #334a66",
            background: "#0d1624",
            color: "#4ade80",
            cursor: "pointer",
            fontSize: "0.78rem",
          }}
        >
          onlinesbi.sbi
        </button>
      </div>

      {notice && (
        <p
          style={{
            padding: "0.65rem 0.9rem",
            borderRadius: 8,
            background: "rgba(90, 219, 181, 0.12)",
            border: "1px solid #5adbb5",
            color: "#5adbb5",
            fontSize: "0.86rem",
            marginBottom: "1rem",
          }}
        >
          {notice}
        </p>
      )}

      {error && (
        <p
          style={{
            padding: "0.65rem 0.9rem",
            borderRadius: 8,
            background: "rgba(248, 113, 113, 0.12)",
            border: "1px solid #ef4444",
            color: "#fca5a5",
            fontSize: "0.86rem",
            marginBottom: "1rem",
          }}
        >
          {error}
        </p>
      )}

      {data && (
        <div style={{ display: "grid", gap: "1rem" }}>
          {/* Risk summary */}
          <div
            style={{
              padding: "1.15rem",
              borderRadius: 10,
              background: "#0d1624",
              border: "1px solid #243447",
            }}
          >
            <div
              style={{
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
                flexWrap: "wrap",
                gap: "0.6rem",
                marginBottom: "0.65rem",
              }}
            >
              <div>
                <h3 style={{ margin: 0, fontSize: "1.15rem", color: "#f8fafc" }}>
                  {data.normalized_indicator}
                </h3>
                <p style={{ margin: "0.2rem 0 0", fontSize: "0.82rem", color: "#94a3b8" }}>
                  Type: {data.risk.indicator_type} · ML Probability: {data.risk.ml_probability} · Confidence:{" "}
                  {data.risk.confidence}
                </p>
              </div>
              <span
                style={{
                  padding: "0.35rem 0.8rem",
                  borderRadius: 999,
                  fontSize: "0.82rem",
                  fontWeight: 700,
                  color: riskStyle.color,
                  background: riskStyle.bg,
                  border: `1px solid ${riskStyle.border}`,
                }}
              >
                {data.risk.risk_band} RISK · {data.risk.risk_score}/100
              </span>
            </div>

            <ul style={{ margin: "0.6rem 0", paddingLeft: "1.2rem", color: "#cbd5e1", fontSize: "0.9rem" }}>
              {data.risk.reasons.map((reason, idx) => (
                <li key={idx} style={{ marginBottom: "0.25rem" }}>
                  {reason}
                </li>
              ))}
            </ul>

            <p
              style={{
                margin: "0.75rem 0 0",
                padding: "0.6rem 0.8rem",
                borderLeft: "3px solid #f59e0b",
                background: "#131e30",
                fontSize: "0.8rem",
                color: "#cbd5e1",
              }}
            >
              {data.risk.uncertainty_notice}
            </p>
          </div>

          {/* Historical Timeline */}
          <div
            style={{
              padding: "1.15rem",
              borderRadius: 10,
              background: "#0d1624",
              border: "1px solid #243447",
            }}
          >
            <h3 style={{ margin: "0 0 0.45rem", fontSize: "1.05rem", color: "#f8fafc" }}>
              Historical Timeline
            </h3>
            <p style={{ margin: "0 0 0.75rem", fontSize: "0.82rem", color: "#94a3b8" }}>
              First seen: <strong style={{ color: "#e2e8f0" }}>{formatDate(data.first_seen)}</strong> · Last seen:{" "}
              <strong style={{ color: "#e2e8f0" }}>{formatDate(data.last_seen)}</strong>
            </p>

            {data.timeline.length === 0 ? (
              <p style={{ margin: 0, fontSize: "0.88rem", color: "#94a3b8" }}>
                No historical records found in currently available sources. Absence of a match does not mean this indicator is safe.
              </p>
            ) : (
              <div style={{ display: "grid", gap: "0.6rem" }}>
                {data.timeline.map((item) => (
                  <div
                    key={item.id}
                    style={{
                      padding: "0.7rem 0.9rem",
                      borderRadius: 8,
                      background: "#111c2d",
                      borderLeft: `3px solid ${item.is_official_directory ? "#4ade80" : "#f87171"}`,
                    }}
                  >
                    <div
                      style={{
                        display: "flex",
                        justifyContent: "space-between",
                        flexWrap: "wrap",
                        gap: "0.4rem",
                        fontSize: "0.84rem",
                        marginBottom: "0.25rem",
                      }}
                    >
                      <strong style={{ color: "#f8fafc" }}>
                        {formatDate(item.observed_at)} — {item.source_name}
                      </strong>
                      <span style={{ color: "#94a3b8", textTransform: "uppercase", fontSize: "0.72rem" }}>
                        {item.status}
                        {item.is_synthetic_demo ? " · SYNTHETIC DEMO" : ""}
                      </span>
                    </div>
                    <p style={{ margin: 0, fontSize: "0.86rem", color: "#cbd5e1" }}>{item.summary}</p>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Graph View */}
          <div
            style={{
              padding: "1.15rem",
              borderRadius: 10,
              background: "#0d1624",
              border: "1px solid #243447",
            }}
          >
            <h3 style={{ margin: "0 0 0.75rem", fontSize: "1.05rem", color: "#f8fafc" }}>
              Graph Intelligence ({data.graph.nodes.length} nodes, {data.graph.edges.length} links)
            </h3>
            <IndicatorGraph graph={data.graph} centerId={data.normalized_indicator} />
          </div>
        </div>
      )}
    </section>
  );
}