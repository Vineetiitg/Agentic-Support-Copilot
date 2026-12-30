import { useQuery } from '@tanstack/react-query'
import { Trash2 } from 'lucide-react'
import { listSessions, deleteSession } from '@/api/sessions'
import { useAuthStore } from '@/stores/authStore'
import { Skeleton } from '@/components/ui/skeleton'
import { cn } from '@/lib/utils'

interface Props {
  activeSessionId: string
  onSelectSession: (sessionId: string, messages: unknown[]) => void
}

export default function SessionList({ activeSessionId, onSelectSession }: Props) {
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated)
  const { data: sessions, isLoading, refetch } = useQuery({
    queryKey: ['sessions'],
    queryFn: listSessions,
    enabled: isAuthenticated,
    refetchInterval: 30000,
  })

  const handleDelete = async (e: React.MouseEvent, sessionId: string) => {
    e.stopPropagation()
    try {
      await deleteSession(sessionId)
      refetch()
    } catch (err) {
      console.error('Failed to delete session:', err)
    }
  }

  if (!isAuthenticated) {
    return (
      <p className="text-xs text-slate-500 px-2.5 py-3">
        Sign in to save threads.
      </p>
    )
  }

  if (isLoading) {
    return (
      <div className="space-y-1.5 p-1">
        {[1, 2, 3].map((i) => <Skeleton key={i} className="h-8 w-full" />)}
      </div>
    )
  }

  if (!sessions?.length) {
    return (
      <p className="text-xs text-slate-500 px-2.5 py-3">
        No saved threads yet.
      </p>
    )
  }

  return (
    <div className="space-y-0.5">
      {sessions.slice(0, 15).map((session) => {
        const isActive = session.session_id === activeSessionId
        return (
          <div
            key={session.session_id}
            onClick={() => onSelectSession(session.session_id, [])}
            className={cn(
              'group flex items-center gap-2 px-2.5 py-1.5 rounded-lg cursor-pointer text-[13px] transition-colors duration-150',
              isActive
                ? 'bg-white text-slate-900 font-medium border border-slate-200'
                : 'text-slate-600 hover:bg-slate-200/60 hover:text-slate-900 border border-transparent'
            )}
          >
            <span
              className={cn(
                'w-1.5 h-1.5 rounded-full shrink-0',
                isActive ? 'bg-blue-600' : 'bg-slate-300'
              )}
            />
            <span className="flex-1 truncate">
              {session.last_preview || `Thread ${session.session_id.slice(0, 8)}`}
            </span>
            <button
              type="button"
              onClick={(e) => handleDelete(e, session.session_id)}
              className="opacity-0 group-hover:opacity-100 focus-visible:opacity-100 p-1 rounded text-slate-400 hover:text-red-600 transition-opacity cursor-pointer"
              title="Delete thread"
              aria-label="Delete thread"
            >
              <Trash2 size={12} />
            </button>
          </div>
        )
      })}
    </div>
  )
}
