import { useState, useRef, useEffect } from 'react'
import { Send, Square, Globe } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'

interface Props {
  onSend: (message: string, enableWebSearch?: boolean) => void
  onStop: () => void
  isStreaming: boolean
  disabled?: boolean
  webSearchEnabled?: boolean
  onToggleWebSearch?: (enabled: boolean) => void
}

export default function ChatInput({ onSend, onStop, isStreaming, disabled, webSearchEnabled: initialWebSearch, onToggleWebSearch }: Props) {
  const [input, setInput] = useState('')
  const [webSearch, setWebSearch] = useState(initialWebSearch ?? false)
  const textareaRef = useRef<HTMLTextAreaElement>(null)

  useEffect(() => {
    if (initialWebSearch !== undefined) {
      setWebSearch(initialWebSearch)
    }
  }, [initialWebSearch])

  const toggleSearch = () => {
    const nextVal = !webSearch
    setWebSearch(nextVal)
    onToggleWebSearch?.(nextVal)
  }

  useEffect(() => {
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto'
      textareaRef.current.style.height = Math.min(textareaRef.current.scrollHeight, 150) + 'px'
    }
  }, [input])

  const handleSubmit = () => {
    const trimmed = input.trim()
    if (!trimmed || isStreaming) return
    onSend(trimmed, webSearch)
    setInput('')
  }

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSubmit()
    }
  }

  return (
    <div className="glass-card p-3">
      {/* Control bar with Web Search toggle */}
      <div className="flex items-center justify-between pb-2 mb-2 border-b border-zinc-800">
        <button
          type="button"
          onClick={toggleSearch}
          className={cn(
            "flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-medium transition-all duration-200 cursor-pointer",
            webSearch
              ? "bg-yellow-400/15 text-yellow-300 border border-yellow-400/40"
              : "bg-zinc-900 text-zinc-400 hover:text-zinc-200 border border-zinc-800 hover:bg-zinc-800"
          )}
          title={webSearch ? "Web Search Fallback is ON (Tavily)" : "Web Search Fallback is OFF (Local Docs Only)"}
        >
          <Globe size={13} className={webSearch ? "text-yellow-400 animate-pulse" : "text-zinc-500"} />
          <span>Web Search: <strong className={webSearch ? "text-yellow-300" : "text-zinc-400"}>{webSearch ? "ON" : "OFF"}</strong></span>
        </button>

        <span className="text-[11px] text-zinc-500">
          {webSearch ? "🌐 Searches web if docs insufficient" : "🔒 Strict local documentation only"}
        </span>
      </div>

      <div className="flex items-end gap-2">
        <textarea
          ref={textareaRef}
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder="Ask a support question..."
          rows={1}
          disabled={disabled}
          className="flex-1 resize-none bg-transparent text-zinc-100 placeholder:text-zinc-500 text-sm focus:outline-none min-h-[40px] max-h-[150px] py-2"
        />
        {isStreaming ? (
          <Button variant="destructive" size="icon" onClick={onStop} title="Stop generation">
            <Square size={16} />
          </Button>
        ) : (
          <Button size="icon" onClick={handleSubmit} disabled={!input.trim() || disabled} title="Send message">
            <Send size={16} />
          </Button>
        )}
      </div>
      <p className="text-[10px] text-zinc-600 mt-1.5 text-right">Shift+Enter for new line</p>
    </div>
  )
}
