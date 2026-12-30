import { useState, useCallback, useRef } from 'react'
import type { ChatMessage } from '@/types/chat'
import { useAuthStore } from '@/stores/authStore'

const API_BASE = import.meta.env.VITE_API_BASE || 'http://localhost:8000'

export function useChat(sessionId: string) {
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [isStreaming, setIsStreaming] = useState(false)
  const abortRef = useRef<AbortController | null>(null)
  const token = useAuthStore((s) => s.token)

  const sendMessage = useCallback(async (query: string, enableWebSearch?: boolean) => {
    const userMsg: ChatMessage = { role: 'user', content: query }
    setMessages((prev) => [...prev, userMsg])

    const assistantMsg: ChatMessage = { role: 'assistant', content: '', isStreaming: true }
    setMessages((prev) => [...prev, assistantMsg])

    setIsStreaming(true)
    abortRef.current = new AbortController()

    try {
      const response = await fetch(`${API_BASE}/chat/stream`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-Include-Meta': '1',
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        body: JSON.stringify({
          query,
          session_id: sessionId,
          enable_web_search: enableWebSearch ?? false,
        }),
        signal: abortRef.current.signal,
      })

      if (response.status === 401) {
        useAuthStore.getState().logout()
        window.location.href = '/login'
        return
      }

      if (!response.ok) {
        throw new Error(`Server error: ${response.status}`)
      }

      const reader = response.body?.getReader()
      const decoder = new TextDecoder()
      let fullText = ''
      const META_MARKER = '\n__COPILOT_META__'
      const RESET_MARKER = '\n__COPILOT_RESET__'
      let parsedMeta: Partial<ChatMessage> = {}

      const trimPartialMarker = (text: string, markers: string[]): string => {
        for (const marker of markers) {
          for (let len = marker.length - 1; len > 0; len--) {
            if (text.endsWith(marker.slice(0, len))) {
              return text.slice(0, -len)
            }
          }
        }
        return text
      }

      if (reader) {
        while (true) {
          const { done, value } = await reader.read()
          if (done) break
          const chunk = decoder.decode(value, { stream: true })
          fullText += chunk

          const resetIdx = fullText.lastIndexOf(RESET_MARKER)
          if (resetIdx >= 0) {
            fullText = fullText.slice(resetIdx + RESET_MARKER.length)
          }

          const metaIdx = fullText.indexOf(META_MARKER)
          let visibleText = metaIdx >= 0 ? fullText.slice(0, metaIdx) : fullText
          if (metaIdx < 0) {
            visibleText = trimPartialMarker(visibleText, [META_MARKER, RESET_MARKER])
          }

          setMessages((prev) => {
            const updated = [...prev]
            const last = updated[updated.length - 1]
            if (last.role === 'assistant') {
              updated[updated.length - 1] = { ...last, content: visibleText }
            }
            return updated
          })
        }
      }

      const finalResetIdx = fullText.lastIndexOf(RESET_MARKER)
      if (finalResetIdx >= 0) {
        fullText = fullText.slice(finalResetIdx + RESET_MARKER.length)
      }

      const metaIdx = fullText.indexOf(META_MARKER)
      let finalContent = fullText
      if (metaIdx >= 0) {
        finalContent = fullText.slice(0, metaIdx)
        const rawMeta = fullText.slice(metaIdx + META_MARKER.length).trim()
        try {
          parsedMeta = JSON.parse(rawMeta)
        } catch {
          // Ignore malformed trailer
        }
      }

      setMessages((prev) => {
        const updated = [...prev]
        const last = updated[updated.length - 1]
        if (last.role === 'assistant') {
          updated[updated.length - 1] = {
            ...last,
            content: finalContent,
            ...parsedMeta,
            isStreaming: false,
          }
        }
        return updated
      })
    } catch (err: unknown) {
      const errName = (err as { name?: string })?.name
      const errMessage = err instanceof Error ? err.message : 'Request failed'
      if (errName === 'AbortError') {
        setMessages((prev) => {
          const updated = [...prev]
          const last = updated[updated.length - 1]
          if (last.role === 'assistant') {
            updated[updated.length - 1] = {
              ...last,
              content: (last.content ? last.content + '\n\n' : '') + '*Generation stopped.*',
              isStreaming: false,
            }
          }
          return updated
        })
      } else {
        setMessages((prev) => {
          const updated = [...prev]
          const last = updated[updated.length - 1]
          if (last.role === 'assistant') {
            updated[updated.length - 1] = {
              ...last,
              content: `Error: ${errMessage}`,
              isStreaming: false,
            }
          }
          return updated
        })
      }
    } finally {
      setIsStreaming(false)
      abortRef.current = null
    }
  }, [sessionId, token])

  const stopGeneration = useCallback(() => {
    abortRef.current?.abort()
  }, [])

  const clearMessages = useCallback(() => {
    setMessages([])
  }, [])

  return { messages, setMessages, isStreaming, sendMessage, stopGeneration, clearMessages }
}
