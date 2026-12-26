import { useEffect, useState } from "react";
import { apiRequest } from "../api";

function formatDate(iso) {
    if (!iso) return "N/A";
    const normalized = /([zZ]|[+-]\d{2}:\d{2})$/.test(iso) ? iso : `${iso}Z`;
    const d = new Date(normalized);
    return Number.isNaN(d.getTime()) ? iso : d.toLocaleString("en-IN");
}

export default function HistoryPage() {

    const [reports, setReports] = useState([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");

    useEffect(() => {

        let active = true;

        async function loadReports() {

            try {
                const data = await apiRequest(
                    "/api/reports"
                );

                if (active) {
                    setReports(data);
                }

            } catch (err) {

                if (active) {
                    setError(err.message);
                }

            } finally {

                if (active) {
                    setLoading(false);
                }

            }
        }

        loadReports();

        return () => {
            active = false;
        };

    }, []);

    return (

        <section className="panel">

            <p className="eyebrow">
                REPORT MANAGEMENT
            </p>

            <h2>
                My Report History
            </h2>

            {loading && (
                <p className="helper-text">
                    Loading reports...
                </p>
            )}

            {error && (
                <p className="error-text">
                    {error}
                </p>
            )}

            {!loading &&
                !error &&
                reports.length === 0 && (

                    <p className="helper-text">
                        You have not submitted any reports yet.
                    </p>

                )}

            <div className="report-list">

                {reports.map(report => (

                    <article
                        className="report-row"
                        key={report.id}
                    >

                        <div>

                            <strong>
                                {report.entity_value}
                            </strong>

                            <p>
                                {report.entity_type}
                                {" · "}
                                {report.category}
                            </p>

                            <p>
                                {report.description}
                            </p>

                            <small>
                                {formatDate(report.created_at)}
                            </small>

                        </div>

                        <span
                            className={
                                `status status-${report.status}`
                            }
                        >
                            {report.status}
                        </span>

                    </article>

                ))}

            </div>

        </section>
    );
}