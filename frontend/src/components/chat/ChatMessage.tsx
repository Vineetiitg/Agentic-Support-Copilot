import { useState } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { BookOpen, FileText, ChevronDown, ChevronUp } from 'lucide-react'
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

  if (isUser) {
    return (
      <div className="flex justify-end py-4">
        <div className="max-w-[82%] sm:max-w-[72%] rounded-2xl bg-slate-100 border border-slate-200 px-4 py-2.5 text-sm text-slate-900 leading-relaxed">
          {message.content}
        </div>
      </div>
    )
  }

  const getRouteLabel = () => {
    if (message.cached || message.route === 'semantic_cache') {
      return {
        text: 'Cached',
        tone: 'bg-blue-50 text-blue-700 border-blue-200',
      }
    }
    if (message.route === 'guardrail_refusal') {
      return {
        text: 'No matching docs',
        tone: 'bg-amber-50 text-amber-800 border-amber-200',
      }
    }
    if (message.route === 'langgraph_optimistic') {
      return {
        text: 'Fast match',
        tone: 'bg-slate-100 text-slate-700 border-slate-200',
      }
    }
    if (message.route === 'langgraph_verified') {
      const retryText = message.retries && message.retries > 1 ? ` (retry ${message.retries})` : ''
      return {
        text: `Verified${retryText}`,
        tone: 'bg-emerald-50 text-emerald-700 border-emerald-200',
      }
    }
    return null
  }

  const routeMeta = getRouteLabel()
  const showFooter =
    !message.isStreaming &&
    Boolean(message.content) &&
    (Boolean(routeMeta) ||
      (message.confidence !== undefined && message.confidence > 0) ||
      Boolean(latencyLabel) ||
      hasSources)

  return (
    <div className="py-5">
      <div className="flex items-center gap-1.5 mb-2">
        <BookOpen size={13} className="text-blue-600" />
        <span className="text-xs font-medium text-slate-500">Docs Assistant</span>
      </div>

      {message.isStreaming && !message.content ? (
        <TypingIndicator />
      ) : (
        <div className="prose prose-slate prose-sm max-w-[70ch] prose-p:my-2 prose-p:text-slate-800 prose-p:leading-relaxed prose-headings:text-slate-900 prose-headings:font-semibold prose-li:text-slate-800 prose-a:text-blue-600 hover:prose-a:text-blue-700 prose-code:font-mono prose-code:text-[12.5px] prose-code:text-blue-700 prose-code:bg-slate-100 prose-code:px-1 prose-code:py-0.5 prose-code:rounded prose-code:before:content-none prose-code:after:content-none prose-pre:bg-slate-900 prose-pre:text-slate-100">
          <ReactMarkdown remarkPlugins={[remarkGfm]}>
            {message.content}
          </ReactMarkdown>
        </div>
      )}

      {!message.isStreaming && message.content && (
        <div className="mt-3 max-w-[70ch]">
          <div className="flex flex-wrap items-center justify-between gap-2 pt-2.5 border-t border-slate-100">
            <div className="flex flex-wrap items-center gap-2 text-xs text-slate-500 tabular-nums">
              {showFooter && routeMeta && (
                <span className={cn('px-2 py-0.5 rounded-md border text-[11px] font-medium', routeMeta.tone)}>
                  {routeMeta.text}
                </span>
              )}

              {message.confidence !== undefined && message.confidence > 0 && (
                <span className="font-mono text-[11px] text-slate-500">
                  {(message.confidence * 100).toFixed(0)}% grounded
                </span>
              )}

              {latencyLabel && (
                <span className="font-mono text-[11px] text-slate-500">
                  {latencyLabel}
                </span>
              )}

              {hasSources && (
                <button
                  type="button"
                  onClick={() => setShowSources((prev) => !prev)}
                  className="inline-flex items-center gap-1 text-xs font-medium text-blue-600 hover:text-blue-700 cursor-pointer"
                >
                  <FileText size={12} />
                  {message.sources!.length} {message.sources!.length === 1 ? 'source' : 'sources'}
                  {showSources ? <ChevronUp size={12} /> : <ChevronDown size={12} />}
                </button>
              )}
            </div>

            <FeedbackButtons query={previousQuery} answer={message.content} />
          </div>

          {showSources && hasSources && (
            <div className="mt-2.5 space-y-1.5">
              {message.sources!.map((src, idx) => (
                <div
                  key={idx}
                  className="rounded-lg bg-slate-50 border border-slate-200 px-3 py-2 text-xs"
                >
                  <div className="font-mono text-[11px] font-medium text-slate-900 mb-0.5">
                    {src.doc_id || src.source}
                  </div>
                  <div className="line-clamp-2 text-slate-600 leading-snug">{src.snippet}</div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  )
}
