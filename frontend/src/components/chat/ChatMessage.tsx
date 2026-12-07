import { useState } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { User, Bot, Zap, ShieldCheck, ShieldAlert, Cpu, Clock, FileText, ChevronDown, ChevronUp } from 'lucide-react'
import { cn } from '@/lib/utils'
import type { ChatMessage as ChatMessageType } from '@/types/chat'
import TypingIndicator from './TypingIndicator'
import FeedbackButtons from './FeedbackButtons'

interface Props {
  message: ChatMessageType
  previousQuery?: string
}

function formatLatency(ms?: number): string | null {
  if (ms === undefined || ms === null) return null
  if (ms < 1000) return `${Math.round(ms)} ms`
  return `${(ms / 1000).toFixed(2)} s`
}

export default function ChatMessage({ message, previousQuery = '' }: Props) {
  const isUser = message.role === 'user'
  const [showSources, setShowSources] = useState(false)

  const latencyLabel = formatLatency(message.latency_ms)
  const hasSources = Boolean(message.sources && message.sources.length > 0)

  const renderRouteBadge = () => {
    if (message.cached || message.route === 'semantic_cache') {
      const ceLabel =
        message.cross_encoder_score !== undefined && message.cross_encoder_score !== null
          ? ` • CE ${message.cross_encoder_score.toFixed(2)}`
          : ''
      return (
        <span className="inline-flex items-center gap-1 text-xs px-2 py-0.5 rounded-full bg-yellow-400/20 text-yellow-300 border border-yellow-400/40">
          <Zap size={11} />
          Semantic Cache Hit (Tier B{ceLabel})
        </span>
      )
    }

    if (message.route === 'guardrail_refusal') {
      return (
        <span className="inline-flex items-center gap-1 text-xs px-2 py-0.5 rounded-full bg-red-500/15 text-red-300 border border-red-500/30">
          <ShieldAlert size={11} />
          Guardrail • Safe Refusal (Zero Citations)
        </span>
      )
    }

    if (message.route === 'langgraph_optimistic') {
      return (
        <span className="inline-flex items-center gap-1 text-xs px-2 py-0.5 rounded-full bg-amber-400/15 text-amber-300 border border-amber-400/30">
          <Cpu size={11} />
          LangGraph • Optimistic Fast-Path
        </span>
      )
    }

    if (message.route === 'langgraph_verified') {
      const retryLabel = message.retries && message.retries > 1 ? ` • Retry #${message.retries}` : ''
      return (
        <span className="inline-flex items-center gap-1 text-xs px-2 py-0.5 rounded-full bg-zinc-800 text-yellow-300 border border-yellow-400/30">
          <ShieldCheck size={11} />
          LangGraph • Judge Verified{retryLabel}
        </span>
      )
    }

    return null
  }

  const showTelemetry =
    !isUser &&
    !message.isStreaming &&
    Boolean(message.content) &&
    (Boolean(message.route) ||
      message.cached ||
      (message.confidence !== undefined && message.confidence > 0) ||
      Boolean(latencyLabel) ||
      hasSources)

  return (
    <div className={cn('flex gap-3 py-4', isUser ? 'flex-row-reverse' : 'flex-row')}>
      <div className={cn(
        'flex-shrink-0 w-8 h-8 rounded-full flex items-center justify-center',
        isUser ? 'bg-yellow-400 text-zinc-950' : 'bg-zinc-900 text-yellow-400 border border-zinc-700'
      )}>
        {isUser ? <User size={16} /> : <Bot size={16} />}
      </div>

      <div className={cn(
        'max-w-[78%] rounded-2xl px-4 py-3',
        isUser
          ? 'bg-yellow-400/10 border border-yellow-400/30 text-zinc-100'
          : 'glass-card text-zinc-200'
      )}>
        {message.isStreaming && !message.content ? (
          <TypingIndicator />
        ) : (
          <div className="prose prose-invert prose-sm max-w-none prose-p:my-1 prose-headings:text-zinc-100 prose-code:text-yellow-300 prose-code:bg-zinc-900 prose-code:px-1 prose-code:rounded">
            <ReactMarkdown remarkPlugins={[remarkGfm]}>
              {message.content}
            </ReactMarkdown>
          </div>
        )}

        {showTelemetry && (
          <div className="mt-2.5 pt-2 border-t border-zinc-800 space-y-2">
            <div className="flex flex-wrap items-center gap-1.5">
              {renderRouteBadge()}

              {message.confidence !== undefined && message.confidence > 0 && (
                <span className={cn(
                  'text-xs px-2 py-0.5 rounded-full border',
                  message.confidence >= 0.8
                    ? 'bg-green-500/15 text-green-300 border-green-500/25'
                    : message.confidence >= 0.5
                      ? 'bg-yellow-400/15 text-yellow-300 border-yellow-400/25'
                      : 'bg-red-500/15 text-red-300 border-red-500/25'
                )}>
                  Confidence: {(message.confidence * 100).toFixed(0)}%
                </span>
              )}

              {latencyLabel && (
                <span className="inline-flex items-center gap-1 text-xs px-2 py-0.5 rounded-full bg-zinc-900 text-zinc-300 border border-zinc-700">
                  <Clock size={11} />
                  {latencyLabel}
                </span>
              )}

              {hasSources && (
                <button
                  type="button"
                  onClick={() => setShowSources((prev) => !prev)}
                  className="inline-flex items-center gap-1 text-xs px-2 py-0.5 rounded-full bg-zinc-900 text-yellow-300 border border-zinc-700 hover:border-yellow-400/50 transition-colors"
                >
                  <FileText size={11} />
                  {message.sources!.length} {message.sources!.length === 1 ? 'Source' : 'Sources'}
                  {showSources ? <ChevronUp size={11} /> : <ChevronDown size={11} />}
                </button>
              )}
            </div>

            {showSources && hasSources && (
              <div className="space-y-1.5 pt-1">
                {message.sources!.map((src, idx) => (
                  <div
                    key={idx}
                    className="rounded-lg bg-zinc-950 border border-zinc-800 px-2.5 py-2 text-xs text-zinc-400"
                  >
                    <div className="font-mono text-[11px] text-yellow-300 mb-0.5">
                      [{src.doc_id || src.source}]
                    </div>
                    <div className="line-clamp-2 text-zinc-400">{src.snippet}</div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {!isUser && !message.isStreaming && message.content && (
          <div className="mt-2 flex items-center gap-3">
            <FeedbackButtons query={previousQuery} answer={message.content} />
          </div>
        )}
      </div>
    </div>
  )
}
