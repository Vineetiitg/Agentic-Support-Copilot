import { type ReactNode } from 'react'
import { MessageSquare, Shield, LogOut, Plus } from 'lucide-react'
import { useNavigate, useLocation } from 'react-router-dom'
import { Button } from '@/components/ui/button'
import { useAuthStore } from '@/stores/authStore'
import SessionList from '@/components/sidebar/SessionList'

export default function AppLayout({ children, onNewChat, activeSessionId, onSelectSession }: { children: ReactNode; onNewChat?: () => void; activeSessionId?: string; onSelectSession?: (id: string, messages: any[]) => void }) {
  const { user, logout, isAuthenticated } = useAuthStore()
  const navigate = useNavigate()
  const location = useLocation()

  const handleLogout = () => {
    logout()
    navigate('/login')
  }

  return (
    <div className="flex h-screen">
      {/* Sidebar */}
      <aside className="w-64 flex-shrink-0 bg-zinc-950 border-r border-zinc-800 flex flex-col">
        {/* Logo */}
        <div className="p-4 border-b border-zinc-800">
          <div className="flex items-center gap-2">
            <img src="/logo.png" alt="Logo" className="w-6 h-6 object-contain" />
            <h1 className="text-lg font-bold tracking-tight text-white">
              Support <span className="text-yellow-400">Copilot</span>
            </h1>
          </div>
        </div>

        {/* New chat button */}
        <div className="p-3">
          <Button variant="outline" className="w-full justify-start gap-2" onClick={onNewChat}>
            <Plus size={16} /> New Chat
          </Button>
        </div>

        {/* Navigation */}
        <nav className="flex-1 p-3 space-y-1 overflow-y-auto">
          <Button
            variant={location.pathname === '/' ? 'default' : 'ghost'}
            className="w-full justify-start gap-2"
            onClick={() => navigate('/')}
          >
            <MessageSquare size={16} /> Chat
          </Button>
          {user?.role === 'admin' && (
            <Button
              variant={location.pathname === '/admin' ? 'default' : 'ghost'}
              className="w-full justify-start gap-2"
              onClick={() => navigate('/admin')}
            >
              <Shield size={16} /> Admin
            </Button>
          )}

          {activeSessionId && onSelectSession && (
            <div className="pt-4 mt-4 border-t border-zinc-800">
              <p className="px-2 text-xs font-semibold text-zinc-500 mb-2 uppercase tracking-wider">Recent Chats</p>
              <SessionList activeSessionId={activeSessionId} onSelectSession={onSelectSession} />
            </div>
          )}
        </nav>

        {/* User section */}
        <div className="p-3 border-t border-zinc-800">
          {isAuthenticated && user ? (
            <div className="flex items-center justify-between">
              <div>
                <p className="text-sm font-medium text-zinc-200">{user.username}</p>
                <p className="text-xs text-yellow-400/80 capitalize">{user.role}</p>
              </div>
              <Button variant="ghost" size="icon" onClick={handleLogout} title="Logout">
                <LogOut size={16} />
              </Button>
            </div>
          ) : (
            <Button variant="outline" className="w-full" onClick={() => navigate('/login')}>
              Sign In
            </Button>
          )}
        </div>
      </aside>

      {/* Main content */}
      <main className="flex-1 flex flex-col overflow-hidden">
        {children}
      </main>
    </div>
  )
}
