import { useState, useEffect } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import {
  FileText,
  Trash2,
  Upload,
  RefreshCw,
  Play,
  Loader2,
  Activity,
  Send,
  BarChart3,
} from 'lucide-react'
import AppLayout from '@/components/layout/AppLayout'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Card, CardHeader, CardTitle, CardContent } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Skeleton } from '@/components/ui/skeleton'
import { useToast } from '@/components/ui/toast'
import {
  getDocuments,
  ingestDocuments,
  uploadFiles,
  deleteDocument,
  resetIndex,
  getEvalReport,
  runEvaluation,
  getSessions,
  getSessionMessages,
  injectMessage,
  getTaskStatus,
  getUsageSummary,
} from '@/api/admin'

type AdminTab = 'sessions' | 'documents' | 'evaluation' | 'usage'
type ToastFn = (message: string, type?: 'success' | 'error' | 'info') => void

interface AdminSessionSummary {
  session_id: string
  user_id: string
  last_preview?: string
  updated_at?: number
}

interface AdminSessionMessage {
  role: string
  content: string
  sources?: unknown[]
  confidence?: number
}

interface AdminDocRow {
  doc_id: string
  source?: string
  file_name?: string
  chunks?: number
  chunk_count?: number
}

export default function AdminPage() {
  const [activeTab, setActiveTab] = useState<AdminTab>('sessions')
  const { toast } = useToast()
  const queryClient = useQueryClient()

  const tabs: { id: AdminTab; label: string; icon: typeof Activity }[] = [
    { id: 'sessions', label: 'Live Sessions', icon: Activity },
    { id: 'documents', label: 'Documents', icon: FileText },
    { id: 'evaluation', label: 'Evaluation', icon: Play },
    { id: 'usage', label: 'Usage', icon: BarChart3 },
  ]

  return (
    <AppLayout>
      <div className="flex-1 overflow-y-auto bg-slate-50">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 md:px-8 py-6">
          <div className="mb-5">
            <h1 className="text-xl font-semibold tracking-tight text-slate-900">Admin Console</h1>
            <p className="text-sm text-slate-600 mt-0.5">
              Monitor live threads, manage indexed documentation, run evaluations, and review usage.
            </p>
          </div>

          <div className="flex flex-wrap gap-1 border-b border-slate-200 mb-6">
            {tabs.map(({ id, label, icon: Icon }) => {
              const active = activeTab === id
              return (
                <button
                  key={id}
                  type="button"
                  onClick={() => setActiveTab(id)}
                  className={`inline-flex items-center gap-2 px-3.5 py-2.5 text-sm font-medium border-b-2 -mb-px transition-colors duration-150 cursor-pointer ${
                    active
                      ? 'border-blue-600 text-slate-900'
                      : 'border-transparent text-slate-500 hover:text-slate-800'
                  }`}
                >
                  <Icon size={15} className={active ? 'text-blue-600' : 'text-slate-400'} />
                  {label}
                </button>
              )
            })}
          </div>

          {activeTab === 'sessions' && <SessionsTab toast={toast} queryClient={queryClient} />}
          {activeTab === 'documents' && <DocumentsTab toast={toast} queryClient={queryClient} />}
          {activeTab === 'evaluation' && <EvaluationTab toast={toast} />}
          {activeTab === 'usage' && <UsageTab />}
        </div>
      </div>
    </AppLayout>
  )
}

