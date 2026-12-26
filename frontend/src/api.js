
const API_BASE =
    import.meta.env.VITE_API_URL ||
    "http://127.0.0.1:8000";


export function getToken() {

    return localStorage.getItem(
        "scamgraph_access_token"
    );
}


export async function apiRequest(
    path,
    options = {}
) {

    const headers = {
        ...(options.headers || {})
    };

    if (!(options.body instanceof FormData)) {
        headers["Content-Type"] = "application/json";
    }

    const token = getToken();

    if (token) {
        headers.Authorization = `Bearer ${token}`;
    }

    const response = await fetch(
        `${API_BASE}${path}`,
        {
            ...options,
            headers
        }
    );

    const data = await response.json().catch(
        () => ({})
    );

    if (!response.ok) {

        throw new Error(
            typeof data.detail === "string"
                ? data.detail
                : "Request failed"
        );
    }

    return data;
}
