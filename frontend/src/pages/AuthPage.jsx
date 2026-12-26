import { useState } from "react";
import { apiRequest } from "../api";

export default function AuthPage({ onAuthenticated }) {
    const [mode, setMode] = useState("login"); // "login" | "register" | "verify"

    const [form, setForm] = useState({
        name: "",
        email: "",
        phone_number: "",
        password: ""
    });

    const [pendingEmail, setPendingEmail] = useState("");
    const [otp, setOtp] = useState("");
    const [message, setMessage] = useState("");
    const [error, setError] = useState("");
    const [loading, setLoading] = useState(false);

    function update(field, value) {
        setForm(current => ({
            ...current,
            [field]: value
        }));
    }

    function switchMode(nextMode) {
        setMode(nextMode);
        setError("");
        setMessage("");
    }

    async function handleAuthSubmit(event) {
        event.preventDefault();
        setError("");
        setMessage("");
        setLoading(true);

        try {
            if (mode === "register") {
                const data = await apiRequest("/api/auth/register", {
                    method: "POST",
                    body: JSON.stringify(form)
                });

                setPendingEmail(data.email || form.email.trim().toLowerCase());
                setOtp("");
                setMode("verify");
                setMessage(
                    data.message ||
                        "OTP sent to your email. Check your inbox (or backend terminal in dev mode)."
                );
                return;
            }

            const data = await apiRequest("/api/auth/login", {
                method: "POST",
                body: JSON.stringify({
                    email: form.email.trim(),
                    password: form.password
                })
            });

            localStorage.setItem("scamgraph_access_token", data.access_token);
            onAuthenticated(data.user);
        } catch (err) {
            const msg = err.message || "Authentication failed";
            setError(msg);

            // If user exists but hasn't verified email yet, offer quick jump to OTP step
            if (mode === "login" && msg.toLowerCase().includes("not verified")) {
                setPendingEmail(form.email.trim().toLowerCase());
            }
        } finally {
            setLoading(false);
        }
    }

    async function handleVerifyOtp(event) {
        event.preventDefault();
        setError("");
        setMessage("");
        setLoading(true);

        try {
            const data = await apiRequest("/api/auth/verify-otp", {
                method: "POST",
                body: JSON.stringify({
                    email: pendingEmail,
                    otp: otp.trim()
                })
            });

            localStorage.setItem("scamgraph_access_token", data.access_token);
            onAuthenticated(data.user);
        } catch (err) {
            setError(err.message || "OTP verification failed");
        } finally {
            setLoading(false);
        }
    }

    async function handleResendOtp() {
        setError("");
        setMessage("");
        setLoading(true);

        try {
            const data = await apiRequest("/api/auth/resend-otp", {
                method: "POST",
                body: JSON.stringify({ email: pendingEmail })
            });

            setMessage(data.message || "A new OTP has been sent.");
        } catch (err) {
            setError(err.message || "Could not resend OTP");
        } finally {
            setLoading(false);
        }
    }

    return (
        <section className="panel auth-panel">
            <h2>
                {mode === "login" && "Welcome back"}
                {mode === "register" && "Create your account"}
                {mode === "verify" && "Verify your email"}
            </h2>

            {mode !== "verify" && (
                <div className="switch">
                    <button
                        type="button"
                        onClick={() => switchMode("login")}
                    >
                        Login
                    </button>

                    <button
                        type="button"
                        onClick={() => switchMode("register")}
                    >
                        Register
                    </button>
                </div>
            )}

            {mode !== "verify" ? (
                <form onSubmit={handleAuthSubmit} className="form-grid">
                    {mode === "register" && (
                        <label>
                            Full Name
                            <input
                                required
                                minLength="2"
                                value={form.name}
                                onChange={e => update("name", e.target.value)}
                            />
                        </label>
                    )}

                    <label>
                        Email
                        <input
                            type="email"
                            required
                            value={form.email}
                            onChange={e => update("email", e.target.value)}
                        />
                    </label>

                    {mode === "register" && (
                        <label>
                            Phone Number
                            <input
                                type="tel"
                                inputMode="numeric"
                                required
                                minLength="10"
                                maxLength="10"
                                pattern="\d{10}"
                                placeholder="10-digit mobile number"
                                value={form.phone_number}
                                onChange={e =>
                                    update(
                                        "phone_number",
                                        e.target.value.replace(/\D/g, "").slice(0, 10)
                                    )
                                }
                            />
                        </label>
                    )}

                    <label>
                        Password
                        <input
                            type="password"
                            required
                            minLength="8"
                            maxLength="72"
                            value={form.password}
                            onChange={e => update("password", e.target.value)}
                        />
                    </label>

                    <button className="button button-primary" disabled={loading}>
                        {loading
                            ? "Please wait..."
                            : mode === "login"
                              ? "Login"
                              : "Send OTP"}
                    </button>
                </form>
            ) : (
                <form onSubmit={handleVerifyOtp} className="form-grid">
                    <p className="helper-text">
                        Enter the 6-digit code sent to <strong>{pendingEmail}</strong>.
                    </p>

                    <label>
                        6-Digit OTP
                        <input
                            type="text"
                            inputMode="numeric"
                            required
                            minLength="6"
                            maxLength="6"
                            placeholder="123456"
                            value={otp}
                            onChange={e =>
                                setOtp(e.target.value.replace(/\D/g, "").slice(0, 6))
                            }
                        />
                    </label>

                    <button className="button button-primary" disabled={loading}>
                        {loading ? "Verifying..." : "Verify & Continue"}
                    </button>

                    <div className="switch">
                        <button
                            type="button"
                            disabled={loading}
                            onClick={handleResendOtp}
                        >
                            Resend OTP
                        </button>

                        <button
                            type="button"
                            disabled={loading}
                            onClick={() => switchMode("login")}
                        >
                            Back to Login
                        </button>
                    </div>
                </form>
            )}

            {message && <p className="helper-text">{message}</p>}
            {error && <p className="error-text">{error}</p>}

            {mode === "login" && pendingEmail && error.toLowerCase().includes("not verified") && (
                <button
                    type="button"
                    className="button"
                    onClick={() => switchMode("verify")}
                >
                    Enter OTP for {pendingEmail}
                </button>
            )}
        </section>
    );
}