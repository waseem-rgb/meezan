/**
 * Meezan API Client
 * Arabic-first design - Default language is Arabic
 * DEMO MODE - uses x-role header for role identification
 */

export type Role = 'magistrate' | 'clerk' | 'admin'
export type Language = 'ar' | 'en'

export const DEFAULT_LANGUAGE: Language = 'ar'

const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://127.0.0.1:8015'

interface FetchOptions extends RequestInit {
  role?: Role
  language?: Language
  timeoutMs?: number
}

async function fetchAPI<T>(endpoint: string, options: FetchOptions = {}): Promise<T> {
  const { role, language = DEFAULT_LANGUAGE, timeoutMs, ...fetchOptions } = options

  const headers: HeadersInit = {
    ...fetchOptions.headers,
  }

  if (role) {
    ;(headers as Record<string, string>)['x-role'] = role
  }

  ;(headers as Record<string, string>)['x-lang'] = language || DEFAULT_LANGUAGE

  const controller = new AbortController()
  const timeout = timeoutMs ? setTimeout(() => controller.abort(), timeoutMs) : null

  try {
    const response = await fetch(`${API_BASE}${endpoint}`, {
      ...fetchOptions,
      headers,
      signal: controller.signal,
    })

    if (!response.ok) {
      const error = await response.json().catch(() => ({ message: 'Unknown error' }))
      throw new Error(
        error.detail?.error_ar ||
          error.detail?.error_en ||
          error.error_ar ||
          error.error_en ||
          error.message ||
          'API Error'
      )
    }

    return response.json()
  } finally {
    if (timeout) clearTimeout(timeout)
  }
}

export interface Citation {
  filename: string
  page: number
  chunk_id: string
}

export interface SummaryItem {
  text: string
  citations: Citation[]
}

export interface SummaryDateItem {
  date: string | null
  event: string
  citations: Citation[]
}

export interface SummaryTitle {
  text: string
  citations: Citation[]
}

export interface EvidenceListItem {
  doc_id: string
  filename?: string
  pages: number[]
  notes?: string
}

export interface MissingEvidenceItem {
  text: string
  suggested_document: string
}

export interface SummaryResponse {
  case_id: string
  language: Language
  case_title: SummaryTitle
  verified_facts: SummaryItem[]
  plaintiff_requests: SummaryItem[]
  defendant_defenses: SummaryItem[]
  key_dates_procedures: SummaryDateItem[]
  evidence_list: EvidenceListItem[]
  current_status_outcome: SummaryItem[]
  missing_from_file: { text: string; why_it_matters: string; citations?: Citation[] }[]
  cached?: boolean
}

export interface ChatResponse {
  case_id: string
  language: Language
  answer: SummaryItem[]
  missing_evidence: MissingEvidenceItem[]
  confidence: 'low' | 'medium' | 'high'
  suggested_questions?: string[]
}

export interface TranslateResponse {
  translations: string[]
}

export interface Case {
  case_id: string
  case_number_ar: string
  case_number_en: string
  document_count?: number
  summary_structured?: SummaryResponse
  has_summary?: boolean
}

export interface CaseListItem {
  case_id: string
  case_number_ar: string
  case_number_en?: string
  document_count?: number
}

export interface CasesResponse {
  cases: CaseListItem[]
  total: number
  language: Language
  query?: string
  mode?: string
}

export async function getCases(
  role: Role,
  language: Language = DEFAULT_LANGUAGE,
  query?: string,
  limit = 50,
  mode: 'exact' | 'partial' = 'exact'
): Promise<CasesResponse> {
  const params = new URLSearchParams({ limit: String(limit), lang: language, mode })
  if (query) params.append('q', query)
  return fetchAPI<CasesResponse>(`/api/cases?${params}`, { role, language })
}

