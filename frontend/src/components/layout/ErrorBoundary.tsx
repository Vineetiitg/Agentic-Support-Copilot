import { Component, type ReactNode } from 'react'
import { AlertTriangle, RefreshCw } from 'lucide-react'
import { Button } from '@/components/ui/button'

interface Props { children: ReactNode }
interface State { hasError: boolean; error?: Error }

export default class ErrorBoundary extends Component<Props, State> {
  constructor(props: Props) {
    super(props)
    this.state = { hasError: false }
  }

  static getDerivedStateFromError(error: Error): State {
    return { hasError: true, error }
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="flex flex-col items-center justify-center min-h-[400px] p-8 text-center bg-slate-50">
          <div className="w-11 h-11 rounded-full bg-red-50 border border-red-200 flex items-center justify-center text-red-600 mb-4">
            <AlertTriangle size={20} />
          </div>
          <h2 className="text-lg font-semibold text-slate-900 mb-1.5">Something went wrong</h2>
          <p className="text-sm text-slate-600 mb-5 max-w-md">
            {this.state.error?.message || 'An unexpected error occurred while rendering this view.'}
          </p>
          <Button variant="outline" onClick={() => window.location.reload()}>
            <RefreshCw size={15} className="mr-2" /> Reload page
          </Button>
        </div>
      )
    }
    return this.props.children
  }
}
