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
        <span className="inline-flex items-center gap-1 text-xs px-2 py-0.5 rounded-full bg-amber-500/15 text-amber-300 border border-amber-500/25">
          <Zap size={11} />
          Semantic Cache Hit (Tier B{ceLabel})
        </span>
      )
    }

    if (message.route === 'guardrail_refusal') {
      return (
        <span className="inline-flex items-center gap-1 text-xs px-2 py-0.5 rounded-full bg-rose-500/15 text-rose-300 border border-rose-500/25">
          <ShieldAlert size={11} />
          Guardrail • Safe Refusal (Zero Citations)
        </span>
      )
    }

    if (message.route === 'langgraph_optimistic') {
      return (
        <span className="inline-flex items-center gap-1 text-xs px-2 py-0.5 rounded-full bg-cyan-500/15 text-cyan-300 border border-cyan-500/25">
          <Cpu size={11} />
          LangGraph • Optimistic Fast-Path
        </span>
      )
    }

    if (message.route === 'langgraph_verified') {
      const retryLabel = message.retries && message.retries > 1 ? ` • Retry #${message.retries}` : ''
      return (
        <span className="inline-flex items-center gap-1 text-xs px-2 py-0.5 rounded-full bg-purple-500/15 text-purple-300 border border-purple-500/25">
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
        isUser ? 'bg-blue-500/20 text-blue-400' : 'bg-purple-500/20 text-purple-400'
      )}>
        {isUser ? <User size={16} /> : <Bot size={16} />}
      </div>

      <div className={cn(
        'max-w-[78%] rounded-2xl px-4 py-3',
        isUser
          ? 'bg-blue-600/20 border border-blue-500/20 text-slate-200'
          : 'glass-card text-slate-300'
      )}>
        {message.isStreaming && !message.content ? (
          <TypingIndicator />
        ) : (
          <div className="prose prose-invert prose-sm max-w-none prose-p:my-1 prose-headings:text-slate-200 prose-code:text-purple-300 prose-code:bg-white/5 prose-code:px-1 prose-code:rounded">
            <ReactMarkdown remarkPlugins={[remarkGfm]}>
              {message.content}
            </ReactMarkdown>
          </div>
        )}

        {showTelemetry && (
          <div className="mt-2.5 pt-2 border-t border-white/10 space-y-2">
            <div className="flex flex-wrap items-center gap-1.5">
              {renderRouteBadge()}

              {message.confidence !== undefined && message.confidence > 0 && (
                <span className={cn(
                  'text-xs px-2 py-0.5 rounded-full border',
                  message.confidence >= 0.8
                    ? 'bg-green-500/15 text-green-300 border-green-500/25'
                    : message.confidence >= 0.5
                      ? 'bg-yellow-500/15 text-yellow-300 border-yellow-500/25'
                      : 'bg-red-500/15 text-red-300 border-red-500/25'
                )}>
                  Confidence: {(message.confidence * 100).toFixed(0)}%
                </span>
              )}

              {latencyLabel && (
                <span className="inline-flex items-center gap-1 text-xs px-2 py-0.5 rounded-full bg-slate-500/15 text-slate-300 border border-white/10">
                  <Clock size={11} />
                  {latencyLabel}
                </span>
              )}

              {hasSources && (
                <button
                  type="button"
                  onClick={() => setShowSources((prev) => !prev)}
                  className="inline-flex items-center gap-1 text-xs px-2 py-0.5 rounded-full bg-blue-500/15 text-blue-300 border border-blue-500/25 hover:bg-blue-500/25 transition-colors"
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
                    className="rounded-lg bg-black/25 border border-white/10 px-2.5 py-2 text-xs text-slate-400"
                  >
                    <div className="font-mono text-[11px] text-blue-300 mb-0.5">
                      [{src.doc_id || src.source}]
                    </div>
                    <div className="line-clamp-2 text-slate-400">{src.snippet}</div>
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
