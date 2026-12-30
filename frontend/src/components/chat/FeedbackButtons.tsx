import { useState } from 'react'
import { ThumbsUp, ThumbsDown, Check } from 'lucide-react'
import apiClient from '@/api/client'

interface Props {
  query: string
  answer: string
}

export default function FeedbackButtons({ query, answer }: Props) {
  const [submitted, setSubmitted] = useState<'positive' | 'negative' | null>(null)

  const handleFeedback = async (isPositive: boolean) => {
    try {
      await apiClient.post('/chat/feedback', {
        query,
        answer: answer.slice(0, 500),
        is_positive: isPositive,
      })
      setSubmitted(isPositive ? 'positive' : 'negative')
    } catch (err) {
      console.error('Feedback submission failed:', err)
    }
  }

  if (submitted) {
    return (
      <span className="inline-flex items-center gap-1 text-xs text-slate-500">
        <Check size={12} className="text-emerald-600" />
        {submitted === 'positive' ? 'Marked helpful' : 'Feedback saved'}
      </span>
    )
  }

  return (
    <div className="flex items-center gap-1">
      <button
        type="button"
        onClick={() => handleFeedback(true)}
        className="p-1 rounded hover:bg-slate-100 text-slate-400 hover:text-emerald-600 transition-colors cursor-pointer"
        title="Helpful"
        aria-label="Mark response helpful"
      >
        <ThumbsUp size={13} />
      </button>
      <button
        type="button"
        onClick={() => handleFeedback(false)}
        className="p-1 rounded hover:bg-slate-100 text-slate-400 hover:text-red-600 transition-colors cursor-pointer"
        title="Not helpful"
        aria-label="Mark response not helpful"
      >
        <ThumbsDown size={13} />
      </button>
    </div>
  )
}
