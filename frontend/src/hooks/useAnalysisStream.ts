import { useEffect, useRef, useState } from 'react'
import { useAnalysisStore, StreamingEvent } from '@/store/analysisStore'

interface UseAnalysisStreamOptions {
  sessionId: string
  onError?: (error: Error) => void
  onComplete?: () => void
}

export function useAnalysisStream({ sessionId, onError, onComplete }: UseAnalysisStreamOptions) {
  const eventSourceRef = useRef<EventSource | null>(null)
  const reconnectAttemptsRef = useRef(0)
  const reconnectTimeoutRef = useRef<NodeJS.Timeout | null>(null)
  const isCompletedRef = useRef(false)
  const processedSeqRef = useRef<Set<number>>(new Set()) // Track processed sequence numbers
  const [isConnected, setIsConnected] = useState(false)

  const { handleStreamEvent, setConnectionStatus, setError } = useAnalysisStore()

  const MAX_RECONNECT_ATTEMPTS = 20
  const RECONNECT_DELAYS = [1000, 2000, 4000, 8000, 10000]

  /**
   * Process a single event, deduplicating by sequence number.
   * Returns true if this was a report_ready event.
   */
  const processEvent = (data: StreamingEvent): boolean => {
    // Deduplicate — skip if we've already processed this sequence number
    if (data.sequence_number > 0 && processedSeqRef.current.has(data.sequence_number)) {
      return data.event_type === 'report_ready'
    }

    if (data.sequence_number > 0) {
      processedSeqRef.current.add(data.sequence_number)
    }

    handleStreamEvent(data)
    return data.event_type === 'report_ready'
  }

  const connect = () => {
    if (isCompletedRef.current) return
    if (eventSourceRef.current) return

    const apiUrl = process.env.NEXT_PUBLIC_API_URL || ''
    const url = `${apiUrl}/api/v1/analysis/${sessionId}/stream`

    try {
      setConnectionStatus('connecting')
      const eventSource = new EventSource(url)
      eventSourceRef.current = eventSource

      eventSource.onopen = () => {
        console.log('SSE connection opened')
        setIsConnected(true)
        setConnectionStatus('connected')
        reconnectAttemptsRef.current = 0
      }

      eventSource.onmessage = (event) => {
        try {
          const data: StreamingEvent = JSON.parse(event.data)
          const isComplete = processEvent(data)

          if (isComplete) {
            console.log('Analysis complete — closing SSE stream')
            isCompletedRef.current = true

            if (eventSourceRef.current) {
              eventSourceRef.current.close()
              eventSourceRef.current = null
            }

            setIsConnected(false)
            setConnectionStatus('disconnected')
            onComplete?.()
          }
        } catch (err) {
          console.error('Failed to parse SSE message:', err)
        }
      }

      eventSource.onerror = () => {
        // If analysis is complete, this is just the server closing — ignore
        if (isCompletedRef.current) {
          if (eventSourceRef.current) {
            eventSourceRef.current.close()
            eventSourceRef.current = null
          }
          setIsConnected(false)
          return
        }

        console.error('SSE connection error')
        setIsConnected(false)

        if (eventSourceRef.current) {
          eventSourceRef.current.close()
          eventSourceRef.current = null
        }

        if (reconnectAttemptsRef.current < MAX_RECONNECT_ATTEMPTS) {
          const delay = RECONNECT_DELAYS[reconnectAttemptsRef.current]
          console.log(`Reconnecting in ${delay}ms (attempt ${reconnectAttemptsRef.current + 1}/${MAX_RECONNECT_ATTEMPTS})`)
          setConnectionStatus('disconnected')

          reconnectTimeoutRef.current = setTimeout(() => {
            reconnectAttemptsRef.current += 1
            connect()
          }, delay)
        } else {
          console.error('Max reconnection attempts reached')
          setConnectionStatus('error')
          setError('Connection lost. Please refresh the page.')
          onError?.(new Error('SSE connection failed after maximum retry attempts'))
        }
      }
    } catch (err) {
      console.error('Failed to create EventSource:', err)
      setConnectionStatus('error')
      setError('Failed to establish connection')
      if (err instanceof Error) onError?.(err)
    }
  }

  const disconnect = () => {
    if (reconnectTimeoutRef.current) {
      clearTimeout(reconnectTimeoutRef.current)
      reconnectTimeoutRef.current = null
    }
    if (eventSourceRef.current) {
      eventSourceRef.current.close()
      eventSourceRef.current = null
    }
    setIsConnected(false)
    setConnectionStatus('disconnected')
  }

  useEffect(() => {
    connect()
    return () => { disconnect() }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sessionId])

  return {
    isConnected,
    disconnect,
    reconnect: () => {
      isCompletedRef.current = false
      processedSeqRef.current = new Set()
      disconnect()
      reconnectAttemptsRef.current = 0
      connect()
    },
  }
}
