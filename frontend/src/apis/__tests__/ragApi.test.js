import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { parseRagSse, parseSseEvents, streamRagQuery } from '../ragApi'

/**
 * Unit tests for the pure SSE parser (Phase 8 §8.2).
 * The wire contract being parsed (Phase 6):
 *     : connected\n\n
 *     data: {"type":"token","text":"..."}\n\n
 *     data: {"type":"final","sources":[...],"diagnostics":{...}}\n\n
 */

describe('parseSseEvents', () => {
  it('extracts only objects from data: lines', () => {
    const body = [
      ': connected\n',
      '',
      'data: {"type":"token","text":"Hi"}',
      '',
      'data: {"type":"final","sources":[],"diagnostics":{}}',
      '\n',
    ].join('\n')

    const events = parseSseEvents(body)

    expect(events).toEqual([
      { type: 'token', text: 'Hi' },
      { type: 'final', sources: [], diagnostics: {} },
    ])
  })

  it('ignores non-data lines (comments) and blank lines', () => {
    const body = ': connected\n\ndata: {"type":"token","text":"A"}\n'
    const events = parseSseEvents(body)
    expect(events).toHaveLength(1)
    expect(events[0]).toEqual({ type: 'token', text: 'A' })
  })

  it('skips malformed JSON lines without throwing', () => {
    const body = 'data: {broken json\n\ndata: {"type":"token","text":"ok"}\n'
    const events = parseSseEvents(body)
    expect(events).toHaveLength(1)
    expect(events[0]).toEqual({ type: 'token', text: 'ok' })
  })

  it('tolerates CRLF line endings', () => {
    const body = ': connected\r\n\r\ndata: {"type":"token","text":"CRLF"}\r\n'
    const events = parseSseEvents(body)
    expect(events).toEqual([{ type: 'token', text: 'CRLF' }])
  })
})

describe('parseRagSse', () => {
  it('accumulates the full answer from token-only events', () => {
    const body = [
      ': connected\n\n',
      'data: {"type":"token","text":"The answer"}\n\n',
      'data: {"type":"token","text":" is grounded."}\n\n',
    ].join('')

    const result = parseRagSse(body)

    expect(result.answer).toBe('The answer is grounded.')
    expect(result.sources).toEqual([])
    expect(result.diagnostics).toEqual({})
  })

  it('enriches with sources and diagnostics from the final event', () => {
    const sources = [
      { chunk_id: 'c1', filename: 'report.pdf', page_start: 2, page_end: 4 },
    ]
    const diagnostics = { cache_hit: false, chunks_retrieved: 6, sources_used: 1 }
    const body = [
      `data: {"type":"token","text":"Summary:"}\n\n`,
      `data: ${JSON.stringify({ type: 'final', sources, diagnostics })}\n\n`,
    ].join('')

    const result = parseRagSse(body)

    expect(result.answer).toBe('Summary:')
    expect(result.sources).toEqual(sources)
    expect(result.diagnostics).toEqual(diagnostics)
  })

  it('yields [] for a final event with empty sources', () => {
    const body =
      'data: {"type":"final","sources":[],"diagnostics":{"insufficient_evidence":true}}\n\n'

    const result = parseRagSse(body)

    expect(result.sources).toEqual([])
    expect(result.diagnostics.insufficient_evidence).toBe(true)
  })

  it('ignores comment lines interspersed among data lines', () => {
    const body = [
      ': connected\n\n',
      'data: {"type":"token","text":"Hi"}\n\n',
      ': keepalive ping\n\n',
      'data: {"type":"token","text":"!"}\n\n',
    ].join('')

    const result = parseRagSse(body)

    expect(result.answer).toBe('Hi!')
  })

  it('skips malformed lines without throwing or losing subsequent tokens', () => {
    const body = [
      'data: {"type":"token","text":"part1"}\n\n',
      'data: not-json\n\n',
      'data: {"type":"token","text":"part2"}\n\n',
    ].join('')

    const result = parseRagSse(body)

    expect(result.answer).toBe('part1part2')
  })

  it('captures a mid-stream error event surfaced by the backend', () => {
    const body = 'data: {"type":"error","detail":"Internal error during answer generation."}\n\n'

    const result = parseRagSse(body)

    expect(result.error).toBe('Internal error during answer generation.')
  })

  it('returns an empty answer object for an empty body', () => {
    const result = parseRagSse('')
    expect(result).toEqual({ answer: '', sources: [], diagnostics: {} })
  })
})

function _makeStreamResponse(chunks, status = 200) {
  const encoder = new TextEncoder()
  let idx = 0
  return {
    ok: status >= 200 && status < 300,
    status,
    statusText: status === 200 ? 'OK' : 'Error',
    body: {
      getReader() {
        return {
          async read() {
            if (idx >= chunks.length) {
              return { value: undefined, done: true }
            }
            const value = encoder.encode(chunks[idx++])
            return { value, done: false }
          },
        }
      },
    },
  }
}

describe('streamRagQuery', () => {
  const originalFetch = globalThis.fetch
  const originalStorage = globalThis.localStorage

  beforeEach(() => {
    const store = new Map()
    globalThis.localStorage = {
      getItem: (k) => (store.has(k) ? store.get(k) : null),
      setItem: (k, v) => store.set(k, String(v)),
      removeItem: (k) => store.delete(k),
      clear: () => store.clear(),
    }
  })

  afterEach(() => {
    globalThis.fetch = originalFetch
    globalThis.localStorage = originalStorage
    vi.restoreAllMocks()
  })

  it('streams tokens incrementally across split TCP chunks', async () => {
    localStorage.setItem('pkb_access_token', 'jwt-test-token')
    const chunks = [
      ': connected\n\ndata: {"type":"token","text":"Hello "}\n\n',
      'data: {"type":"tok',
      'en","text":"world!"}\n\ndata: {"type":"final","sources":[{"chunk_id":"c1"}],"diagnostics":{"cache_hit":false}}\n\n',
    ]

    globalThis.fetch = vi.fn().mockResolvedValue(_makeStreamResponse(chunks, 200))

    const seen = []
    const result = await streamRagQuery(
      { question: 'Hi?', file_ids: [1] },
      (acc) => seen.push(acc),
    )

    expect(globalThis.fetch).toHaveBeenCalledTimes(1)
    const [, init] = globalThis.fetch.mock.calls[0]
    expect(init.headers.Authorization).toBe('Bearer jwt-test-token')
    expect(seen).toEqual(['Hello ', 'Hello world!'])
    expect(result).toEqual({
      answer: 'Hello world!',
      sources: [{ chunk_id: 'c1' }],
      diagnostics: { cache_hit: false },
    })
  })

  it('evicts token on 401 Unauthorized', async () => {
    localStorage.setItem('pkb_access_token', 'expired-token')
    globalThis.fetch = vi.fn().mockResolvedValue({
      ok: false,
      status: 401,
      statusText: 'Unauthorized',
    })

    await expect(streamRagQuery({ question: 'Hi?' })).rejects.toMatchObject({
      status: 401,
    })
    expect(localStorage.getItem('pkb_access_token')).toBeNull()
  })

  it('surfaces backend detail message on non-OK responses', async () => {
    globalThis.fetch = vi.fn().mockResolvedValue({
      ok: false,
      status: 400,
      statusText: 'Bad Request',
      json: async () => ({ detail: 'Invalid file IDs.' }),
    })

    await expect(streamRagQuery({ question: 'Hi?' })).rejects.toMatchObject({
      status: 400,
      message: 'Invalid file IDs.',
    })
  })
})