export async function searchCases(
  role: Role,
  language: Language = DEFAULT_LANGUAGE,
  query?: string,
  mode: 'exact' | 'partial' = 'exact',
  limit = 50
): Promise<CasesResponse> {
  const params = new URLSearchParams({ limit: String(limit), lang: language, mode })
  if (query) params.append('q', query)
  return fetchAPI<CasesResponse>(`/api/cases/search?${params}`, { role, language })
}

export async function getCase(caseId: string, role: Role, language: Language = DEFAULT_LANGUAGE): Promise<Case> {
  const params = new URLSearchParams({ lang: language })
  return fetchAPI<Case>(`/api/cases/${caseId}?${params}`, { role, language })
}

export async function getCaseSummary(
  caseId: string,
  role: Role,
  language: Language = DEFAULT_LANGUAGE,
  refresh = false
): Promise<SummaryResponse> {
  const params = new URLSearchParams({ lang: language, refresh: String(refresh) })
  return fetchAPI<SummaryResponse>(`/api/cases/${caseId}/summary?${params}`, { method: 'POST', role, language })
}

export async function chat(
  caseId: string,
  question: string,
  role: Role,
  language: Language = DEFAULT_LANGUAGE
): Promise<ChatResponse> {
  return fetchAPI<ChatResponse>('/api/chat', {
    method: 'POST',
    role,
    language,
    timeoutMs: 18000,
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      case_id: caseId,
      question,
      lang: language,
    }),
  })
}

export async function translateTexts(texts: string[], targetLang: Language): Promise<TranslateResponse> {
  return fetchAPI<TranslateResponse>('/api/translate', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ texts, target_lang: targetLang }),
  })
}

export async function uploadPDF(
  file: File,
  caseId: string,
  role: Role,
  language: Language = DEFAULT_LANGUAGE
): Promise<{ success: boolean; doc_id: string; chunks_created?: number }> {
  const formData = new FormData()
  formData.append('file', file)
  formData.append('case_id', caseId)

  const response = await fetch(`${API_BASE}/api/admin/upload`, {
    method: 'POST',
    headers: {
      'x-role': role,
      'x-lang': language,
    },
    body: formData,
  })

  if (!response.ok) {
    const error = await response.json().catch(() => ({ message: 'Upload failed' }))
    throw new Error(error.detail?.error_ar || error.detail?.error_en || error.message)
  }

  return response.json()
}

export async function reindex(
  caseId?: string,
  role: Role = 'admin',
  language: Language = DEFAULT_LANGUAGE
): Promise<{
  success: boolean
  cases_processed?: number
  documents_processed?: number
  total_chunks?: number
  duration_ms?: number
}> {
  const body = caseId ? { case_id: caseId } : {}
  return fetchAPI('/api/admin/reindex', {
    method: 'POST',
    role,
    language,
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(body),
  })
}

export async function getStats(
  role: Role = 'admin',
  language: Language = DEFAULT_LANGUAGE
): Promise<{
  total_cases: number
  total_documents: number
  cases: { case_id: string; document_count: number }[]
  openai_configured: boolean
}> {
  return fetchAPI('/api/admin/stats', { role, language })
}

export async function deleteCase(caseId: string, role: Role = 'admin', language: Language = DEFAULT_LANGUAGE): Promise<{ success: boolean }> {
  return fetchAPI(`/api/admin/cases/${caseId}`, { method: 'DELETE', role, language })
}

export async function getSummaryPrompt(language: Language = DEFAULT_LANGUAGE): Promise<{ prompt: string }> {
  const params = new URLSearchParams({ lang: language })
  return fetchAPI(`/api/prompts/summary?${params}`)
}

export async function getQaPrompt(language: Language = DEFAULT_LANGUAGE): Promise<{ prompt: string }> {
  const params = new URLSearchParams({ lang: language })
  return fetchAPI(`/api/prompts/qa?${params}`)
}

export async function getDebugInfo(): Promise<{
  demo_mode: boolean
  openai_configured: boolean
  total_cases: number
  total_chunks: number
  cases: string[]
}> {
  return fetchAPI('/api/debug', {})
}
