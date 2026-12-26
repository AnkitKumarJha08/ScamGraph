
import { useState } from "react";
import { apiRequest } from "../api";

const categories = [
    "Phishing",
    "Banking Fraud",
    "Fake Customer Support",
    "Investment Scam",
    "Online Shopping Fraud",
    "Lottery Scam",
    "Impersonation",
    "Other"
];

export default function ReportPage() {

    const [form, setForm] = useState({
        entity_type: "website",
        entity_value: "",
        category: "Phishing",
        description: ""
    });

    const [message, setMessage] = useState("");
    const [error, setError] = useState("");
    const [loading, setLoading] = useState(false);

    function update(field, value) {
        setForm(current => ({
            ...current,
            [field]: value
        }));
    }

    async function handleSubmit(event) {
        event.preventDefault();

        setMessage("");
        setError("");
        setLoading(true);

        try {
            await apiRequest("/api/reports", {
                method: "POST",
                body: JSON.stringify(form)
            });

            setMessage(
                "Your scam report was submitted successfully. It is awaiting review."
            );

            setForm(current => ({
                ...current,
                entity_value: "",
                description: ""
            }));

        } catch (err) {
            setError(err.message);
        } finally {
            setLoading(false);
        }
    }

    return (
        <section className="panel">

            <p className="eyebrow">
                COMMUNITY REPORTING
            </p>

            <h2>
                Report a suspicious entity
            </h2>

            <p className="helper-text">
                Help protect other users by reporting
                suspicious websites and phone numbers.
            </p>

            <form
                onSubmit={handleSubmit}
                className="form-grid"
            >

                <label>
                    Entity Type

                    <select
                        value={form.entity_type}
                        onChange={event =>
                            update(
                                "entity_type",
                                event.target.value
                            )
                        }
                    >
                        <option value="website">
                            Website
                        </option>

                        <option value="phone">
                            Phone Number
                        </option>
                    </select>

                </label>

                <label>
                    {form.entity_type === "website"
                        ? "Website URL"
                        : "Phone Number"}

                    <input
                        type="text"
                        required
                        value={form.entity_value}
                        onChange={event =>
                            update(
                                "entity_value",
                                event.target.value
                            )
                        }
                        placeholder={
                            form.entity_type === "website"
                                ? "example.com"
                                : "+919876543210"
                        }
                    />

                </label>

                <label>
                    Scam Category

                    <select
                        value={form.category}
                        onChange={event =>
                            update(
                                "category",
                                event.target.value
                            )
                        }
                    >
                        {categories.map(category => (
                            <option
                                key={category}
                                value={category}
                            >
                                {category}
                            </option>
                        ))}
                    </select>

                </label>

                <label>
                    Incident Description

                    <textarea
                        required
                        minLength="10"
                        maxLength="5000"
                        rows="5"
                        value={form.description}
                        onChange={event =>
                            update(
                                "description",
                                event.target.value
                            )
                        }
                        placeholder="Describe what happened..."
                    />

                </label>

                <button
                    className="button button-primary"
                    disabled={loading}
                >
                    {loading
                        ? "Submitting..."
                        : "Submit Scam Report"}
                </button>

            </form>

            {message && (
                <p className="success-text">
                    {message}
                </p>
            )}

            {error && (
                <p className="error-text">
                    {error}
                </p>
            )}

        </section>
    );
}
