import { useEffect, useState } from "react";
import { apiRequest } from "../api";

export default function LatestCasesPage({ onInspectIndicator }) {
    const [cases, setCases] = useState([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");
    const [search, setSearch] = useState("");

    async function fetchCases() {
        setLoading(true);
        setError("");
        try {
            const data = await apiRequest("/api/reports/public/latest?limit=100");
            setCases(data.items || []);
        } catch (err) {
            setError(err.message || "Failed to load latest approved cases.");
        } finally {
            setLoading(false);
        }
    }

    useEffect(() => {
        fetchCases();
    }, []);

    const filtered = cases.filter((c) => {
        const q = search.trim().toLowerCase();
        if (!q) return true;
        return (
            c.indicator?.toLowerCase().includes(q) ||
            c.description?.toLowerCase().includes(q) ||
            c.category?.toLowerCase().includes(q)
        );
    });

    return (
        <section
            style={{
                background: "rgba(15, 23, 42, 0.72)",
                border: "1px solid rgba(148, 163, 184, 0.18)",
                borderRadius: "16px",
                padding: "24px",
                marginTop: "16px",
            }}
        >
            <div
                style={{
                    display: "flex",
                    flexWrap: "wrap",
                    justifyContent: "space-between",
                    alignItems: "center",
                    gap: "12px",
                    marginBottom: "20px",
                }}
            >
                <div>
                    <p
                        style={{
                            fontSize: "11px",
                            letterSpacing: "0.14em",
                            textTransform: "uppercase",
                            color: "#34d399",
                            fontWeight: 700,
                            margin: 0,
                        }}
                    >
                        COMMUNITY INTELLIGENCE
                    </p>
                    <h2 style={{ margin: "6px 0 4px", color: "#f8fafc" }}>
                        Latest Approved Scam Cases
                    </h2>
                    <p style={{ margin: 0, fontSize: "14px", color: "#94a3b8" }}>
                        Verified scam websites and phone numbers reported by users and approved by moderators.
                    </p>
                </div>

                <div style={{ display: "flex", gap: "8px", alignItems: "center" }}>
                    <input
                        type="text"
                        placeholder="Search latest cases..."
                        value={search}
                        onChange={(e) => setSearch(e.target.value)}
                        style={{
                            padding: "10px 12px",
                            borderRadius: "10px",
                            border: "1px solid rgba(148, 163, 184, 0.25)",
                            background: "#020617",
                            color: "#f8fafc",
                            minWidth: "220px",
                        }}
                    />
                    <button
                        onClick={fetchCases}
                        style={{
                            padding: "10px 14px",
                            borderRadius: "10px",
                            border: "1px solid rgba(148, 163, 184, 0.25)",
                            background: "rgba(30, 41, 59, 0.9)",
                            color: "#e2e8f0",
                            cursor: "pointer",
                        }}
                    >
                        Refresh
                    </button>
                </div>
            </div>

            {loading && <p style={{ color: "#94a3b8" }}>Loading latest approved cases...</p>}
            {error && <p style={{ color: "#f87171" }}>{error}</p>}

            {!loading && !error && filtered.length === 0 && (
                <p style={{ color: "#94a3b8" }}>No approved community cases found yet.</p>
            )}

            {!loading && !error && filtered.length > 0 && (
                <div style={{ display: "flex", flexDirection: "column", gap: "12px" }}>
                    {filtered.map((item) => (
                        <div
                            key={item.id}
                            style={{
                                display: "flex",
                                flexWrap: "wrap",
                                justifyContent: "space-between",
                                alignItems: "center",
                                gap: "12px",
                                padding: "16px",
                                borderRadius: "12px",
                                background: "rgba(2, 6, 23, 0.65)",
                                border: "1px solid rgba(148, 163, 184, 0.16)",
                            }}
                        >
                            <div style={{ flex: "1 1 300px" }}>
                                <div style={{ display: "flex", alignItems: "center", gap: "8px", flexWrap: "wrap" }}>
                                    <strong style={{ color: "#f8fafc", fontSize: "16px" }}>
                                        {item.indicator}
                                    </strong>
                                    <span
                                        style={{
                                            fontSize: "11px",
                                            fontWeight: 700,
                                            padding: "3px 8px",
                                            borderRadius: "999px",
                                            background: "rgba(16, 185, 129, 0.15)",
                                            color: "#34d399",
                                            border: "1px solid rgba(16, 185, 129, 0.35)",
                                        }}
                                    >
                                        APPROVED
                                    </span>
                                    <span style={{ fontSize: "12px", color: "#94a3b8" }}>
                                        {item.indicator_type} · {item.category || "Scam"}
                                    </span>
                                </div>

                                <p style={{ margin: "8px 0 4px", color: "#cbd5e1", fontSize: "14px" }}>
                                    {item.description}
                                </p>
                                <p style={{ margin: 0, fontSize: "12px", color: "#64748b" }}>
                                    Reported: {item.created_at ? new Date(item.created_at).toLocaleString() : "Recently"}
                                </p>
                            </div>

                            <button
                                onClick={() => onInspectIndicator(item.indicator)}
                                style={{
                                    padding: "10px 16px",
                                    borderRadius: "10px",
                                    border: "none",
                                    background: "#34d399",
                                    color: "#022c22",
                                    fontWeight: 700,
                                    fontSize: "13px",
                                    cursor: "pointer",
                                }}
                            >
                                Verify & View Graph
                            </button>
                        </div>
                    ))}
                </div>
            )}
        </section>
    );
}