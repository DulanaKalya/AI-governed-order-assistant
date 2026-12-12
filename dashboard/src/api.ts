import { accessToken } from "./auth";

// Same-origin: nginx (or the Vite dev server) proxies /api to the agent.
const API_BASE = "/api";

export class ApiError extends Error {
  status: number;
  /** Governance control that stopped the request, when the agent names one. */
  control: string | null;

  constructor(status: number, message: string, control: string | null) {
    super(message);
    this.status = status;
    this.control = control;
  }
}

function errorMessage(body: unknown, status: number): string {
  if (body && typeof body === "object" && "detail" in body) {
    const detail = (body as { detail: unknown }).detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail) && detail[0]?.msg) return String(detail[0].msg);
  }
  if (status === 0) return "The ShopEase agent could not be reached.";
  return `Request failed with status ${status}.`;
}

export async function api<T>(
  path: string,
  options: { method?: "GET" | "POST"; body?: unknown } = {},
): Promise<T> {
  const token = await accessToken();
  if (!token) throw new ApiError(401, "Your session has ended. Sign in again.", null);

  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      method: options.method ?? "GET",
      headers: {
        Authorization: `Bearer ${token}`,
        ...(options.body !== undefined && { "Content-Type": "application/json" }),
      },
      body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
    });
  } catch {
    throw new ApiError(0, errorMessage(null, 0), null);
  }

  const body = await response.json().catch(() => null);

  if (!response.ok) {
    throw new ApiError(
      response.status,
      errorMessage(body, response.status),
      response.headers.get("X-Governance-Control"),
    );
  }

  return body as T;
}
