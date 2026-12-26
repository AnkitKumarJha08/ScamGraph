import { useEffect, useState } from "react";

import { apiRequest, getToken } from "./api";

import Header from "./components/Header";
import LatestCasesPage from "./components/LatestCasesPage";
import AuthPage from "./pages/AuthPage";
import DashboardPage from "./pages/DashboardPage";
import ReportPage from "./pages/ReportPage";
import HistoryPage from "./pages/HistoryPage";
import AdminModerationPage from "./pages/AdminModerationPage";
import CasesPage from "./pages/CasesPage";

export default function App() {
    const [user, setUser] = useState(null);
    const [page, setPage] = useState("verify");
    const [checking, setChecking] = useState(Boolean(getToken()));
    const [selectedIndicator, setSelectedIndicator] = useState("");

    const isAdmin = user?.role === "admin";

    useEffect(() => {
        let active = true;

        async function checkAuthentication() {
            if (!getToken()) {
                setChecking(false);
                return;
            }

            try {
                const currentUser = await apiRequest("/api/auth/me");
                if (active) {
                    setUser(currentUser);
                }
            } catch {
                localStorage.removeItem("scamgraph_access_token");
            } finally {
                if (active) {
                    setChecking(false);
                }
            }
        }

        checkAuthentication();

        return () => {
            active = false;
        };
    }, []);

    useEffect(() => {
        if (user && !isAdmin && (page === "moderation" || page === "cases")) {
            setPage("verify");
        }
    }, [user, isAdmin, page]);

    function handleAuthenticated(authenticatedUser) {
        setUser(authenticatedUser);
        setPage("verify");
    }

    function handleLogout() {
        localStorage.removeItem("scamgraph_access_token");
        setUser(null);
        setPage("verify");
    }

    function handleInspectIndicator(indicator) {
        setSelectedIndicator(indicator);
        setPage("verify");
    }

    if (checking) {
        return <div className="loading">Loading ScamGraph...</div>;
    }

    return (
        <div className="app-shell">
            <Header user={user} onLogout={handleLogout} />

            <main>
                <section className="hero">
                    <p className="eyebrow">DIGITAL TRUST · FRAUD AWARENESS</p>

                    <h1>
                        Check First.
                        <br />
                        <span>Trust With Evidence.</span>
                    </h1>

                    <p className="intro">
                        ScamGraph helps users investigate suspicious websites and phone
                        numbers using explainable risk scoring, historical timelines,
                        graph intelligence, and moderated community reports.
                    </p>
                </section>

                {!user ? (
                    <AuthPage onAuthenticated={handleAuthenticated} />
                ) : (
                    <>
                        <nav className="navigation">
                            <button
                                className={page === "verify" ? "active" : ""}
                                onClick={() => setPage("verify")}
                            >
                                Verify
                            </button>

                            <button
                                className={page === "latest" ? "active" : ""}
                                onClick={() => setPage("latest")}
                            >
                                Latest Cases
                            </button>

                            <button
                                className={page === "report" ? "active" : ""}
                                onClick={() => setPage("report")}
                            >
                                Report Scam
                            </button>

                            <button
                                className={page === "history" ? "active" : ""}
                                onClick={() => setPage("history")}
                            >
                                My Reports
                            </button>

                            {isAdmin && (
                                <>
                                    <button
                                        className={page === "moderation" ? "active" : ""}
                                        onClick={() => setPage("moderation")}
                                    >
                                        Admin Moderation
                                    </button>

                                    <button
                                        className={page === "cases" ? "active" : ""}
                                        onClick={() => setPage("cases")}
                                    >
                                        Cases & PDF
                                    </button>
                                </>
                            )}
                        </nav>

                        {page === "verify" && (
                            <DashboardPage
                                user={user}
                                initialIndicator={selectedIndicator}
                            />
                        )}
                        {page === "latest" && (
                            <LatestCasesPage onInspectIndicator={handleInspectIndicator} />
                        )}
                        {page === "report" && <ReportPage />}
                        {page === "history" && <HistoryPage />}
                        {isAdmin && page === "moderation" && <AdminModerationPage />}
                        {isAdmin && page === "cases" && <CasesPage />}
                    </>
                )}

                <aside className="disclaimer">
                    <strong>Security Notice:</strong> ScamGraph provides community-based
                    reports and explainable decision-support indicators. A result showing
                    no known reports does not establish that a website or phone number is
                    safe, and graph links do not prove wrongdoing.
                </aside>
            </main>

            <footer>
                <p>ScamGraph © 2026</p>
                <p>Community-powered Fraud Intelligence Platform</p>
            </footer>
        </div>
    );
}