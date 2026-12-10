const TOKEN_KEY = 'zdmj_token'

export function getToken() {
  return localStorage.getItem(TOKEN_KEY) || ''
}

export function setToken(token) {
  if (token) localStorage.setItem(TOKEN_KEY, token)
  else localStorage.removeItem(TOKEN_KEY)
}

export class ApiError extends Error {
  constructor(message, status, data) {
    super(message)
    this.status = status
    this.data = data
  }
}

function authHeaders() {
  const token = getToken()
  return token ? { 'X-Token': token } : {}
}

export async function api(path, { method = 'GET', body, headers = {} } = {}) {
  const finalHeaders = { ...authHeaders(), ...headers }
  let payload = body
  if (body && !(body instanceof FormData)) {
    finalHeaders['Content-Type'] = 'application/json'
    payload = JSON.stringify(body)
  }
  const res = await fetch(`/api${path}`, {
    method,
    headers: finalHeaders,
    body: payload,
    credentials: 'include',
  })
  const data = await res.json().catch(() => null)
  if (!res.ok) {
    const msg = data?.error?.message || `请求失败（${res.status}）`
    throw new ApiError(msg, res.status, data)
  }
  return data
}

/**
 * 解析 SSE 流：event: xxx / data: {...}
 * handlers: { meta, delta, jobs, done, error }
 */
export async function streamChat(payload, handlers = {}) {
  const res = await fetch('/api/chat/stream', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', ...authHeaders() },
    body: JSON.stringify(payload),
    credentials: 'include',
  })
  if (!res.ok) {
    const data = await res.json().catch(() => null)
    throw new ApiError(data?.error?.message || '对话请求失败', res.status, data)
  }

  const reader = res.body.getReader()
  const decoder = new TextDecoder('utf-8')
  let buffer = ''

  const emit = (block) => {
    let event = 'message'
    const dataLines = []
    block.split('\n').forEach((line) => {
      if (line.startsWith('event:')) event = line.slice(6).trim()
      else if (line.startsWith('data:')) dataLines.push(line.slice(5).trim())
    })
    if (!dataLines.length) return
    let data = null
    try {
      data = JSON.parse(dataLines.join('\n'))
    } catch {
      return
    }
    if (handlers[event]) handlers[event](data)
  }

  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    const blocks = buffer.split('\n\n')
    buffer = blocks.pop() || ''
    blocks.forEach(emit)
  }
  if (buffer.trim()) emit(buffer)
}
