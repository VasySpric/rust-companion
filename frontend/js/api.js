import { API_BASE_URL } from "./config.js";

let apiKey = null;

export class ApiError extends Error {
    constructor(status, detail, retryAfter = null) {
        super(`API error: ${status}`);

        this.status = status;
        this.detail = detail;
        this.retryAfter = retryAfter;
    }
}

export function setApiKey(key) {
    apiKey = key;
}

export function clearApiKey() {
    apiKey = null;
}

export async function apiRequest(
    endpoint,
    {
        method = "GET",
        params = {},
        body = null,
        signal,
    } = {}
) {
    const path = endpoint.replace(/^\/+/, "");
    const base = new URL(API_BASE_URL);
    const url = new URL(path, base);

    if (
        url.origin !== base.origin ||
        !url.pathname.startsWith(base.pathname)
    ) {
        throw new Error("Invalid API endpoint");
    }

    for (const [key, value] of Object.entries(params)) {
        if (value !== null && value !== undefined && value !== "") {
            url.searchParams.set(key, String(value));
        }
    }

    const headers = {
        Accept: "application/json",
    };

    if (apiKey) {
        headers["X-API-Key"] = apiKey;
    }

    if (body !== null) {
        headers["Content-Type"] = "application/json";
    }

    const response = await fetch(url, {
        method,
        headers,
        body: body !== null ? JSON.stringify(body) : undefined,
        cache: "no-store",
        redirect: "error",
        signal,
    });

    if (response.status === 204) {
        return null;
    }

    const data = await response.json().catch(() => null);

    if (!response.ok) {
        if (response.status === 401) {
            clearApiKey();

            document.dispatchEvent(
                new Event("unauthorized")
            );
        }

        throw new ApiError(
            response.status,
            data?.detail,
            response.headers.get("Retry-After")
        );
    }

    return data;
}
