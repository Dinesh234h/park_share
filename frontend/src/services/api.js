const API = import.meta.env.VITE_API_URL || '/api'
export async function api(path, { token, body, method = 'GET', headers = {}, responseType } = {}) {
  const response = await fetch(API + path, {
    method,
    credentials: 'include',
    headers: { ...headers, ...(body !== undefined && {'Content-Type':'application/json'}), ...(token && {Authorization:'Bearer '+token}) },
    ...(body !== undefined && {body: JSON.stringify(body)})
  })
  if (response.ok && responseType === 'blob') return response.blob()
  if (response.status === 204) return null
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
