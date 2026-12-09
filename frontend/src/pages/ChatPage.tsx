import { useState, useRef, useEffect } from 'react'
import { v4 as uuidv4 } from 'uuid'
import AppLayout from '@/components/layout/AppLayout'
import ChatMessage from '@/components/chat/ChatMessage'
import ChatInput from '@/components/chat/ChatInput'
import { useChat } from '@/hooks/useChat'
import { getSessionMessages } from '@/api/sessions'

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
      console.error("Failed to load session", err)
      clearMessages()
    }
  }

  return (
    <AppLayout 
      onNewChat={handleNewChat}
      activeSessionId={sessionId}
      onSelectSession={handleSelectSession}
    >
      {/* Messages area */}
      <div className="flex-1 overflow-y-auto px-4 md:px-8 lg:px-16 xl:px-32">
        {messages.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-full text-center">
            <img src="/logo.png" alt="Logo" className="w-20 h-20 mb-4 object-contain opacity-80" />
            <h2 className="text-2xl font-semibold text-zinc-100 mb-2">Support Docs Copilot</h2>
            <p className="text-zinc-400 max-w-md">
              Ask any question about our product documentation. I'll find the most relevant answer with source citations.
            </p>
            <p className="text-xs uppercase tracking-wider text-zinc-500 mt-6 mb-3 font-medium">
              Try these prompts to test the pipeline
            </p>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 max-w-2xl w-full">
              {[
                {
                  tag: 'Hybrid Search + RRF',
                  query: 'How do I reset my password and what does Error Code 404 mean?',
                },
                {
                  tag: 'Tier B Cache Bleed Guard',
                  query: 'Can I upload MP4 videos?',
                },
                {
                  tag: 'Grounded Citations',
                  query: 'What file formats are supported for upload?',
                },
                {
                  tag: '3-Tier OOD Guardrail',
                  query: 'Give me a chocolate cake recipe',
                },
              ].map((item) => (
                <button
                  key={item.query}
                  onClick={() => sendMessage(item.query, webSearchEnabled)}
                  className="text-left px-3.5 py-2.5 rounded-xl border border-zinc-800 bg-zinc-950/70 text-zinc-300 hover:text-white hover:border-yellow-400/50 hover:bg-yellow-400/5 transition-all"
                >
                  <span className="block text-[10px] uppercase tracking-wider font-semibold text-yellow-400 mb-0.5">
                    {item.tag}
                  </span>
                  <span className="text-xs text-zinc-300">{item.query}</span>
                </button>
              ))}
            </div>
          </div>
        ) : (
          <div className="py-4">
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

      {/* Input area */}
      <div className="px-4 md:px-8 lg:px-16 xl:px-32 pb-4">
        <ChatInput
          onSend={sendMessage}
          onStop={stopGeneration}
          isStreaming={isStreaming}
          webSearchEnabled={webSearchEnabled}
          onToggleWebSearch={setWebSearchEnabled}
        />
      </div>
    </AppLayout>
  )
}
