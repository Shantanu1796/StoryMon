export const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000/api/v1'

export const mediaUrl = (path) => `${API_BASE_URL}${path}`

export class ApiError extends Error {
  constructor(message, status, code = null) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
  }
}

export async function apiRequest(path, { token, body, ...options } = {}) {
  const headers = new Headers(options.headers)
  if (body !== undefined) headers.set('Content-Type', 'application/json')
  if (token) headers.set('Authorization', `Bearer ${token}`)

  let response
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...options,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
    })
  } catch {
    throw new ApiError('Cannot reach the StoryMon API. Start the FastAPI server and try again.', 0)
  }

  if (response.status === 204) return null

  const data = await response.json().catch(() => null)
  if (!response.ok) {
    const detail = data?.detail
    if (detail && typeof detail === 'object' && !Array.isArray(detail)) {
      throw new ApiError(
        detail.message || 'The server could not complete this request.',
        response.status,
        detail.code || null,
      )
    }
    const message = Array.isArray(detail)
      ? detail.map((item) => item.msg).join(', ')
      : detail
    throw new ApiError(
      message || 'The server could not complete this request.',
      response.status,
    )
  }
  return data
}

