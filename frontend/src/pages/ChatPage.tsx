import { useState, useRef, useEffect } from 'react'
import { v4 as uuidv4 } from 'uuid'
import { BookOpen, ArrowUpRight } from 'lucide-react'
import AppLayout from '@/components/layout/AppLayout'
import ChatMessage from '@/components/chat/ChatMessage'
import ChatInput from '@/components/chat/ChatInput'
import { useChat } from '@/hooks/useChat'
import { getSessionMessages } from '@/api/sessions'

const STARTER_QUESTIONS = [
  'How do I rotate a GitLab personal access token?',
  'What happens when a private Free namespace exceeds 5 users?',
  'Why does Git fail with HTTP Basic Access denied when 2FA is enabled?',
  'What file formats are supported for document upload?',
]

export default function ChatPage() {
  const [sessionId, setSessionId] = useState(() => uuidv4())
  const [webSearchEnabled, setWebSearchEnabled] = useState(false)
  const { messages, setMessages, isStreaming, sendMessage, stopGeneration, clearMessages } = useChat(sessionId)
  const bottomRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  const handleNewChat = () => {
    setSessionId(uuidv4())
    clearMessages()
  }

  const handleSelectSession = async (id: string) => {
    setSessionId(id)
    try {
      const msgs = await getSessionMessages(id)
      setMessages(msgs)
    } catch (err) {
      console.error('Failed to load session', err)
      clearMessages()
    }
  }

  return (
    <AppLayout
      onNewChat={handleNewChat}
      activeSessionId={sessionId}
      onSelectSession={handleSelectSession}
    >
      {/* Messages workspace */}
      <div className="flex-1 overflow-y-auto px-4 sm:px-6 md:px-10">
        <div className="max-w-3xl mx-auto h-full">
          {messages.length === 0 ? (
            <div className="flex flex-col items-start justify-center min-h-full py-12">
              <div className="w-10 h-10 rounded-xl bg-blue-50 border border-blue-200 text-blue-600 flex items-center justify-center mb-4">
                <BookOpen size={19} />
              </div>
              <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
                Ask the documentation
              </h1>
              <p className="text-sm text-slate-600 mt-1.5 max-w-lg leading-relaxed">
                Search indexed GitLab product guides and support docs. Answers include exact source citations and flag missing documentation honestly.
              </p>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 w-full mt-7">
                {STARTER_QUESTIONS.map((question) => (
                  <button
                    key={question}
                    type="button"
                    onClick={() => sendMessage(question, webSearchEnabled)}
                    className="group text-left px-3.5 py-3 rounded-xl border border-slate-200 bg-white hover:bg-slate-50 hover:border-slate-300 transition-colors duration-150 cursor-pointer flex items-start justify-between gap-2"
                  >
                    <span className="text-[13px] text-slate-700 group-hover:text-slate-900 leading-snug">
                      {question}
                    </span>
                    <ArrowUpRight
                      size={14}
                      className="text-slate-400 group-hover:text-blue-600 shrink-0 mt-0.5 transition-colors"
                    />
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <div className="py-6 divide-y divide-slate-100">
              {messages.map((msg, i) => (
                <ChatMessage
                  key={i}
                  message={msg}
                  previousQuery={i > 0 && messages[i - 1]?.role === 'user' ? messages[i - 1].content : ''}
                />
              ))}
              <div ref={bottomRef} />
            </div>
          )}
        </div>
      </div>

      {/* Composer */}
      <div className="px-4 sm:px-6 md:px-10 pb-4 pt-2 bg-white border-t border-slate-100">
        <div className="max-w-3xl mx-auto">
          <ChatInput
            onSend={sendMessage}
            onStop={stopGeneration}
            isStreaming={isStreaming}
            webSearchEnabled={webSearchEnabled}
            onToggleWebSearch={setWebSearchEnabled}
          />
        </div>
      </div>
    </AppLayout>
  )
}
