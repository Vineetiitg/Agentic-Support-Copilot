export interface DocumentInfo {
  doc_id: string
  source: string
  chunks: number
  file_hash?: string
}

export interface EvalReport {
  status: string
  report?: string
}

export interface RouteBreakdown {
  semantic_cache: number
  langgraph_verified: number
  langgraph_optimistic: number
  guardrail_refusal: number
  other: number
}

export interface UsageSummary {
  total_users: number
  active_users_window: number
  total_sessions: number
  total_assistant_responses: number
  cached_responses: number
  cache_hit_rate_pct: number
  route_breakdown: RouteBreakdown
  latency_sample_count: number
  p50_latency_ms: number | null
  p95_latency_ms: number | null
  cached_p50_latency_ms: number | null
  cached_p95_latency_ms: number | null
  uncached_p50_latency_ms: number | null
  uncached_p95_latency_ms: number | null
  feedback_total: number
  feedback_positive: number
  feedback_positive_rate_pct: number
  excluded_synthetic_users: number
  excluded_synthetic_sessions: number
  excluded_synthetic_responses: number
}

export interface UsageSummaryResponse {
  status: string
  window_days: number
  exclude_synthetic: boolean
  usage: UsageSummary
}