function UsageTab() {
  const [days, setDays] = useState<7 | 30 | 90>(30)
  const [excludeSynthetic, setExcludeSynthetic] = useState(true)

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ['adminUsage', days, excludeSynthetic],
    queryFn: () => getUsageSummary(days, excludeSynthetic),
  })

  const usage = data?.usage
  const formatLatencyPair = (p50: number | null | undefined, p95: number | null | undefined) => {
    if (p50 === null || p50 === undefined || p95 === null || p95 === undefined) return '—'
    return `${Math.round(p50)} / ${Math.round(p95)} ms`
  }

  const routeEntries = usage
    ? [
        { key: 'semantic_cache', label: 'Semantic Cache', count: usage.route_breakdown.semantic_cache },
        { key: 'langgraph_verified', label: 'LangGraph Verified', count: usage.route_breakdown.langgraph_verified },
        { key: 'langgraph_optimistic', label: 'LangGraph Optimistic', count: usage.route_breakdown.langgraph_optimistic },
        { key: 'guardrail_refusal', label: 'Guardrail Refusal', count: usage.route_breakdown.guardrail_refusal },
        { key: 'other', label: 'Other', count: usage.route_breakdown.other },
      ]
    : []

  return (
    <Card>
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <CardTitle>Usage &amp; Latency Analytics</CardTitle>
            <p className="text-xs text-slate-500 mt-0.5">
              Observed production query volume, cache efficiency, and p50/p95 latency.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <div className="flex rounded-lg bg-slate-100 border border-slate-200 p-0.5">
              {([7, 30, 90] as const).map((windowOpt) => (
                <button
                  key={windowOpt}
                  type="button"
                  onClick={() => setDays(windowOpt)}
                  className={`px-2.5 py-1 rounded-md text-xs font-medium transition-colors cursor-pointer ${
                    days === windowOpt
                      ? 'bg-white text-slate-900 shadow-2xs'
                      : 'text-slate-600 hover:text-slate-900'
                  }`}
                >
                  {windowOpt}d
                </button>
              ))}
            </div>
            <label className="flex items-center gap-2 text-xs text-slate-700 cursor-pointer select-none">
              <input
                type="checkbox"
                checked={excludeSynthetic}
                onChange={(e) => setExcludeSynthetic(e.target.checked)}
                className="accent-blue-600 rounded"
              />
              Exclude demo &amp; load-test users
            </label>
            <Button variant="outline" size="sm" onClick={() => refetch()}>
              <RefreshCw size={13} className="mr-1.5" /> Refresh
            </Button>
          </div>
        </div>
      </CardHeader>
      <CardContent>
        {isLoading ? (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
            {[1, 2, 3, 4, 5].map((n) => <Skeleton key={n} className="h-24 w-full" />)}
          </div>
        ) : isError || !usage ? (
          <p className="text-sm text-red-600">Failed to load usage analytics.</p>
        ) : (
          <div className="space-y-5">
            {excludeSynthetic && (
              <div className="text-xs text-slate-600 bg-slate-50 border border-slate-200 rounded-lg px-3.5 py-2 tabular-nums">
                Real traffic only: excluded {usage.excluded_synthetic_users} demo/load-test accounts,{' '}
                {usage.excluded_synthetic_sessions} sessions, and {usage.excluded_synthetic_responses} responses.
              </div>
            )}

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3 tabular-nums">
              <div className="p-4 rounded-xl bg-slate-50/70 border border-slate-200">
                <p className="text-xs text-slate-500">Active Users</p>
                <p className="text-2xl font-semibold text-slate-900 mt-1">{usage.active_users_window}</p>
                <p className="text-xs text-slate-500 mt-1">
                  {usage.total_users} registered, {usage.total_sessions} sessions
                </p>
              </div>

              <div className="p-4 rounded-xl bg-slate-50/70 border border-slate-200">
                <p className="text-xs text-slate-500">Responses Served</p>
                <p className="text-2xl font-semibold text-slate-900 mt-1">{usage.total_assistant_responses}</p>
                <p className="text-xs text-slate-500 mt-1">{usage.cached_responses} from cache</p>
              </div>

              <div className="p-4 rounded-xl bg-slate-50/70 border border-slate-200">
                <p className="text-xs text-slate-500">Cache Hit Rate</p>
                <p className="text-2xl font-semibold text-blue-600 mt-1">{usage.cache_hit_rate_pct}%</p>
                <p className="text-xs text-slate-500 mt-1">Last {data?.window_days ?? days} days</p>
              </div>

              <div className="p-4 rounded-xl bg-slate-50/70 border border-slate-200">
                <p className="text-xs text-slate-500">Latency (p50 / p95)</p>
                <p className="text-xs font-medium text-slate-800 mt-1.5 font-mono whitespace-nowrap">
                  Cached: {formatLatencyPair(usage.cached_p50_latency_ms, usage.cached_p95_latency_ms)}
                </p>
                <p className="text-xs font-medium text-slate-600 mt-1 font-mono whitespace-nowrap">
                  Fresh: {formatLatencyPair(usage.uncached_p50_latency_ms, usage.uncached_p95_latency_ms)}
                </p>
                <p className="text-[11px] text-slate-500 mt-1 font-mono whitespace-nowrap">
                  All: {formatLatencyPair(usage.p50_latency_ms, usage.p95_latency_ms)}
                </p>
              </div>

              <div className="p-4 rounded-xl bg-slate-50/70 border border-slate-200">
                <p className="text-xs text-slate-500">Positive Feedback</p>
                <p className="text-2xl font-semibold text-slate-900 mt-1">{usage.feedback_positive_rate_pct}%</p>
                <p className="text-xs text-slate-500 mt-1">
                  {usage.feedback_positive} / {usage.feedback_total} ratings
                </p>
              </div>
            </div>

            <div className="p-4 rounded-xl bg-white border border-slate-200">
              <h3 className="text-sm font-semibold text-slate-900 mb-3">Route Breakdown</h3>
              {usage.total_assistant_responses === 0 ? (
                <p className="text-xs text-slate-500">No responses recorded in this window.</p>
              ) : (
                <div className="space-y-3 tabular-nums">
                  {routeEntries.map(({ key, label, count }) => {
                    const pct = usage.total_assistant_responses
                      ? Math.round((count / usage.total_assistant_responses) * 100)
                      : 0
                    return (
                      <div key={key} className="space-y-1">
                        <div className="flex justify-between text-xs text-slate-700">
                          <span>{label}</span>
                          <span className="font-mono text-slate-600">
                            {count} ({pct}%)
                          </span>
                        </div>
                        <div className="w-full h-1.5 rounded-full bg-slate-100 overflow-hidden">
                          <div
                            className="h-full bg-blue-600 rounded-full transition-all duration-200"
                            style={{ width: `${pct}%` }}
                          />
                        </div>
                      </div>
                    )
                  })}
                </div>
              )}
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  )
}

function DocumentsTab({
  toast,
  queryClient,
}: {
  toast: ToastFn
  queryClient: ReturnType<typeof useQueryClient>
}) {
  const { data: documents, isLoading } = useQuery({
    queryKey: ['documents'],
    queryFn: getDocuments,
  })

  const ingestMutation = useMutation({
    mutationFn: () => ingestDocuments(),
    onSuccess: () => {
      toast('Ingestion started', 'success')
      queryClient.invalidateQueries({ queryKey: ['documents'] })
    },
    onError: () => toast('Ingestion failed', 'error'),
  })

  const resetMutation = useMutation({
    mutationFn: resetIndex,
    onSuccess: () => {
      toast('Vector index reset', 'success')
      queryClient.invalidateQueries({ queryKey: ['documents'] })
    },
    onError: () => toast('Reset failed', 'error'),
  })

  const deleteMutation = useMutation({
    mutationFn: deleteDocument,
    onSuccess: () => {
      toast('Document deleted', 'success')
      queryClient.invalidateQueries({ queryKey: ['documents'] })
    },
  })

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(e.target.files || [])
    if (!files.length) return
    try {
      await uploadFiles(files)
      toast(`Uploaded ${files.length} file(s)`, 'success')
      queryClient.invalidateQueries({ queryKey: ['documents'] })
    } catch {
      toast('Upload failed', 'error')
    }
  }

  return (
    <Card>
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <CardTitle>Indexed Documents</CardTitle>
            <p className="text-xs text-slate-500 mt-0.5">
              Upload Markdown, TXT, HTML, PDF, or DOCX documentation and sync Qdrant chunks.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <label className="cursor-pointer">
              <input type="file" multiple className="hidden" onChange={handleUpload} />
              <span className="inline-flex items-center justify-center rounded-lg font-medium transition-colors duration-150 border border-slate-200 bg-white hover:bg-slate-50 hover:border-slate-300 text-slate-800 h-8 px-3 text-xs">
                <Upload size={13} className="mr-1.5" /> Upload files
              </span>
            </label>
            <Button
              variant="outline"
              size="sm"
              onClick={() => ingestMutation.mutate()}
              disabled={ingestMutation.isPending}
            >
              {ingestMutation.isPending ? (
                <Loader2 size={13} className="mr-1.5 animate-spin" />
              ) : (
                <RefreshCw size={13} className="mr-1.5" />
              )}
              Re-index docs
            </Button>
            <Button
              variant="destructive"
              size="sm"
              onClick={() => {
                if (confirm('Reset the entire vector index?')) resetMutation.mutate()
              }}
              disabled={resetMutation.isPending}
            >
              Reset index
            </Button>
          </div>
        </div>
      </CardHeader>
      <CardContent>
        {isLoading ? (
          <div className="space-y-2">
            {[1, 2, 3, 4].map((n) => <Skeleton key={n} className="h-9 w-full" />)}
          </div>
        ) : !documents?.length ? (
          <p className="text-sm text-slate-500 py-4">
            No documents indexed yet. Upload files and run indexing to populate Qdrant.
          </p>
        ) : (
          <div className="overflow-x-auto border border-slate-200 rounded-lg">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-xs font-medium text-slate-500 bg-slate-50 border-b border-slate-200">
                  <th className="py-2.5 px-3">Source File</th>
                  <th className="py-2.5 px-3">Doc ID</th>
                  <th className="py-2.5 px-3">Chunks</th>
                  <th className="py-2.5 px-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 bg-white">
                {(documents as AdminDocRow[]).map((doc) => (
                  <tr key={doc.doc_id} className="hover:bg-slate-50/80 transition-colors">
                    <td className="py-2.5 px-3 text-slate-900 font-medium">
                      {doc.source || doc.file_name || 'Unknown'}
                    </td>
                    <td className="py-2.5 px-3">
                      <Badge className="font-mono">{(doc.doc_id || '').slice(0, 8)}</Badge>
                    </td>
                    <td className="py-2.5 px-3 text-slate-600 tabular-nums font-mono text-xs">
                      {doc.chunks ?? doc.chunk_count ?? '—'}
                    </td>
                    <td className="py-2.5 px-3 text-right">
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => deleteMutation.mutate(doc.doc_id)}
                        className="text-slate-400 hover:text-red-600 hover:bg-red-50"
                        aria-label={`Delete ${doc.source || doc.doc_id}`}
                      >
                        <Trash2 size={14} />
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </CardContent>
    </Card>
  )
}

function EvaluationTab({ toast }: { toast: ToastFn }) {
  const queryClient = useQueryClient()
  const [jobId, setJobId] = useState<string | null>(null)

  const { data: evalData, isLoading } = useQuery({
    queryKey: ['eval'],
    queryFn: getEvalReport,
  })

  const evalMutation = useMutation({
    mutationFn: (dataset?: string) => runEvaluation(dataset),
    onSuccess: (data) => {
      toast('Evaluation started in background', 'success')
      if (data.job_id) {
        setJobId(data.job_id)
      } else {
        queryClient.invalidateQueries({ queryKey: ['eval'] })
      }
    },
    onError: (err: unknown) => {
      const detail = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail
      const msg = detail || (err instanceof Error ? err.message : 'Evaluation failed')
      toast(`Evaluation failed: ${msg}`, 'error')
    },
  })

  const isFinished = (s?: string) => s === 'completed' || s === 'complete'
  const isErr = (s?: string) => s === 'failed' || s === 'error'

  const { data: taskData } = useQuery({
    queryKey: ['task', jobId],
    queryFn: () => getTaskStatus(jobId!),
    enabled: !!jobId,
    refetchInterval: (query) => {
      const status = query.state.data?.status
      if (isFinished(status) || isErr(status)) return false
      return 2500
    },
  })

  useEffect(() => {
    if (isFinished(taskData?.status)) {
      toast('Evaluation completed', 'success')
      queryClient.invalidateQueries({ queryKey: ['eval'] })
      setJobId(null)
    } else if (isErr(taskData?.status)) {
      toast('Evaluation failed: ' + (taskData?.error || 'Unknown error'), 'error')
      setJobId(null)
    }
  }, [taskData?.status, taskData?.error, toast, queryClient])

  const isPolling = !!jobId && !isFinished(taskData?.status) && !isErr(taskData?.status)

  return (
    <Card>
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <CardTitle>RAGAS Evaluation</CardTitle>
            <p className="text-xs text-slate-500 mt-0.5">
              Measure retrieval source hit rate, faithfulness, answer correctness, and OOD refusal accuracy.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Button
              onClick={() => queryClient.invalidateQueries({ queryKey: ['eval'] })}
              variant="ghost"
              size="sm"
            >
              <RefreshCw size={13} className="mr-1.5" /> Refresh
            </Button>
            <Button
              onClick={() => evalMutation.mutate('datasets/golden_qa_sample5.csv')}
              disabled={evalMutation.isPending || isPolling}
              variant="outline"
              size="sm"
            >
              <Play size={13} className="mr-1.5" /> Sample (5 Qs)
            </Button>
            <Button
              onClick={() => evalMutation.mutate(undefined)}
              disabled={evalMutation.isPending || isPolling}
              variant="outline"
              size="sm"
            >
              <Play size={13} className="mr-1.5" /> Core FAQ (55 Qs)
            </Button>
            <Button
              onClick={() => evalMutation.mutate('datasets/eval_benchmark.csv')}
              disabled={evalMutation.isPending || isPolling}
              size="sm"
            >
              {evalMutation.isPending || isPolling ? (
                <Loader2 size={13} className="mr-1.5 animate-spin" />
              ) : (
                <Play size={13} className="mr-1.5" />
              )}
              {isPolling ? 'Running...' : 'Benchmark (196 Qs)'}
            </Button>
          </div>
        </div>
      </CardHeader>
      <CardContent>
        {isLoading ? (
          <Skeleton className="h-48 w-full" />
        ) : isPolling ? (
          <div className="flex flex-col items-center justify-center py-10 border border-dashed border-slate-200 rounded-lg bg-slate-50/50">
            <Loader2 size={24} className="animate-spin text-blue-600 mb-3" />
            <p className="text-sm text-slate-700 font-medium">Running evaluation suite...</p>
            <p className="text-xs text-slate-500 mt-1">Polling worker status every 2.5s</p>
          </div>
        ) : evalData?.report ? (
          <div className="rounded-lg bg-slate-50 border border-slate-200 p-5 overflow-x-auto prose prose-slate prose-sm max-w-none prose-table:text-xs prose-th:text-left prose-code:text-blue-700 prose-code:bg-white prose-code:px-1 prose-code:rounded">
            <ReactMarkdown remarkPlugins={[remarkGfm]}>{evalData.report}</ReactMarkdown>
          </div>
        ) : (
          <p className="text-sm text-slate-500 py-4">
            No evaluation report generated yet. Run a sample, core FAQ, or benchmark evaluation above.
          </p>
        )}
      </CardContent>
    </Card>
  )
}

function SessionsTab({
  toast,
  queryClient,
}: {
  toast: ToastFn
  queryClient: ReturnType<typeof useQueryClient>
}) {
  const [selectedSession, setSelectedSession] = useState<AdminSessionSummary | null>(null)
  const [injectText, setInjectText] = useState('')

  const { data: sessions, isLoading: loadingSessions } = useQuery({
    queryKey: ['sessions'],
    queryFn: getSessions,
    refetchInterval: 5000,
  })

  const { data: sessionData, isLoading: loadingMessages } = useQuery({
    queryKey: ['sessionMessages', selectedSession?.user_id, selectedSession?.session_id],
    queryFn: () => getSessionMessages(selectedSession!.user_id, selectedSession!.session_id),
    enabled: !!selectedSession,
    refetchInterval: 3000,
  })

  const injectMutation = useMutation({
    mutationFn: () => injectMessage(selectedSession!.user_id, selectedSession!.session_id, injectText),
    onSuccess: () => {
      toast('Supervisor message sent', 'success')
      setInjectText('')
      queryClient.invalidateQueries({ queryKey: ['sessionMessages'] })
    },
    onError: () => toast('Failed to send message', 'error'),
  })

  return (
    <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
      <Card className="md:col-span-1 h-[calc(100vh-14rem)] overflow-hidden flex flex-col p-0">
        <div className="px-4 py-3 border-b border-slate-200 flex items-center justify-between shrink-0">
          <h2 className="text-sm font-semibold text-slate-900">Active Threads</h2>
          <Button
            variant="ghost"
            size="icon"
            onClick={() => queryClient.invalidateQueries({ queryKey: ['sessions'] })}
            aria-label="Refresh sessions"
          >
            <RefreshCw size={14} />
          </Button>
        </div>
        <div className="flex-1 overflow-y-auto p-2">
          {loadingSessions ? (
            <div className="space-y-2 p-2">
              {[1, 2, 3].map((n) => <Skeleton key={n} className="h-14 w-full" />)}
            </div>
          ) : !sessions?.length ? (
            <p className="p-4 text-center text-sm text-slate-500">No active sessions</p>
          ) : (
            <div className="space-y-1">
              {(sessions as AdminSessionSummary[]).map((s) => {
                const isSelected = selectedSession?.session_id === s.session_id
                return (
                  <button
                    key={s.session_id}
                    type="button"
                    onClick={() => setSelectedSession(s)}
                    className={`w-full text-left p-3 rounded-lg border transition-colors cursor-pointer ${
                      isSelected
                        ? 'bg-blue-50/80 border-blue-200'
                        : 'bg-white border-transparent hover:bg-slate-50'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2 mb-1">
                      <span className="text-xs font-semibold text-slate-900">{s.user_id}</span>
                      <span className="text-[11px] text-slate-400 font-mono tabular-nums">
                        {s.updated_at
                          ? new Date(s.updated_at * 1000).toLocaleTimeString([], {
                              hour: '2-digit',
                              minute: '2-digit',
                            })
                          : '—'}
                      </span>
                    </div>
                    <p className="text-xs text-slate-600 truncate">{s.last_preview || 'New session'}</p>
                  </button>
                )
              })}
            </div>
          )}
        </div>
      </Card>

      <Card className="md:col-span-2 h-[calc(100vh-14rem)] overflow-hidden flex flex-col p-0">
        {selectedSession ? (
          <>
            <div className="px-4 py-3 border-b border-slate-200 flex items-center justify-between shrink-0">
              <h2 className="text-sm font-semibold text-slate-900">
                Thread <span className="font-mono text-slate-500">{selectedSession.session_id.slice(0, 8)}</span>
              </h2>
              <span className="text-xs text-slate-500">User: {selectedSession.user_id}</span>
            </div>
            <div className="flex-1 overflow-y-auto p-4 space-y-4">
              {sessionData?.summary && (
                <div className="p-3 rounded-lg bg-blue-50/70 border border-blue-200">
                  <p className="text-xs font-semibold text-blue-900 mb-1">Conversation Summary</p>
                  <p className="text-xs text-slate-700 leading-relaxed">{sessionData.summary}</p>
                </div>
              )}

              {loadingMessages ? (
                <div className="space-y-2">
                  {[1, 2].map((n) => <Skeleton key={n} className="h-16 w-3/4" />)}
                </div>
              ) : (
                (sessionData?.messages as AdminSessionMessage[] | undefined)?.map((msg, i) => {
                  const isUser = msg.role === 'user'
                  const isSupervisor = msg.role === 'supervisor'
                  return (
                    <div key={i} className={`flex flex-col ${isUser ? 'items-end' : 'items-start'}`}>
                      <span className="text-[11px] font-medium text-slate-400 mb-1 capitalize">
                        {isSupervisor ? 'Supervisor note' : msg.role}
                      </span>
                      <div
                        className={`max-w-[82%] px-3.5 py-2.5 rounded-xl text-sm border ${
                          isUser
                            ? 'bg-slate-100 border-slate-200 text-slate-900'
                            : isSupervisor
                              ? 'bg-amber-50 border-amber-200 text-amber-950'
                              : 'bg-white border-slate-200 text-slate-800'
                        }`}
                      >
                        <p className="whitespace-pre-wrap leading-relaxed">{msg.content}</p>
                        {msg.sources && msg.sources.length > 0 && (
                          <p className="text-[11px] text-slate-500 mt-2 pt-1.5 border-t border-slate-100 font-mono tabular-nums">
                            Cited {msg.sources.length} sources ({((msg.confidence || 0) * 100).toFixed(0)}% confidence)
                          </p>
                        )}
                      </div>
                    </div>
                  )
                })
              )}
            </div>
            <div className="p-3 border-t border-slate-200 shrink-0 bg-slate-50/70">
              <div className="flex gap-2">
                <Input
                  value={injectText}
                  onChange={(e) => setInjectText(e.target.value)}
                  placeholder="Send a supervisor reply into this thread..."
                  onKeyDown={(e) => e.key === 'Enter' && injectText && injectMutation.mutate()}
                />
                <Button
                  onClick={() => injectMutation.mutate()}
                  disabled={!injectText || injectMutation.isPending}
                >
                  <Send size={13} className="mr-1.5" /> Send
                </Button>
              </div>
            </div>
          </>
        ) : (
          <div className="flex-1 flex items-center justify-center text-sm text-slate-500">
            Select a thread on the left to inspect messages.
          </div>
        )}
      </Card>
    </div>
  )
}
