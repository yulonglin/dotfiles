/**
 * JSON-RPC client for `signal-cli daemon --socket <path>`: newline-delimited
 * JSON over a Unix socket. Reconnects with backoff; the daemon may be stopped
 * (vault locked) when the session starts, or restarted under it.
 */

import { connect, type Socket } from 'net'

type Pending = { resolve: (v: any) => void; reject: (e: Error) => void; timer: ReturnType<typeof setTimeout> }

export class RpcError extends Error {
  constructor(message: string, readonly code?: number) {
    super(message)
  }
}

export class SignalRpc {
  private sock: Socket | null = null
  private buf = ''
  private nextId = 1
  private pending = new Map<string, Pending>()
  private backoff = 1000
  private closed = false
  private connected = false
  private onNote: (method: string, params: unknown) => void = () => {}
  private log: (s: string) => void

  constructor(readonly path: string, log: (s: string) => void = () => {}) {
    this.log = log
  }

  onNotification(cb: (method: string, params: unknown) => void): void {
    this.onNote = cb
  }

  get isConnected(): boolean {
    return this.connected
  }

  start(): void {
    if (this.closed) return
    const s = connect(this.path)
    this.sock = s
    s.setEncoding('utf8')
    s.on('connect', () => {
      this.connected = true
      this.backoff = 1000
      this.log(`connected to ${this.path}`)
    })
    s.on('data', (chunk: string) => this.onData(chunk))
    s.on('error', err => {
      // ENOENT/ECONNREFUSED while the vault is locked: expected, keep quiet after the first.
      if (this.backoff <= 1000) this.log(`socket error: ${err.message}`)
    })
    s.on('close', () => {
      const was = this.connected
      this.connected = false
      this.sock = null
      for (const [id, p] of this.pending) {
        clearTimeout(p.timer)
        p.reject(new RpcError('signal-cli daemon connection closed'))
        this.pending.delete(id)
      }
      if (this.closed) return
      if (was) this.log('disconnected; reconnecting')
      const wait = this.backoff
      this.backoff = Math.min(this.backoff * 2, 30000)
      setTimeout(() => this.start(), wait).unref()
    })
  }

  stop(): void {
    this.closed = true
    this.sock?.destroy()
  }

  private onData(chunk: string): void {
    this.buf += chunk
    let nl: number
    while ((nl = this.buf.indexOf('\n')) >= 0) {
      const line = this.buf.slice(0, nl).trim()
      this.buf = this.buf.slice(nl + 1)
      if (!line) continue
      let msg: any
      try {
        msg = JSON.parse(line)
      } catch {
        this.log(`unparseable line from daemon (${line.length} chars)`)
        continue
      }
      if (msg.id != null && this.pending.has(String(msg.id))) {
        const p = this.pending.get(String(msg.id))!
        this.pending.delete(String(msg.id))
        clearTimeout(p.timer)
        if (msg.error) p.reject(new RpcError(msg.error.message ?? 'signal-cli error', msg.error.code))
        else p.resolve(msg.result)
      } else if (typeof msg.method === 'string') {
        try {
          this.onNote(msg.method, msg.params)
        } catch (err) {
          this.log(`notification handler threw: ${err}`)
        }
      }
    }
  }

  request(method: string, params: Record<string, unknown> = {}, timeoutMs = 60000): Promise<any> {
    if (!this.sock || !this.connected) {
      return Promise.reject(
        new RpcError(
          'Signal daemon is not reachable. The owner unlocks it in a terminal with `signal-channel unlock`.',
        ),
      )
    }
    const id = String(this.nextId++)
    return new Promise((resolve, reject) => {
      const timer = setTimeout(() => {
        this.pending.delete(id)
        reject(new RpcError(`signal-cli ${method} timed out after ${timeoutMs / 1000}s`))
      }, timeoutMs)
      this.pending.set(id, { resolve, reject, timer })
      this.sock!.write(JSON.stringify({ jsonrpc: '2.0', id, method, params }) + '\n')
    })
  }
}
