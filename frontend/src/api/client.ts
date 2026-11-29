/**
 * Thin fetch wrapper for the backend REST API.
 *
 * Adds the bearer token, parses JSON and turns error responses into ApiError with the
 * backend's stable `code`, so components can react to specific failures.
 */

export const API_URL: string = import.meta.env.VITE_API_URL ?? 'http://localhost:8000'

const TOKEN_KEY = 'campusconnect.token'

export function getToken(): string | null {
  return sessionStorage.getItem(TOKEN_KEY)
}

export function setToken(token: string | null): void {
  if (token) sessionStorage.setItem(TOKEN_KEY, token)
  else sessionStorage.removeItem(TOKEN_KEY)
}

/** An error response from the API. `body` keeps extra fields such as `current` on 409. */
export class ApiError extends Error {
  readonly status: number
  readonly code: string
  readonly body: Record<string, unknown>

  constructor(status: number, code: string, message: string, body: Record<string, unknown>) {
    super(message)
    this.status = status
    this.code = code
    this.body = body
  }
}

/** Turn FastAPI's 422 list or our {detail, code} into one readable message. */
function messageFrom(body: Record<string, unknown>, status: number): string {
  const detail = body.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    return detail
      .map((e: { loc?: unknown[]; msg?: string }) => {
        const field = Array.isArray(e.loc) ? e.loc[e.loc.length - 1] : 'field'
        return `${String(field)}: ${e.msg ?? 'invalid'}`
      })
      .join('; ')
  }
  return `Request failed (${status})`
}

let onUnauthorized: () => void = () => {}

/** AuthContext registers this so an expired token signs the user out everywhere. */
export function setUnauthorizedHandler(handler: () => void): void {
  onUnauthorized = handler
}

export async function api<T>(
  path: string,
  options: { method?: string; body?: unknown } = {},
): Promise<T> {
  const headers: Record<string, string> = {}
  const token = getToken()
  if (token) headers.Authorization = `Bearer ${token}`
  if (options.body !== undefined) headers['Content-Type'] = 'application/json'

  let response: Response
  try {
    response = await fetch(`${API_URL}${path}`, {
      method: options.method ?? 'GET',
      headers,
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
    })
  } catch {
    throw new ApiError(0, 'network_error', 'Cannot reach the server. Is the backend running?', {})
  }

  if (response.status === 204) return undefined as T
  const body = (await response.json().catch(() => ({}))) as Record<string, unknown>
  if (!response.ok) {
    if (response.status === 401 && token) onUnauthorized()
    const code =
      typeof body.code === 'string'
        ? body.code
        : response.status === 422
          ? 'validation_error'
          : 'error'
    throw new ApiError(response.status, code, messageFrom(body, response.status), body)
  }
  return body as T
}

/** Message to show for any thrown value. */
export function errorText(err: unknown): string {
  return err instanceof Error ? err.message : 'Something went wrong'
}
