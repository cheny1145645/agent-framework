/**
 * Gateway WebSocket Client - 实时双向通信
 * 模仿 OpenClaw 的 Gateway 协议实现
 */

export interface GatewayHelloOk {
  type: 'hello-ok'
  protocol: number
  server?: {
    version?: string
    connId?: string
  }
  features?: { methods?: string[]; events?: string[] }
  snapshot?: unknown
}

export interface GatewayEventFrame {
  type: 'event'
  event: string
  payload?: unknown
  seq?: number
  stateVersion?: { presence: number; health: number }
}

export interface GatewayResponseFrame {
  type: 'res'
  id: string
  ok: boolean
  payload?: unknown
  error?: {
    code: string
    message: string
    details?: unknown
    retryable?: boolean
    retryAfterMs?: number
  }
}

export interface GatewayErrorInfo {
  code: string
  message: string
  details?: unknown
  retryable?: boolean
  retryAfterMs?: number
}

export class GatewayRequestError extends Error {
  readonly gatewayCode: string
  readonly details?: unknown
  readonly retryable: boolean
  readonly retryAfterMs?: number

  constructor(error: GatewayErrorInfo) {
    super(error.message)
    this.name = 'GatewayRequestError'
    this.gatewayCode = error.code
    this.details = error.details
    this.retryable = error.retryable === true
    this.retryAfterMs = error.retryAfterMs
  }
}

type Pending = {
  resolve: (value: unknown) => void
  reject: (err: unknown) => void
}

export interface GatewayClientOptions {
  url: string
  token?: string
  onHello?: (hello: GatewayHelloOk) => void
  onEvent?: (evt: GatewayEventFrame) => void
  onClose?: (info: { code: number; reason: string; error?: GatewayErrorInfo }) => void
}

export class GatewayClient {
  private ws: WebSocket | null = null
  private pending = new Map<string, Pending>()
  private closed = false
  private backoffMs = 800
  private connectTimer: number | null = null

  constructor(private opts: GatewayClientOptions) {}

  start() {
    this.closed = false
    this.connect()
  }

  stop() {
    this.closed = true
    this.clearConnectTimer()
    this.ws?.close()
    this.ws = null
    this.flushPending(new Error('gateway client stopped'))
  }

  get connected() {
    return this.ws?.readyState === WebSocket.OPEN
  }

  private connect() {
    if (this.closed) return
    this.ws = new WebSocket(this.opts.url)
    this.ws.addEventListener('open', () => this.onOpen())
    this.ws.addEventListener('message', (ev) => this.handleMessage(String(ev.data ?? '')))
    this.ws.addEventListener('close', (ev) => {
      this.ws = null
      this.flushPending(new Error(`gateway closed (${ev.code}): ${ev.reason}`))
      this.opts.onClose?.({ code: ev.code, reason: ev.reason })
      if (!this.closed) {
        this.scheduleReconnect()
      }
    })
    this.ws.addEventListener('error', (ev) => {
      // WebSocket error会被close事件捕获，避免重复日志
      console.warn('[Gateway] WebSocket error:', ev)
    })
  }

  private scheduleReconnect() {
    if (this.closed) return
    const delay = this.backoffMs
    this.backoffMs = Math.min(this.backoffMs * 1.7, 15000)
    this.connectTimer = window.setTimeout(() => {
      this.connect()
    }, delay)
  }

  private clearConnectTimer() {
    if (this.connectTimer !== null) {
      window.clearTimeout(this.connectTimer)
      this.connectTimer = null
    }
  }

  private flushPending(err: Error) {
    for (const [, p] of this.pending) {
      p.reject(err)
    }
    this.pending.clear()
  }

  private onOpen() {
    // 发送连接握手
    const connectParams = {
      type: 'connect',
      token: this.opts.token,
      protocol: 1,
    }
    this.ws?.send(JSON.stringify(connectParams))
  }

  private handleMessage(raw: string) {
    let parsed: unknown
    try {
      parsed = JSON.parse(raw)
    } catch {
      return
    }

    const frame = parsed as { type?: unknown }

    if (frame.type === 'event') {
      const evt = parsed as GatewayEventFrame
      this.opts.onEvent?.(evt)
      return
    }

    if (frame.type === 'res') {
      const res = parsed as GatewayResponseFrame
      const pending = this.pending.get(res.id)
      if (!pending) return
      this.pending.delete(res.id)
      if (res.ok) {
        pending.resolve(res.payload)
      } else {
        pending.reject(
          new GatewayRequestError({
            code: res.error?.code ?? 'UNAVAILABLE',
            message: res.error?.message ?? 'request failed',
            details: res.error?.details,
            retryable: res.error?.retryable,
            retryAfterMs: res.error?.retryAfterMs,
          })
        )
      }
      return
    }

    if (frame.type === 'hello-ok') {
      const hello = parsed as GatewayHelloOk
      this.opts.onHello?.(hello)
      return
    }
  }

  request<T = unknown>(method: string, params?: unknown): Promise<T> {
    if (!this.ws || this.ws.readyState !== WebSocket.OPEN) {
      return Promise.reject(new Error('gateway not connected'))
    }
    const id = this.generateId()
    const frame = { type: 'req', id, method, params }
    const p = new Promise<T>((resolve, reject) => {
      this.pending.set(id, { resolve: (v) => resolve(v as T), reject })
    })
    this.ws.send(JSON.stringify(frame))
    return p
  }

  private generateId(): string {
    if (typeof crypto !== 'undefined' && crypto.randomUUID) {
      return crypto.randomUUID()
    }
    // Fallback for older browsers
    return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, (c) => {
      const r = (Math.random() * 16) | 0
      const v = c === 'x' ? r : (r & 0x3) | 0x8
      return v.toString(16)
    })
  }
}
