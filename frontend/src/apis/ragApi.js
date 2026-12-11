import { getToken, clearToken } from '../services/authService'

/**
 * frontend/src/apis/ragApi.js
 *
 * Phase 8 RAG network client. Speaks ONLY the SSE wire contract exposed by
 * POST /rag/query (Phase 6):
 *
 *     : connected\n\n                                              <- comment, ignore
 *     data: {"type":"token","text":"..."}\n\n                      <- answer token
 *     data: {"type":"final","sources":[...],"diagnostics":{...}}\n\n <- answer complete
 *     data: {"type":"error","detail":"..."}\n\n                    <- mid-stream failure
 *
 * Layer rules (Phase 8 §5.1): this file contains network + SSE framing only.
 * No React state, no business rules, no JSX. The pure `parseRagSse` parser is
 * exported separately so Step 5 / Step 7 can unit-test it in isolation.
 */

/**
 * Parse a raw SSE response body into a RAG answer object.
 * Pure function: no network, no React, deterministic on `body`.
 *
 * @param {string} body Raw text received from POST /rag/query
 * @returns {{ answer: string, sources: Array<object>, diagnostics: object, error?: string }}
 */
export function parseRagSse(body) {
  const result = {
    answer: '',
    sources: [],
    diagnostics: {},
  }

  const lines = String(body).split(/\r?\n/)

  for (const line of lines) {
    if (!line.startsWith('data: ')) continue

    const payloadJson = line.slice('data: '.length).trim()
    if (!payloadJson) continue

    let event
    try {
      event = JSON.parse(payloadJson)
    } catch {
      // Malformed line: skip without throwing (Phase 8 §8.2 tolerance).
      continue
    }

    if (event.type === 'token') {
      if (typeof event.text === 'string') {
        result.answer += event.text
      }
    } else if (event.type === 'final') {
      result.sources = Array.isArray(event.sources) ? event.sources : []
      result.diagnostics = event.diagnostics && typeof event.diagnostics === 'object'
        ? event.diagnostics
        : {}
    } else if (event.type === 'error') {
      result.error = event.detail || 'Answer generation failed mid-stream.'
    }
  }

  return result
}

/**
 * Apply a single SSE line to the accumulated stream state and notify `onToken`.
 *
 * @param {string} line Raw SSE line (without trailing newline).
 * @param {{ answer: string, sources: Array<object>, diagnostics: object, error?: string }} state
 * @param {(text: string) => void} [onToken]
 */
function _applySseLine(line, state, onToken) {
  const trimmed = line.replace(/\r$/, '')
  if (!trimmed.startsWith('data: ')) return

  const payloadJson = trimmed.slice('data: '.length).trim()
  if (!payloadJson) return

  let event
  try {
    event = JSON.parse(payloadJson)
  } catch {
    // Malformed line: skip without throwing.
    return
  }

  if (event.type === 'token' && typeof event.text === 'string') {
    state.answer += event.text
    if (typeof onToken === 'function') onToken(state.answer)
  } else if (event.type === 'final') {
    state.sources = Array.isArray(event.sources) ? event.sources : []
    state.diagnostics =
      event.diagnostics && typeof event.diagnostics === 'object'
        ? event.diagnostics
        : {}
  } else if (event.type === 'error') {
    state.error = event.detail || 'Answer generation failed mid-stream.'
  }
}

/**
 * Stream a RAG answer from POST /rag/query over SSE using fetch() + ReadableStream.
 *
 * Uses native fetch() instead of Axios because browser XHR buffers text
 * responses until the stream closes. Reads chunks incrementally as they arrive
 * and invokes `onToken` with the progressively-accumulated answer.
 *
 * @param {{ question: string, file_ids?: number[], top_k?: number, score_threshold?: number }} payload
 * @param {(text: string) => void} onToken Called with each accumulated answer text.
 * @param {AbortSignal} [signal] Optional AbortSignal to cancel the request.
 * @returns {Promise<{ answer: string, sources: Array<object>, diagnostics: object, error?: string }>}
 */
export async function streamRagQuery(payload, onToken, signal) {
  const baseUrl = (import.meta.env.VITE_API_URL || 'http://localhost:8000').replace(/\/$/, '')
  const headers = {
    'Content-Type': 'application/json',
    Accept: 'text/event-stream',
  }
  const token = getToken()
  if (token) {
    headers.Authorization = `Bearer ${token}`
  }

  const controller = new AbortController()
  const onCallerAbort = () => controller.abort()
  if (signal) {
    if (signal.aborted) {
      controller.abort()
    } else {
      signal.addEventListener('abort', onCallerAbort, { once: true })
    }
  }
  const timeoutId = setTimeout(() => controller.abort(), 60000)

  try {
    const response = await fetch(`${baseUrl}/rag/query`, {
      method: 'POST',
      headers,
      body: JSON.stringify(payload),
      signal: controller.signal,
    })

    if (response.status === 401) {
      clearToken()
      if (typeof window !== 'undefined') {
        window.location.reload()
      }
      throw { message: 'Session expired. Please sign in again.', status: 401 }
    }

    if (!response.ok) {
      let data = null
      try {
        data = await response.json()
      } catch {
        // Non-JSON error body; fall back to statusText.
      }
      throw {
        message: data?.detail || response.statusText || 'Request failed.',
        status: response.status,
        data,
      }
    }

    const state = { answer: '', sources: [], diagnostics: {} }

    if (!response.body || typeof response.body.getReader !== 'function') {
      const body = await response.text()
      for (const line of String(body).split(/\r?\n/)) {
        _applySseLine(line, state, onToken)
      }
      return state
    }

    const reader = response.body.getReader()
    const decoder = new TextDecoder('utf-8')
    let buffer = ''

    while (true) {
      const { value, done } = await reader.read()
      if (done) break

      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split('\n')
      buffer = lines.pop() ?? ''

      for (const line of lines) {
        _applySseLine(line, state, onToken)
      }
    }

    buffer += decoder.decode()
    if (buffer) {
      for (const line of buffer.split('\n')) {
        _applySseLine(line, state, onToken)
      }
    }

    return state
  } finally {
    clearTimeout(timeoutId)
    if (signal) {
      signal.removeEventListener('abort', onCallerAbort)
    }
  }
}

/**
 * Split raw SSE text into an array of parsed event objects.
 * Shared by parseRagSse and streamRagQuery so parsing is a single source of
 * truth; tolerant of comment lines (": connected"), blank lines, and bad JSON.
 *
 * @param {string} body Raw SSE response body.
 * @returns {Array<object>}
 */
export function parseSseEvents(body) {
  const events = []
  const lines = String(body).split(/\r?\n/)

  for (const line of lines) {
    if (!line.startsWith('data: ')) continue

    const payloadJson = line.slice('data: '.length).trim()
    if (!payloadJson) continue

    try {
      events.push(JSON.parse(payloadJson))
    } catch {
      // Malformed line: skip without throwing.
    }
  }

  return events
}