function formatThreatDate(value) {
    if (!value) {
        return "—";
    }
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) {
        return value;
    }
    return date.toLocaleDateString("en-IN", {
        day: "numeric",
        month: "short",
        year: "numeric",
    });
}

const SEVERITY_COLORS = {
    critical: { bg: "#7f1d1d", text: "#fecaca", border: "#dc2626" },
    high: { bg: "#7c2d12", text: "#fed7aa", border: "#ea580c" },
    medium: { bg: "#713f12", text: "#fef08a", border: "#ca8a04" },
    low: { bg: "#14532d", text: "#bbf7d0", border: "#16a34a" },
};

export default function VerificationResult({ result }) {
    if (!result) {
        return null;
    }

    const threat = result.historical_threat;
    const severityKey = (threat?.severity || "high").toLowerCase();
    const severityStyle = SEVERITY_COLORS[severityKey] || SEVERITY_COLORS.high;

    return (
        <section className="result-card">
            <div className="result-heading">
                <strong>{result.value}</strong>

                <span className={`status status-${result.risk_status}`}>
                    {result.risk_status.replaceAll("_", " ")}
                </span>
            </div>

            <p>{result.message}</p>

            <p>
                Approved community reports: <b>{result.approved_reports}</b>
                {typeof result.total_reports === "number" &&
                    result.total_reports !== result.approved_reports && (
                        <>
                            {" "}
                            · Combined threat reports:{" "}
                            <b>{result.total_reports}</b>
                        </>
                    )}
            </p>

            {threat && (
                <div
                    style={{
                        marginTop: "14px",
                        marginBottom: "14px",
                        padding: "14px",
                        borderRadius: "10px",
                        border: `1px solid ${severityStyle.border}`,
                        background: "rgba(15, 23, 42, 0.55)",
                    }}
                >
                    <div
                        style={{
                            display: "flex",
                            justifyContent: "space-between",
                            alignItems: "center",
                            gap: "10px",
                            marginBottom: "8px",
                            flexWrap: "wrap",
                        }}
                    >
                        <strong>Historical Threat Match</strong>
                        <span
                            style={{
                                fontSize: "0.75rem",
                                fontWeight: 700,
                                textTransform: "uppercase",
                                padding: "2px 8px",
                                borderRadius: "999px",
                                background: severityStyle.bg,
                                color: severityStyle.text,
                                border: `1px solid ${severityStyle.border}`,
                            }}
                        >
                            {threat.severity}
                        </span>
                    </div>

                    <p style={{ margin: "6px 0" }}>
                        <b>Category:</b> {threat.category}
                        {threat.impersonated_brand && (
                            <>
                                {" "}
                                · <b>Impersonated Brand:</b>{" "}
                                {threat.impersonated_brand}
                            </>
                        )}
                    </p>

                    <p style={{ margin: "6px 0" }}>{threat.description}</p>

                    <p
                        style={{
                            margin: "8px 0 0",
                            fontSize: "0.85rem",
                            opacity: 0.85,
                        }}
                    >
                        <b>Source:</b> {threat.source} · <b>Reports:</b>{" "}
                        {threat.report_count} · <b>First seen:</b>{" "}
                        {formatThreatDate(threat.first_seen)} ·{" "}
                        <b>Last seen:</b> {formatThreatDate(threat.last_seen)}
                    </p>
                </div>
            )}

            {result.indicators?.length > 0 && (
                <ul>
                    {result.indicators.map((item, index) => (
                        <li key={index}>{item}</li>
                    ))}
                </ul>
            )}
        </section>
    );
}