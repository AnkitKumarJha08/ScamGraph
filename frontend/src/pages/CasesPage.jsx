import { useEffect, useState } from "react";

const API_BASE =
  import.meta.env.VITE_API_URL ||
  import.meta.env.VITE_API_BASE_URL ||
  "http://127.0.0.1:8000";

function authHeaders(extra = {}) {
  const token = localStorage.getItem("scamgraph_access_token");
  return token ? { Authorization: `Bearer ${token}`, ...extra } : { ...extra };
}

const MAX_UPLOAD_BYTES = 5 * 1024 * 1024; // 5 MB client-side guard

const STATUS_BADGE = {
  open: { color: "#5adbb5", bg: "rgba(90, 219, 181, 0.14)", border: "#5adbb5" },
  in_review: { color: "#fbbf24", bg: "rgba(251, 191, 36, 0.14)", border: "#f59e0b" },
  closed: { color: "#94a3b8", bg: "rgba(148, 163, 184, 0.14)", border: "#475569" },
};

function formatDate(iso) {
  if (!iso) return "N/A";
  const normalized = /([zZ]|[+-]\d{2}:\d{2})$/.test(iso) ? iso : `${iso}Z`;
  const d = new Date(normalized);
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleString("en-IN");
}

export default function CasesPage() {
  const [cases, setCases] = useState([]);
  const [loading, setLoading] = useState(true);
  const [title, setTitle] = useState("");
  const [linkedIndicators, setLinkedIndicators] = useState("");
  const [notes, setNotes] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [seeding, setSeeding] = useState(false);
  const [downloadingId, setDownloadingId] = useState(null);
  const [copiedId, setCopiedId] = useState(null);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  async function loadCases() {
    setLoading(true);
    setError("");
    try {
      const res = await fetch(`${API_BASE}/api/intelligence/cases`, {
        headers: authHeaders(),
      });
      if (!res.ok) {
        const errBody = await res.json().catch(() => ({}));
        throw new Error(
          res.status === 401 || res.status === 403
            ? errBody.detail || "Admin access required."
            : errBody.detail || `Failed to fetch cases (HTTP ${res.status}).`
        );
      }
      setCases(await res.json());
    } catch (err) {
      setError(err.message || "Could not load investigation cases.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadCases();
  }, []);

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
        throw new Error(errBody.detail || `Seed failed (HTTP ${res.status}).`);
      }
      const json = await res.json();
      setNotice(json.message || "Demo data seeded.");
      await loadCases();
    } catch (err) {
      setError(err.message || "Failed to seed demo case.");
    } finally {
      setSeeding(false);
    }
  }

  async function handleCreateCase(e) {
    e.preventDefault();
    if (!title.trim()) return;
    setSubmitting(true);
    setError("");
    setNotice("");
    try {
      const res = await fetch(`${API_BASE}/api/intelligence/cases`, {
        method: "POST",
        headers: authHeaders({ "Content-Type": "application/json" }),
        body: JSON.stringify({
          title: title.trim(),
          linked_indicators: linkedIndicators.trim(),
          notes: notes.trim(),
        }),
      });
      if (!res.ok) {
        const errBody = await res.json().catch(() => ({}));
        throw new Error(errBody.detail || `Could not create case (HTTP ${res.status}).`);
      }
      setTitle("");
      setLinkedIndicators("");
      setNotes("");
      setNotice("Investigation case created.");
      await loadCases();
    } catch (err) {
      setError(err.message || "Failed to create case.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleEvidenceUpload(caseId, inputEl) {
    const file = inputEl.files?.[0];
    if (!file) return;
    setError("");
    setNotice("");

    if (file.size > MAX_UPLOAD_BYTES) {
      setError("File exceeds the 5 MB demo upload limit.");
      inputEl.value = "";
      return;
    }

    const formData = new FormData();
    formData.append("file", file);
    formData.append("description", `Uploaded evidence: ${file.name}`);

    try {
      const res = await fetch(
        `${API_BASE}/api/intelligence/cases/${caseId}/evidence`,
        {
          method: "POST",
          headers: authHeaders(),
          body: formData,
        }
      );
      if (!res.ok) {
        const errBody = await res.json().catch(() => ({}));
        throw new Error(errBody.detail || `Upload failed (HTTP ${res.status}).`);
      }
      const json = await res.json();
      setNotice(
        `Evidence "${json.filename}" hashed (SHA-256) and attached to Case #${caseId}.`
      );
      await loadCases();
    } catch (err) {
      setError(err.message || "Failed to upload evidence.");
    } finally {
      inputEl.value = "";
    }
  }

  async function handleDownloadPdf(caseId) {
    setDownloadingId(caseId);
    setError("");
    try {
      const res = await fetch(
        `${API_BASE}/api/intelligence/cases/${caseId}/export-pdf`,
        { headers: authHeaders() }
      );
      if (!res.ok) {
        const errBody = await res.json().catch(() => ({}));
        throw new Error(errBody.detail || `PDF export failed (HTTP ${res.status}).`);
      }
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `ScamGraph_Case_${caseId}.pdf`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(err.message || "Failed to download PDF.");
    } finally {
      setDownloadingId(null);
    }
  }

  async function copyHash(id, hash) {
    try {
      await navigator.clipboard.writeText(hash);
      setCopiedId(id);
      setTimeout(() => setCopiedId(null), 1500);
    } catch {
      setError("Clipboard copy blocked by browser.");
    }
  }

  const inputStyle = {
    width: "100%",
    boxSizing: "border-box",
    padding: "0.7rem 0.9rem",
    borderRadius: 8,
    border: "1px solid #2a3d54",
    background: "#09111c",
    color: "#f8fafc",
    fontSize: "0.92rem",
  };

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
        CASE MANAGEMENT & EVIDENCE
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
            Investigation Cases & PDF Export
          </h2>
          <p style={{ margin: 0, fontSize: "0.9rem", color: "#94a3b8" }}>
            Link indicators, preserve evidence with SHA-256 integrity hashes, and export summary PDFs.
          </p>
        </div>

        <button
          type="button"
          onClick={loadCases}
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
          Refresh Cases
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

      {/* New Case Form */}
      <form
        onSubmit={handleCreateCase}
        style={{
          display: "grid",
          gap: "0.75rem",
          marginBottom: "1.5rem",
          padding: "1.15rem",
          borderRadius: 10,
          background: "#0d1624",
          border: "1px solid #243447",
        }}
      >
        <h3 style={{ margin: 0, fontSize: "1.05rem", color: "#f8fafc" }}>
          Create New Case
        </h3>
        <input
          type="text"
          placeholder="Case title (e.g., Fake KYC SMS Cluster)"
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          required
          style={inputStyle}
        />
        <input
          type="text"
          placeholder="Linked indicators (comma-separated, e.g., sbi-kyc-urgent-verify.example, +919876543210)"
          value={linkedIndicators}
          onChange={(e) => setLinkedIndicators(e.target.value)}
          style={inputStyle}
        />
        <textarea
          placeholder="Investigator notes..."
          value={notes}
          onChange={(e) => setNotes(e.target.value)}
          rows={3}
          style={{ ...inputStyle, resize: "vertical" }}
        />
        <div>
          <button
            type="submit"
            disabled={submitting}
            style={{
              padding: "0.65rem 1.25rem",
              borderRadius: 8,
              border: "none",
              background: "#5adbb5",
              color: "#06201a",
              fontWeight: 700,
              cursor: "pointer",
            }}
          >
            {submitting ? "Creating..." : "Create Case"}
          </button>
        </div>
      </form>

      {/* Case List */}
      {loading ? (
        <p style={{ color: "#94a3b8", fontSize: "0.9rem" }}>Loading cases...</p>
      ) : cases.length === 0 ? (
        <div
          style={{
            padding: "1.25rem",
            borderRadius: 10,
            background: "#0d1624",
            border: "1px dashed #334a66",
            textAlign: "center",
          }}
        >
          <p style={{ margin: "0 0 0.75rem", color: "#94a3b8" }}>
            No investigation cases found yet.
          </p>
          <button
            type="button"
            onClick={handleSeedDemo}
            disabled={seeding}
            style={{
              padding: "0.55rem 1rem",
              borderRadius: 8,
              border: "1px solid #5adbb5",
              background: "transparent",
              color: "#5adbb5",
              fontWeight: 600,
              cursor: "pointer",
            }}
          >
            {seeding ? "Seeding..." : "Load Demo Case"}
          </button>
        </div>
      ) : (
        <div style={{ display: "grid", gap: "1rem" }}>
          {cases.map((c) => {
            const badge = STATUS_BADGE[c.status] || STATUS_BADGE.open;
            const indicators = (c.linked_indicators || "")
              .split(",")
              .map((s) => s.trim())
              .filter(Boolean);

            return (
              <div
                key={c.id}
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
                    alignItems: "flex-start",
                    flexWrap: "wrap",
                    gap: "0.75rem",
                    marginBottom: "0.65rem",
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
                      <h3 style={{ margin: 0, fontSize: "1.1rem", color: "#f8fafc" }}>
                        Case #{c.id}: {c.title}
                      </h3>
                      <span
                        style={{
                          padding: "0.2rem 0.6rem",
                          borderRadius: 999,
                          fontSize: "0.72rem",
                          fontWeight: 700,
                          textTransform: "uppercase",
                          color: badge.color,
                          background: badge.bg,
                          border: `1px solid ${badge.border}`,
                        }}
                      >
                        {c.status}
                      </span>
                    </div>
                    <p style={{ margin: "0.25rem 0 0", fontSize: "0.8rem", color: "#94a3b8" }}>
                      Created: {formatDate(c.created_at)} · By: {c.created_by || "analyst"} · Evidence items:{" "}
                      {c.evidences?.length || 0}
                    </p>
                  </div>

                  <button
                    type="button"
                    disabled={downloadingId === c.id}
                    onClick={() => handleDownloadPdf(c.id)}
                    style={{
                      padding: "0.5rem 0.95rem",
                      borderRadius: 8,
                      border: "1px solid #5adbb5",
                      background: "rgba(90, 219, 181, 0.14)",
                      color: "#5adbb5",
                      fontSize: "0.85rem",
                      fontWeight: 700,
                      cursor: "pointer",
                    }}
                  >
                    {downloadingId === c.id ? "Downloading..." : "Download PDF"}
                  </button>
                </div>

                {indicators.length > 0 && (
                  <div
                    style={{
                      display: "flex",
                      flexWrap: "wrap",
                      gap: "0.4rem",
                      marginBottom: "0.65rem",
                    }}
                  >
                    {indicators.map((ind) => (
                      <span
                        key={ind}
                        style={{
                          padding: "0.22rem 0.6rem",
                          borderRadius: 999,
                          fontSize: "0.78rem",
                          background: "#111c2d",
                          border: "1px solid #334a66",
                          color: "#cbd5e1",
                          fontFamily: "monospace",
                        }}
                      >
                        {ind}
                      </span>
                    ))}
                  </div>
                )}

                <p style={{ margin: "0 0 0.9rem", fontSize: "0.9rem", color: "#cbd5e1" }}>
                  {c.notes || "No investigator notes recorded."}
                </p>

                {/* Evidence Upload */}
                <div
                  style={{
                    padding: "0.75rem 0.9rem",
                    borderRadius: 8,
                    background: "#111c2d",
                    border: "1px solid #223247",
                  }}
                >
                  <label
                    style={{
                      display: "block",
                      fontSize: "0.82rem",
                      fontWeight: 600,
                      color: "#e2e8f0",
                      marginBottom: "0.4rem",
                    }}
                  >
                    Attach evidence (auto SHA-256 hash; files are never executed, max 5 MB)
                  </label>
                  <input
                    type="file"
                    onChange={(e) => handleEvidenceUpload(c.id, e.target)}
                    style={{ fontSize: "0.84rem", color: "#cbd5e1" }}
                  />

                  {c.evidences && c.evidences.length > 0 && (
                    <div style={{ display: "grid", gap: "0.5rem", marginTop: "0.75rem" }}>
                      {c.evidences.map((ev) => (
                        <div
                          key={ev.id}
                          style={{
                            display: "flex",
                            justifyContent: "space-between",
                            alignItems: "center",
                            flexWrap: "wrap",
                            gap: "0.5rem",
                            padding: "0.55rem 0.7rem",
                            borderRadius: 6,
                            background: "#09111c",
                            border: "1px solid #1e2f44",
                            fontSize: "0.8rem",
                          }}
                        >
                          <div style={{ minWidth: 0, flex: 1 }}>
                            <strong style={{ color: "#f8fafc" }}>{ev.filename}</strong>
                            <div
                              style={{
                                color: "#94a3b8",
                                fontFamily: "monospace",
                                fontSize: "0.75rem",
                                wordBreak: "break-all",
                                marginTop: "0.15rem",
                              }}
                            >
                              SHA-256: {ev.sha256_hash}
                            </div>
                          </div>
                          <button
                            type="button"
                            onClick={() => copyHash(ev.id, ev.sha256_hash)}
                            style={{
                              padding: "0.28rem 0.6rem",
                              borderRadius: 6,
                              border: "1px solid #334a66",
                              background: "#162438",
                              color: copiedId === ev.id ? "#5adbb5" : "#cbd5e1",
                              fontSize: "0.74rem",
                              cursor: "pointer",
                            }}
                          >
                            {copiedId === ev.id ? "Copied" : "Copy Hash"}
                          </button>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </section>
  );
}