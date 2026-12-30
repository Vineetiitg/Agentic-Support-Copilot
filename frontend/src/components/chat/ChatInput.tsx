import { useState, useRef, useEffect } from 'react'
import { ArrowUp, Square, Globe, Lock } from 'lucide-react'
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

export default function ChatInput({
  onSend,
  onStop,
  isStreaming,
  disabled,
  webSearchEnabled: controlledWebSearch,
  onToggleWebSearch,
}: Props) {
  const [input, setInput] = useState('')
  const [localWebSearch, setLocalWebSearch] = useState(false)
  const textareaRef = useRef<HTMLTextAreaElement>(null)

  const webSearch = controlledWebSearch !== undefined ? controlledWebSearch : localWebSearch

  const toggleSearch = () => {
    const nextVal = !webSearch
    if (controlledWebSearch === undefined) {
      setLocalWebSearch(nextVal)
    }
    onToggleWebSearch?.(nextVal)
  }

  useEffect(() => {
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto'
      textareaRef.current.style.height = Math.min(textareaRef.current.scrollHeight, 160) + 'px'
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
    <div className="rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 focus-within:border-blue-600/60 focus-within:ring-2 focus-within:ring-blue-600/10 transition-colors duration-150">
      <div className="flex items-end gap-2">
        <textarea
          id="chat-question-input"
          name="query"
          ref={textareaRef}
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder="Ask a question about the docs..."
          aria-label="Ask a question about the documentation"
          rows={1}
          disabled={disabled}
          className="flex-1 resize-none bg-transparent text-slate-900 placeholder:text-slate-400 text-sm focus:outline-none min-h-[38px] max-h-[160px] py-1.5 leading-relaxed"
        />
        {isStreaming ? (
          <Button variant="destructive" size="icon" onClick={onStop} title="Stop generation" aria-label="Stop generation">
            <Square size={14} />
          </Button>
        ) : (
          <Button
            size="icon"
            onClick={handleSubmit}
            disabled={!input.trim() || disabled}
            title="Send question"
            aria-label="Send question"
          >
            <ArrowUp size={16} />
          </Button>
        )}
      </div>

      <div className="flex items-center justify-between pt-2 mt-1.5 border-t border-slate-100">
        <div className="flex items-center gap-2.5">
          <button
            type="button"
            onClick={toggleSearch}
            className={cn(
              'inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-medium border transition-colors duration-150 cursor-pointer',
              webSearch
                ? 'bg-blue-50 text-blue-700 border-blue-200 hover:bg-blue-100/70'
                : 'bg-slate-50 text-slate-600 border-slate-200 hover:bg-slate-100 hover:text-slate-800'
            )}
            title={webSearch ? 'Web search fallback is enabled' : 'Strict local docs mode'}
          >
            {webSearch ? <Globe size={12} /> : <Lock size={12} />}
            <span>Web search: {webSearch ? 'On' : 'Off'}</span>
          </button>

          <span className="hidden sm:inline text-xs text-slate-400">
            {webSearch ? 'Falls back to web if docs miss' : 'Local docs only'}
          </span>
        </div>

        <span className="hidden sm:inline text-[11px] text-slate-400">
          Enter to send
        </span>
      </div>
    </div>
  )
}
