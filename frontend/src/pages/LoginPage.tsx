import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { LogIn, Loader2, AlertCircle } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Card } from '@/components/ui/card'
import { useAuthStore } from '@/stores/authStore'
import { loginUser } from '@/api/auth'

export default function LoginPage() {
  const [username, setUsername] = useState('admin')
  const [password, setPassword] = useState('admin123')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const login = useAuthStore((s) => s.login)
  const navigate = useNavigate()

  const performLogin = async (u: string, p: string) => {
    setError('')
    setLoading(true)
    try {
      const data = await loginUser(u, p)
      login(data.access_token, u, data.role)
      navigate('/')
    } catch (err: any) {
      setError(err.response?.status === 401
        ? 'Invalid username or password'
        : `Login failed: ${err.message}`
      )
    } finally {
      setLoading(false)
    }
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    await performLogin(username, password)
  }

  const handleDemoAdminLogin = async () => {
    setUsername('admin')
    setPassword('admin123')
    await performLogin('admin', 'admin123')
  }

  return (
    <div className="min-h-screen flex items-center justify-center p-4">
      <Card className="w-full max-w-md p-8">
        <div className="text-center mb-8">
          <h1 className="text-3xl font-bold bg-gradient-to-r from-blue-400 via-purple-400 to-pink-400 bg-clip-text text-transparent">
            Support Copilot
          </h1>
          <p className="text-slate-400 mt-2">Sign in to your account</p>
        </div>

        {error && (
          <div className="flex items-center gap-2 p-3 mb-4 rounded-lg bg-red-500/10 border border-red-500/20 text-red-400 text-sm">
            <AlertCircle size={16} />
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-sm text-slate-400 mb-1.5">Username</label>
            <Input
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="admin"
              autoFocus
            />
          </div>
          <div>
            <label className="block text-sm text-slate-400 mb-1.5">Password</label>
            <Input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
            />
          </div>
          <Button type="submit" className="w-full" disabled={loading || !username || !password}>
            {loading ? <Loader2 size={16} className="mr-2 animate-spin" /> : <LogIn size={16} className="mr-2" />}
            {loading ? 'Signing in...' : 'Sign In as Demo Admin'}
          </Button>
          <Button
            type="button"
            variant="outline"
            className="w-full border-purple-500/30 text-purple-300 hover:bg-purple-500/10"
            disabled={loading}
            onClick={handleDemoAdminLogin}
          >
            1-Click Demo Admin Access
          </Button>
        </form>

        <p className="text-center text-xs text-slate-400 mt-6">
          Pre-filled with Demo Admin credentials (<code className="text-purple-300">admin</code> / <code className="text-purple-300">admin123</code>) for instant RAG &amp; Admin evaluation
        </p>
      </Card>
    </div>
  )
}
