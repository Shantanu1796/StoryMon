import { useEffect, useRef, useState } from 'react'

const EVENT_TYPES = [
  'run.started',
  'agent.started',
  'agent.thought',
  'plan.updated',
  'tool.started',
  'tool.finished',
  'page.generating',
  'page.ready',
  'run.fallback',
  'storybook.completed',
  'run.failed',
  'stream.end',
]

const TERMINAL = new Set(['storybook.completed', 'run.failed', 'stream.end'])

export function useStorybookEvents(url, onEvent) {
  const [events, setEvents] = useState([])
  const [state, setState] = useState('idle')
  const onEventRef = useRef(onEvent)
  onEventRef.current = onEvent

  useEffect(() => {
    if (!url) return undefined
    const source = new EventSource(url)
    setState('streaming')

    const handle = (message) => {
      let payload = {}
      try {
        payload = JSON.parse(message.data)
      } catch {
        payload = {}
      }
      const entry = {
        seq: payload.seq ?? Date.now(),
        type: message.type || payload.type || 'message',
        title: payload.title || '',
        agent: payload.agent || null,
        payload: payload.payload || {},
        created_at: payload.created_at || null,
      }
      setEvents((current) => {
        if (current.some((item) => item.seq === entry.seq && item.type === entry.type)) {
          return current
        }
        return [...current, entry]
      })
      if (TERMINAL.has(entry.type)) {
        setState(entry.type === 'run.failed' ? 'failed' : 'done')
        if (entry.type !== 'stream.end') source.close()
      }
      onEventRef.current?.(entry)
    }

    EVENT_TYPES.forEach((type) => source.addEventListener(type, handle))
    source.onmessage = handle
    source.onerror = () => {
      setState((current) => (current === 'done' ? current : 'error'))
      source.close()
    }
    return () => source.close()
  }, [url])

  return { events, state }
}
