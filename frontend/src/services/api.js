const API = import.meta.env.VITE_API_URL || '/api'
export async function api(path, { token, body, method = 'GET' } = {}) {
  const response = await fetch(API + path, {
    method,
    headers: { ...(body !== undefined && {'Content-Type': 'application/json'}), ...(token && {Authorization:'Bearer '+token}) },
    ...(body !== undefined && {body: JSON.stringify(body)})
  })
  const data = await response.json().catch(() => ({}))
  if (!response.ok) {
    const detail = data.detail
    const message = typeof detail === 'string' ? detail : Array.isArray(detail) ? detail.map(e => e.msg).join('; ') : 'Unable to complete the request.'
    const error = new Error(message)
    error.status = response.status
    throw error
  }
  return data
}
