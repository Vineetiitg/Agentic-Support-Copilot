import { useState, type ReactNode } from 'react'
import { MessageSquare, ShieldCheck, LogOut, Plus, BookOpen, Menu, X } from 'lucide-react'
import { useNavigate, useLocation } from 'react-router-dom'
import { Button } from '@/components/ui/button'
import { useAuthStore } from '@/stores/authStore'
import SessionList from '@/components/sidebar/SessionList'
import { cn } from '@/lib/utils'

interface AppLayoutProps {
  children: ReactNode
  onNewChat?: () => void
  activeSessionId?: string
  onSelectSession?: (id: string, messages: unknown[]) => void
}

export default function AppLayout({ children, onNewChat, activeSessionId, onSelectSession }: AppLayoutProps) {
  const { user, logout, isAuthenticated } = useAuthStore()
  const navigate = useNavigate()
  const location = useLocation()
  const [mobileOpen, setMobileOpen] = useState(false)

  const handleLogout = () => {
    logout()
    navigate('/login')
  }

  const handleSelect = (id: string, messages: unknown[]) => {
    onSelectSession?.(id, messages)
    setMobileOpen(false)
  }

  const sidebarContent = (
    <div className="w-64 h-full bg-slate-50 border-r border-slate-200 flex flex-col">
      {/* Brand header */}
      <div className="px-4 py-3.5 border-b border-slate-200 flex items-center justify-between">
        <button
          type="button"
          onClick={() => {
            navigate('/')
            setMobileOpen(false)
          }}
          className="flex items-center gap-2.5 text-left cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-600/30 rounded-md"
        >
          <span className="w-7 h-7 rounded-lg bg-blue-600 text-white flex items-center justify-center shrink-0">
            <BookOpen size={15} />
          </span>
          <span className="text-sm font-semibold tracking-tight text-slate-900">
            Support Copilot
          </span>
        </button>
        <button
          type="button"
          onClick={() => setMobileOpen(false)}
          className="md:hidden p-1 rounded-md text-slate-500 hover:text-slate-800 hover:bg-slate-200/70"
          aria-label="Close navigation"
        >
          <X size={16} />
        </button>
      </div>

      {/* New chat */}
      {onNewChat && (
        <div className="p-3 pb-2">
          <Button
            variant="outline"
            className="w-full justify-start gap-2 text-slate-800 font-medium"
            onClick={() => {
              onNewChat()
              setMobileOpen(false)
            }}
          >
            <Plus size={15} className="text-slate-500" /> New thread
          </Button>
        </div>
      )}

      {/* Navigation & Recent threads */}
      <nav className="flex-1 px-3 py-2 space-y-0.5 overflow-y-auto">
        <button
          type="button"
          onClick={() => {
            navigate('/')
            setMobileOpen(false)
          }}
          className={cn(
            'w-full flex items-center gap-2.5 px-2.5 py-2 rounded-lg text-sm font-medium transition-colors duration-150 cursor-pointer',
            location.pathname === '/'
              ? 'bg-white text-slate-900 border border-slate-200'
              : 'text-slate-600 hover:bg-slate-200/60 hover:text-slate-900 border border-transparent'
          )}
        >
          <MessageSquare size={15} className={location.pathname === '/' ? 'text-blue-600' : 'text-slate-500'} />
          Docs chat
        </button>

        {user?.role === 'admin' && (
          <button
            type="button"
            onClick={() => {
              navigate('/admin')
              setMobileOpen(false)
            }}
            className={cn(
              'w-full flex items-center gap-2.5 px-2.5 py-2 rounded-lg text-sm font-medium transition-colors duration-150 cursor-pointer',
              location.pathname === '/admin'
                ? 'bg-white text-slate-900 border border-slate-200'
                : 'text-slate-600 hover:bg-slate-200/60 hover:text-slate-900 border border-transparent'
            )}
          >
            <ShieldCheck size={15} className={location.pathname === '/admin' ? 'text-blue-600' : 'text-slate-500'} />
            Admin
          </button>
        )}

        {activeSessionId && onSelectSession && (
          <div className="pt-4 mt-4 border-t border-slate-200">
            <p className="px-2.5 text-xs font-medium text-slate-500 mb-2">Recent threads</p>
            <SessionList activeSessionId={activeSessionId} onSelectSession={handleSelect} />
          </div>
        )}
      </nav>

      {/* Account footer */}
      <div className="p-3 border-t border-slate-200 bg-slate-100">
        {isAuthenticated && user ? (
          <div className="flex items-center justify-between gap-2 px-1">
            <div className="min-w-0">
              <p className="text-sm font-medium text-slate-900 truncate">{user.username}</p>
              <p className="text-xs text-slate-500 capitalize">{user.role}</p>
            </div>
            <Button variant="ghost" size="icon" onClick={handleLogout} title="Sign out" aria-label="Sign out">
              <LogOut size={15} />
            </Button>
          </div>
        ) : (
          <Button variant="outline" className="w-full" onClick={() => navigate('/login')}>
            Sign in
          </Button>
        )}
      </div>
    </div>
  )

  return (
    <div className="flex h-screen bg-slate-50 text-slate-900">
      {/* Desktop rail */}
      <aside className="hidden md:flex shrink-0">{sidebarContent}</aside>

      {/* Mobile slide-over drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-40 flex md:hidden">
          <div
            className="fixed inset-0 bg-slate-900/25"
            onClick={() => setMobileOpen(false)}
          />
          <aside className="relative z-10 h-full">{sidebarContent}</aside>
        </div>
      )}

      {/* Main workspace */}
      <div className="flex-1 flex flex-col min-w-0 overflow-hidden bg-white">
        {/* Mobile header bar */}
        <header className="md:hidden flex items-center justify-between px-4 py-2.5 border-b border-slate-200 bg-white shrink-0">
          <button
            type="button"
            onClick={() => setMobileOpen(true)}
            className="p-1.5 -ml-1.5 rounded-md text-slate-600 hover:text-slate-900 hover:bg-slate-100"
            aria-label="Open menu"
          >
            <Menu size={18} />
          </button>
          <div className="flex items-center gap-2">
            <span className="w-6 h-6 rounded-md bg-blue-600 text-white flex items-center justify-center">
              <BookOpen size={13} />
            </span>
            <span className="text-sm font-semibold text-slate-900">Support Copilot</span>
          </div>
          {onNewChat ? (
            <button
              type="button"
              onClick={onNewChat}
              className="p-1.5 -mr-1.5 rounded-md text-slate-600 hover:text-slate-900 hover:bg-slate-100"
              aria-label="New thread"
            >
              <Plus size={18} />
            </button>
          ) : (
            <span className="w-7" />
          )}
        </header>

        <main className="flex-1 flex flex-col overflow-hidden">{children}</main>
      </div>
    </div>
  )
}
