/** React hooks around the realtime client. */

import { useEffect, useRef, useState } from 'react'

import { realtime, type ConnectionStatus, type ServerMessage } from './socket'

/** Subscribe to a channel while the component is mounted. `null` subscribes to nothing. */
export function useChannel(channel: string | null, onMessage: (msg: ServerMessage) => void): void {
  const handler = useRef(onMessage)
  useEffect(() => {
    handler.current = onMessage
  })
  useEffect(() => {
    if (!channel) return
    return realtime.subscribe(channel, (msg) => handler.current(msg))
  }, [channel])
}

/** Run `refetch` after each reconnect, so missed events are replaced by fresh REST data. */
export function useRefetchOnReconnect(refetch: () => void): void {
  const ref = useRef(refetch)
  useEffect(() => {
    ref.current = refetch
  })
  useEffect(() => realtime.onReconnect(() => ref.current()), [])
}

export function useConnectionStatus(): ConnectionStatus {
  const [status, setStatus] = useState<ConnectionStatus>(realtime.status)
  useEffect(() => realtime.onStatus(setStatus), [])
  return status
}
