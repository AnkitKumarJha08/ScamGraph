import { useEffect, useMemo, useState } from "react";

const API_BASE =
  import.meta.env.VITE_API_URL ||
  import.meta.env.VITE_API_BASE_URL ||
  "http://127.0.0.1:8000";

function authHeaders(extra = {}) {
  const token = localStorage.getItem("scamgraph_access_token");
  return token ? { Authorization: `Bearer ${token}`, ...extra } : { ...extra };
}

const STATUS_STYLE = {
  pending: { color: "#fbbf24", bg: "rgba(251, 191, 36, 0.14)", border: "#f59e0b" },
  approved: { color: "#4ade80", bg: "rgba(74, 222, 128, 0.14)", border: "#22c55e" },
  rejected: { color: "#f87171", bg: "rgba(248, 113, 113, 0.14)", border: "#ef4444" },
  disputed: { color: "#a78bfa", bg: "rgba(167, 139, 250, 0.14)", border: "#8b5cf6" },
  merged: { color: "#94a3b8", bg: "rgba(148, 163, 184, 0.14)", border: "#475569" },
};

const FILTERS = ["all", "pending", "approved", "rejected", "disputed", "merged"];

function formatDate(iso) {
  if (!iso) return "N/A";
  const normalized = /([zZ]|[+-]\d{2}:\d{2})$/.test(iso) ? iso : `${iso}Z`;
  const d = new Date(normalized);
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleString("en-IN");
}

