/**
 * Shared HTTP client for all RUNWAY X API calls.
 * - Always sends HttpOnly session cookies (`credentials: "same-origin"`).
 * - Automatically attaches the in-memory `X-CSRF-Token` header on unsafe methods.
 * - Parses both string and FastAPI array-style 422 validation errors into readable messages.
 */
let _csrfToken: string | null = null;

export function setCsrfToken(token: string | null): void {
  _csrfToken = token;
}

export function getCsrfToken(): string | null {
  return _csrfToken;
}

export class ApiError extends Error {
  status: number;
  fieldErrors: Record<string, string>;

  constructor(message: string, status: number, fieldErrors: Record<string, string> = {}) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.fieldErrors = fieldErrors;
  }
}

interface ValidationDetailItem {
  loc?: (string | number)[];
  msg?: string;
}

function parseErrorPayload(body: unknown, status: number): { message: string; fieldErrors: Record<string, string> } {
  const fieldErrors: Record<string, string> = {};
  if (body && typeof body === "object" && "detail" in body) {
    const detail = (body as { detail: unknown }).detail;
    if (typeof detail === "string" && detail.trim()) {
      return { message: detail, fieldErrors };
    }
    if (Array.isArray(detail)) {
      const parts: string[] = [];
      for (const item of detail as ValidationDetailItem[]) {
        const cleanMsg = String(item?.msg ?? "Invalid value").replace(/^Value error,\s*/i, "");
        const field = item?.loc?.filter((p) => p !== "body").join(".") || "request";
        if (field && !fieldErrors[field]) {
          fieldErrors[field] = cleanMsg;
        }
        parts.push(`${field}: ${cleanMsg}`);
      }
      if (parts.length > 0) {
        return { message: parts.join("; "), fieldErrors };
      }
    }
  }
  return { message: `Request failed (${status})`, fieldErrors };
}

const UNSAFE_METHODS = new Set(["POST", "PUT", "PATCH", "DELETE"]);

export async function apiRequest<T>(path: string, options: RequestInit = {}): Promise<T> {
  const method = (options.method ?? "GET").toUpperCase();
  const headers = new Headers(options.headers);
  if (options.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (UNSAFE_METHODS.has(method) && _csrfToken && !headers.has("X-CSRF-Token")) {
    headers.set("X-CSRF-Token", _csrfToken);
  }

  let res: Response;
  try {
    res = await fetch(`/api${path}`, {
      ...options,
      method,
      headers,
      credentials: "same-origin",
    });
  } catch {
    throw new ApiError("Can't reach the server. Check that the backend is running.", 0);
  }

  if (!res.ok) {
    let payload: unknown = null;
    try {
      payload = await res.json();
    } catch {
      payload = null;
    }
    const { message, fieldErrors } = parseErrorPayload(payload, res.status);
    throw new ApiError(message, res.status, fieldErrors);
  }

  if (res.status === 204) {
    return undefined as T;
  }
  return (await res.json()) as T;
}
