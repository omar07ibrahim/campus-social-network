/**
 * WebSocket client for /ws (protocol: docs/websocket.md).
 *
 * - Sends the token as a query parameter (browsers cannot set headers on WebSockets).
 * - Reconnects with exponential backoff (1s, 2s, 4s ... 15s) and re-subscribes.
 * - After a reconnect it notifies listeners so screens refetch over REST, because events
 *   sent while offline are not replayed.
 * - Stops reconnecting after close code 4401 (invalid token).
 */

import { API_URL } from '../api/client'

export type ConnectionStatus = 'offline' | 'connecting' | 'online' | 'reconnecting'

export interface ServerMessage {
  type: string
  channel?: string
  code?: string
  detail?: string
  [key: string]: unknown
}

type MessageListener = (msg: ServerMessage) => void

const MAX_BACKOFF_MS = 15000

class RealtimeClient {
  private socket: WebSocket | null = null
  private token: string | null = null
  private attempt = 0
  private retryTimer: number | undefined
  private pingTimer: number | undefined
  private everConnected = false
  /** Channel -> number of components that want it (reference counted). */
  private wanted = new Map<string, number>()
  private messageListeners = new Map<string, Set<MessageListener>>()
  private statusListeners = new Set<(s: ConnectionStatus) => void>()
  private reconnectListeners = new Set<() => void>()
  status: ConnectionStatus = 'offline'

  connect(token: string): void {
    if (this.token === token && this.socket) return
    this.disconnect()
    this.token = token
    this.open()
  }

  disconnect(): void {
    this.token = null
    this.everConnected = false
    window.clearTimeout(this.retryTimer)
    window.clearInterval(this.pingTimer)
    this.socket?.close(1000)
    this.socket = null
    this.setStatus('offline')
  }

  /** Listen to one channel; returns an unsubscribe function. */
  subscribe(channel: string, listener: MessageListener): () => void {
    let set = this.messageListeners.get(channel)
    if (!set) this.messageListeners.set(channel, (set = new Set()))
    set.add(listener)
    const count = (this.wanted.get(channel) ?? 0) + 1
    this.wanted.set(channel, count)
    if (count === 1) this.send({ type: 'subscribe', channel })
    return () => {
      set.delete(listener)
      const left = (this.wanted.get(channel) ?? 1) - 1
      if (left <= 0) {
        this.wanted.delete(channel)
        this.send({ type: 'unsubscribe', channel })
      } else this.wanted.set(channel, left)
    }
  }

  onStatus(listener: (s: ConnectionStatus) => void): () => void {
    this.statusListeners.add(listener)
    return () => this.statusListeners.delete(listener)
  }

  /** Called after every successful reconnect (not the first connect). */
  onReconnect(listener: () => void): () => void {
    this.reconnectListeners.add(listener)
    return () => this.reconnectListeners.delete(listener)
  }

  private open(): void {
    if (!this.token) return
    this.setStatus(this.everConnected ? 'reconnecting' : 'connecting')
    const url = `${API_URL.replace(/^http/, 'ws')}/ws?token=${encodeURIComponent(this.token)}`
    const socket = new WebSocket(url)
    this.socket = socket

    socket.onmessage = (event) => {
      const msg = JSON.parse(event.data as string) as ServerMessage
      if (msg.type === 'ready') this.onReady()
      else if (msg.channel) this.messageListeners.get(msg.channel)?.forEach((l) => l(msg))
    }
    socket.onclose = (event) => {
      window.clearInterval(this.pingTimer)
      if (this.socket !== socket) return // replaced by a newer socket
      this.socket = null
      if (event.code === 4401 || !this.token) {
        this.setStatus('offline')
        return
      }
      const delay = Math.min(1000 * 2 ** this.attempt, MAX_BACKOFF_MS)
      this.attempt += 1
      this.setStatus('reconnecting')
      this.retryTimer = window.setTimeout(() => this.open(), delay)
    }
  }

  private onReady(): void {
    const isReconnect = this.everConnected
    this.everConnected = true
    this.attempt = 0
    this.setStatus('online')
    for (const channel of this.wanted.keys()) this.send({ type: 'subscribe', channel })
    // Keep idle connections alive through proxies.
    this.pingTimer = window.setInterval(() => this.send({ type: 'ping' }), 25000)
    if (isReconnect) this.reconnectListeners.forEach((l) => l())
  }

  private send(message: object): void {
    if (this.socket?.readyState === WebSocket.OPEN) this.socket.send(JSON.stringify(message))
  }

  private setStatus(status: ConnectionStatus): void {
    this.status = status
    this.statusListeners.forEach((l) => l(status))
  }
}

export const realtime = new RealtimeClient()