export default function AdminModerationPage() {
  const [reports, setReports] = useState([]);
  const [filter, setFilter] = useState("all");
  const [notes, setNotes] = useState({});
  const [mergeTargets, setMergeTargets] = useState({});
  const [mergeOpenId, setMergeOpenId] = useState(null);
  const [busyId, setBusyId] = useState(null);
  const [loading, setLoading] = useState(true);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  async function loadReports() {
    setLoading(true);
    setError("");
    try {
      const res = await fetch(`${API_BASE}/api/moderation/reports`, {
        headers: authHeaders(),
      });
      if (!res.ok) {
        const errBody = await res.json().catch(() => ({}));
        throw new Error(
          res.status === 401 || res.status === 403
            ? errBody.detail || "Admin access required."
            : errBody.detail || `Failed to fetch reports (HTTP ${res.status}).`
        );
      }
      const json = await res.json();
      setReports(json.reports || []);
    } catch (err) {
      setError(err.message || "Could not load moderation queue.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadReports();
  }, []);

  const counts = useMemo(() => {
    const c = { all: reports.length, pending: 0, approved: 0, rejected: 0, disputed: 0, merged: 0 };
    for (const r of reports) {
      if (r.status in c) c[r.status] += 1;
    }
    return c;
  }, [reports]);

  const visibleReports = useMemo(() => {
    if (filter === "all") return reports;
    return reports.filter((r) => r.status === filter);
  }, [reports, filter]);

  async function handleAction(reportId, action) {
    setBusyId(reportId);
    setError("");
    setNotice("");

    const mergeIntoId = mergeTargets[reportId] ? Number(mergeTargets[reportId]) : null;
    if (action === "merge" && (!mergeIntoId || Number.isNaN(mergeIntoId))) {
      setError("Select a target report to merge into.");
      setBusyId(null);
      return;
    }

    try {
      const res = await fetch(`${API_BASE}/api/moderation/reports/${reportId}`, {
        method: "PATCH",
        headers: authHeaders({ "Content-Type": "application/json" }),
        body: JSON.stringify({
          action,
          note: notes[reportId] || "",
          merge_into_id: action === "merge" ? mergeIntoId : null,
        }),
      });
      if (!res.ok) {
        const errBody = await res.json().catch(() => ({}));
        throw new Error(errBody.detail || `Moderation failed (HTTP ${res.status}).`);
      }
      const json = await res.json();
      const syncMsg = json.synced_to_timeline
        ? " Synced to Verify risk score, timeline, and graph."
        : "";
      setNotice(`Report #${reportId} marked as ${json.status.toUpperCase()}.${syncMsg}`);
      setNotes((prev) => ({ ...prev, [reportId]: "" }));
      setMergeOpenId(null);
      await loadReports();
    } catch (err) {
      setError(err.message || "Failed to submit moderation decision.");
    } finally {
      setBusyId(null);
    }
  }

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
        TRUST & SAFETY WORKFLOW
      </p>

      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "flex-start",
          flexWrap: "wrap",
          gap: "0.75rem",
          marginBottom: "1.25rem",
        }}
      >
        <div>
          <h2 style={{ margin: "0 0 0.3rem", fontSize: "1.5rem", color: "#f8fafc" }}>
            Admin Moderation Panel
          </h2>
          <p style={{ margin: 0, fontSize: "0.9rem", color: "#94a3b8" }}>
            Review community submissions. Approved reports sync straight into the Verify risk engine, timeline, and graph.
          </p>
        </div>

        <button
          type="button"
          onClick={loadReports}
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
          Refresh Queue
        </button>
      </div>

      {/* KPI Strip */}
      <div
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(120px, 1fr))",
          gap: "0.65rem",
          marginBottom: "1rem",
        }}
      >
        {[
          { label: "Total", value: counts.all, color: "#f8fafc" },
          { label: "Pending", value: counts.pending, color: "#fbbf24" },
          { label: "Approved", value: counts.approved, color: "#4ade80" },
          { label: "Rejected", value: counts.rejected, color: "#f87171" },
          { label: "Disputed / Merged", value: counts.disputed + counts.merged, color: "#a78bfa" },
        ].map((kpi) => (
          <div
            key={kpi.label}
            style={{
              padding: "0.7rem 0.9rem",
              borderRadius: 10,
              background: "#0d1624",
              border: "1px solid #243447",
            }}
          >
            <div style={{ fontSize: "0.74rem", color: "#94a3b8" }}>{kpi.label}</div>
            <div style={{ fontSize: "1.35rem", fontWeight: 700, color: kpi.color }}>
              {kpi.value}
            </div>
          </div>
        ))}
      </div>

      {/* Filter Pills */}
      <div style={{ display: "flex", flexWrap: "wrap", gap: "0.45rem", marginBottom: "1.15rem" }}>
        {FILTERS.map((f) => (
          <button
            key={f}
            type="button"
            onClick={() => setFilter(f)}
            style={{
              padding: "0.35rem 0.8rem",
              borderRadius: 999,
              border: `1px solid ${filter === f ? "#5adbb5" : "#2b3f57"}`,
              background: filter === f ? "rgba(90, 219, 181, 0.14)" : "#0d1624",
              color: filter === f ? "#5adbb5" : "#94a3b8",
              fontSize: "0.8rem",
              fontWeight: 600,
              textTransform: "capitalize",
              cursor: "pointer",
            }}
          >
            {f} ({counts[f]})
          </button>
        ))}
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

      {loading ? (
        <p style={{ color: "#94a3b8", fontSize: "0.9rem" }}>Loading community reports...</p>
      ) : visibleReports.length === 0 ? (
        <div
          style={{
            padding: "1.25rem",
            borderRadius: 10,
            background: "#0d1624",
            border: "1px dashed #334a66",
            textAlign: "center",
            color: "#94a3b8",
            fontSize: "0.9rem",
          }}
        >
          {reports.length === 0
            ? "No community reports submitted yet. Submit one in the Report Scam tab to test live moderation."
            : `No reports match the "${filter}" filter.`}
        </div>
      ) : (
        <div style={{ display: "grid", gap: "0.9rem" }}>
          {visibleReports.map((r) => {
            const st = STATUS_STYLE[r.status] || STATUS_STYLE.pending;
            const otherReports = reports.filter((other) => other.id !== r.id);

            return (
              <div
                key={r.id}
                style={{
                  padding: "1.1rem",
                  borderRadius: 10,
                  background: "#0d1624",
                  border: "1px solid #243447",
                }}
              >
                <div
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "flex-start",
                    flexWrap: "wrap",
                    gap: "0.5rem",
                    marginBottom: "0.5rem",
                  }}
                >
                  <div>
                    <div
                      style={{
                        display: "flex",
                        alignItems: "center",
                        gap: "0.5rem",
                        flexWrap: "wrap",
                      }}
                    >
                      <span style={{ fontSize: "0.8rem", color: "#94a3b8" }}>
                        Report #{r.id}
                      </span>
                      <code
                        style={{
                          padding: "0.18rem 0.5rem",
                          borderRadius: 6,
                          background: "#162438",
                          color: "#f8fafc",
                          fontSize: "0.9rem",
                        }}
                      >
                        {r.indicator}
                      </code>
                      <span style={{ fontSize: "0.75rem", color: "#94a3b8" }}>
                        ({r.indicator_type})
                      </span>
                    </div>
                    <p style={{ margin: "0.25rem 0 0", fontSize: "0.78rem", color: "#94a3b8" }}>
                      Submitted: {formatDate(r.created_at)}
                    </p>
                  </div>

                  <span
                    style={{
                      padding: "0.25rem 0.7rem",
                      borderRadius: 999,
                      fontSize: "0.74rem",
                      fontWeight: 700,
                      textTransform: "uppercase",
                      color: st.color,
                      background: st.bg,
                      border: `1px solid ${st.border}`,
                    }}
                  >
                    {r.status}
                  </span>
                </div>

                {r.description && (
                  <p style={{ margin: "0.4rem 0 0.75rem", fontSize: "0.9rem", color: "#cbd5e1" }}>
                    {r.description}
                  </p>
                )}

                <input
                  type="text"
                  placeholder="Optional moderation note..."
                  value={notes[r.id] || ""}
                  onChange={(e) => setNotes((prev) => ({ ...prev, [r.id]: e.target.value }))}
                  style={{
                    width: "100%",
                    boxSizing: "border-box",
                    padding: "0.55rem 0.8rem",
                    borderRadius: 8,
                    border: "1px solid #2a3d54",
                    background: "#09111c",
                    color: "#f8fafc",
                    fontSize: "0.85rem",
                    marginBottom: "0.7rem",
                  }}
                />

                <div style={{ display: "flex", flexWrap: "wrap", gap: "0.5rem" }}>
                  <button
                    type="button"
                    disabled={busyId === r.id}
                    onClick={() => handleAction(r.id, "approve")}
                    style={{
                      padding: "0.42rem 0.85rem",
                      borderRadius: 7,
                      border: "1px solid #22c55e",
                      background: "rgba(74, 222, 128, 0.14)",
                      color: "#4ade80",
                      fontWeight: 600,
                      fontSize: "0.8rem",
                      cursor: "pointer",
                    }}
                  >
                    Approve
                  </button>

                  <button
                    type="button"
                    disabled={busyId === r.id}
                    onClick={() => handleAction(r.id, "reject")}
                    style={{
                      padding: "0.42rem 0.85rem",
                      borderRadius: 7,
                      border: "1px solid #ef4444",
                      background: "rgba(248, 113, 113, 0.14)",
                      color: "#f87171",
                      fontWeight: 600,
                      fontSize: "0.8rem",
                      cursor: "pointer",
                    }}
                  >
                    Reject
                  </button>

                  <button
                    type="button"
                    disabled={busyId === r.id}
                    onClick={() => handleAction(r.id, "dispute")}
                    style={{
                      padding: "0.42rem 0.85rem",
                      borderRadius: 7,
                      border: "1px solid #8b5cf6",
                      background: "rgba(167, 139, 250, 0.14)",
                      color: "#a78bfa",
                      fontWeight: 600,
                      fontSize: "0.8rem",
                      cursor: "pointer",
                    }}
                  >
                    Dispute
                  </button>

                  <button
                    type="button"
                    disabled={busyId === r.id || otherReports.length === 0}
                    onClick={() => setMergeOpenId(mergeOpenId === r.id ? null : r.id)}
                    style={{
                      padding: "0.42rem 0.85rem",
                      borderRadius: 7,
                      border: "1px solid #475569",
                      background: "#162438",
                      color: "#cbd5e1",
                      fontWeight: 600,
                      fontSize: "0.8rem",
                      cursor: otherReports.length === 0 ? "not-allowed" : "pointer",
                    }}
                  >
                    Merge Duplicate
                  </button>
                </div>

                {mergeOpenId === r.id && otherReports.length > 0 && (
                  <div
                    style={{
                      display: "flex",
                      flexWrap: "wrap",
                      gap: "0.5rem",
                      alignItems: "center",
                      marginTop: "0.65rem",
                      padding: "0.6rem 0.75rem",
                      borderRadius: 8,
                      background: "#111c2d",
                    }}
                  >
                    <select
                      value={mergeTargets[r.id] || ""}
                      onChange={(e) =>
                        setMergeTargets((prev) => ({ ...prev, [r.id]: e.target.value }))
                      }
                      style={{
                        padding: "0.42rem 0.65rem",
                        borderRadius: 6,
                        border: "1px solid #2a3d54",
                        background: "#09111c",
                        color: "#f8fafc",
                        fontSize: "0.82rem",
                      }}
                    >
                      <option value="">Select primary report...</option>
                      {otherReports.map((other) => (
                        <option key={other.id} value={other.id}>
                          #{other.id} — {other.indicator}
                        </option>
                      ))}
                    </select>
                    <button
                      type="button"
                      onClick={() => handleAction(r.id, "merge")}
                      style={{
                        padding: "0.42rem 0.8rem",
                        borderRadius: 6,
                        border: "none",
                        background: "#5adbb5",
                        color: "#06201a",
                        fontWeight: 700,
                        fontSize: "0.8rem",
                        cursor: "pointer",
                      }}
                    >
                      Confirm Merge
                    </button>
                  </div>
                )}

                {r.audit_logs && r.audit_logs.length > 0 && (
                  <div
                    style={{
                      marginTop: "0.75rem",
                      paddingTop: "0.6rem",
                      borderTop: "1px solid #1e2f44",
                      fontSize: "0.78rem",
                      color: "#94a3b8",
                    }}
                  >
                    <strong style={{ color: "#cbd5e1" }}>Audit Trail:</strong>
                    <ul style={{ margin: "0.3rem 0 0", paddingLeft: "1.1rem" }}>
                      {r.audit_logs.map((log) => (
                        <li key={log.id}>
                          <span style={{ textTransform: "uppercase", color: "#cbd5e1" }}>
                            {log.action}
                          </span>
                          {log.merged_into_id ? ` → Report #${log.merged_into_id}` : ""}
                          {log.note ? ` — "${log.note}"` : ""} ({formatDate(log.created_at)})
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </section>
  );
}