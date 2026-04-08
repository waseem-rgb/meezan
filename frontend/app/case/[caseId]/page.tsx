'use client'

import React, { useState, useEffect } from 'react'
import { useRouter, useParams } from 'next/navigation'
import Link from 'next/link'
import { ArrowLeft, FileText, Loader2, RefreshCw } from 'lucide-react'
import { Header } from '@/components/Header'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import {
  getCase,
  getCaseSummary,
  type Case,
  type Role,
  type SummaryResponse,
  type SummaryItem,
  type SummaryDateItem,
  type EvidenceListItem,
} from '@/lib/api'
import { useLanguage } from '@/lib/useLanguage'
import { getI18n } from '@/lib/i18n'
import { asList, asText, asString } from '@/lib/normalize'

function SummarySection({ title, items, fallbackText }: { title: string; items: unknown; fallbackText: string }) {
  const normalized = asList<SummaryItem | string>(items).map((item) => {
    if (typeof item === 'string') {
      return { text: item, citations: [] }
    }
    return {
      text: asText(item, fallbackText),
      citations: (item as SummaryItem)?.citations || [],
    }
  })

  const safeItems = normalized.length > 0 ? normalized : [{ text: fallbackText, citations: [] }]

  return (
    <div className="space-y-2">
      <h4 className="font-semibold text-gray-900">{title}</h4>
      <div className="space-y-3">
        {safeItems.map((item, idx) => (
          <div key={idx} className="space-y-2">
            <div className="flex gap-2">
              <span className="text-emerald-600">•</span>
              <p className="text-gray-800 leading-relaxed">{asText(item, fallbackText)}</p>
            </div>
            {item.citations && item.citations.length > 0 && (
              <div className="ml-5 text-xs text-gray-500 space-y-1">
                {item.citations.map((cite, cIdx) => (
                  <div key={cIdx} className="flex gap-2">
                    <span className="text-emerald-600">•</span>
                    <span>
                      {cite.filename || cite.chunk_id} - p.{cite.page ?? ''} ({cite.chunk_id})
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  )
}

function MissingSection({ title, items, fallbackText }: { title: string; items: unknown; fallbackText: string }) {
  const normalized = asList<{ text?: string; why_it_matters?: string } | string>(items).map((item) => {
    if (typeof item === 'string') {
      return { text: item, why_it_matters: '' }
    }
    return {
      text: asText(item, fallbackText),
      why_it_matters: asString(item?.why_it_matters, ''),
    }
  })

  const safeItems = normalized.length > 0 ? normalized : [{ text: fallbackText, why_it_matters: '' }]

  return (
    <div className="space-y-2">
      <h4 className="font-semibold text-gray-900">{title}</h4>
      <div className="space-y-2">
        {safeItems.map((item, idx) => (
          <div key={idx} className="space-y-1">
            <div className="flex gap-2">
              <span className="text-emerald-600">•</span>
              <p className="text-gray-800 leading-relaxed">{asText(item, fallbackText)}</p>
            </div>
            {item.why_it_matters && <p className="text-xs text-gray-500 ml-5">{item.why_it_matters}</p>}
          </div>
        ))}
      </div>
    </div>
  )
}

function EvidenceList({ title, items, fallbackText }: { title: string; items: unknown; fallbackText: string }) {
  const normalized = asList<EvidenceListItem | string>(items).map((item) => {
    if (typeof item === 'string') {
      return { filename: item, pages: [] as number[] }
    }
    return {
      filename: item.filename || item.doc_id || '',
      pages: item.pages || [],
      doc_id: item.doc_id,
    }
  })

  const safeItems = normalized.length > 0 ? normalized : [{ filename: fallbackText, pages: [] as number[] }]

  return (
    <div className="space-y-2">
      <h4 className="font-semibold text-gray-900">{title}</h4>
      <div className="space-y-2">
        {safeItems.map((item, idx) => (
          <div key={idx} className="flex gap-2">
            <span className="text-emerald-600">•</span>
            <p className="text-gray-800 leading-relaxed">
              {item.filename || item.doc_id} {item.pages && item.pages.length > 0 ? `(${item.pages.join(', ')})` : ''}
            </p>
          </div>
        ))}
      </div>
    </div>
  )
}

function KeyDatesSection({ title, items, fallbackText }: { title: string; items: unknown; fallbackText: string }) {
  const normalized = asList<SummaryDateItem | string>(items).map((item) => {
    if (typeof item === 'string') {
      return { date: '', event: item, citations: [] }
    }
    return {
      date: asString(item.date, ''),
      event: asText(item, fallbackText),
      citations: item.citations || [],
    }
  })

  const safeItems = normalized.length > 0 ? normalized : [{ date: '', event: fallbackText, citations: [] }]

  return (
    <div className="space-y-2">
      <h4 className="font-semibold text-gray-900">{title}</h4>
      <div className="space-y-3">
        {safeItems.map((item, idx) => (
          <div key={idx} className="space-y-2">
            <div className="flex gap-2">
              <span className="text-emerald-600">•</span>
              <p className="text-gray-800 leading-relaxed">
                <span className="font-medium">{item.date || ''}</span>
                {item.date ? ' — ' : ''}
                {item.event}
              </p>
            </div>
            {item.citations && item.citations.length > 0 && (
              <div className="ml-5 text-xs text-gray-500 space-y-1">
                {item.citations.map((cite, cIdx) => (
                  <div key={cIdx} className="flex gap-2">
                    <span className="text-emerald-600">•</span>
                    <span>
                      {cite.filename || cite.chunk_id} - p.{cite.page ?? ''} ({cite.chunk_id})
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  )
}

export default function CasePage() {
  const router = useRouter()
  const params = useParams()
  const caseId = params.caseId as string

  const [role, setRole] = useState<Role>('magistrate')
  const { language, setLanguage } = useLanguage('ar')
  const t = getI18n(language)

  const [caseData, setCaseData] = useState<Case | null>(null)
  const [summary, setSummary] = useState<SummaryResponse | null>(null)
  const [summaryLoading, setSummaryLoading] = useState(false)
  const [summaryError, setSummaryError] = useState<string | null>(null)

  useEffect(() => {
    localStorage.setItem('meezan_role', 'magistrate')
    setRole('magistrate')
    loadCase('magistrate', language)
  }, [caseId, language])

  const loadCase = async (currentRole: Role, currentLang: 'ar' | 'en') => {
    try {
      const data = await getCase(caseId, currentRole, currentLang)
      setCaseData(data)
      if (data.summary_structured) {
        setSummary(data.summary_structured)
        console.debug('summary_structured', data.summary_structured)
      }
      setSummaryError(null)
    } catch (err) {
      console.error(err)
      setSummaryError(t.case.summaryUnavailable)
    }
  }

  const refreshSummary = async () => {
    if (summaryLoading) return
    setSummaryLoading(true)
    try {
      const data = await getCaseSummary(caseId, role, language, true)
      setSummary(data)
      setSummaryError(null)
      console.debug('summary_refresh', data)
    } catch (err) {
      console.error(err)
      setSummaryError(t.case.summaryUnavailable)
    } finally {
      setSummaryLoading(false)
    }
  }

  const handleLogout = () => {
    localStorage.removeItem('meezan_role')
    localStorage.removeItem('meezan_language')
    router.push('/login')
  }

  const handleLanguageChange = (lang: 'ar' | 'en') => {
    setLanguage(lang)
  }

  const isRTL = language === 'ar'
  const fallbackText = t.case.notFoundInDocs

  return (
    <div className="min-h-screen bg-gray-50" dir={isRTL ? 'rtl' : 'ltr'}>
      <Header role={role} language={language} onLanguageChange={handleLanguageChange} onLogout={handleLogout} />

      <main className="container mx-auto px-4 py-8">
        <div className="mb-6">
          <Link href="/dashboard">
            <Button variant="ghost" className="gap-2">
              <ArrowLeft className={`h-4 w-4 ${isRTL && 'rotate-180'}`} />
              {t.case.backToDashboard}
            </Button>
          </Link>
        </div>

        {!caseData ? (
          <Card>
            <CardContent className="py-12 text-center">
              <Loader2 className="h-8 w-8 animate-spin mx-auto text-emerald-600 mb-3" />
              <p className="text-gray-500">{t.case.loading}</p>
            </CardContent>
          </Card>
        ) : (
          <div className="space-y-6">
            <Card>
              <CardContent className="p-6">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-4">
                    <div className="h-12 w-12 rounded-lg bg-emerald-50 flex items-center justify-center">
                      <FileText className="h-6 w-6 text-emerald-600" />
                    </div>
                    <div>
                      <h2 className="text-xl font-semibold text-gray-900">
                        {language === 'ar' ? caseData.case_number_ar : caseData.case_number_en || caseData.case_number_ar}
                      </h2>
                      <p className="text-sm text-gray-500">{t.case.caseFile}</p>
                    </div>
                  </div>
                  <div className="flex items-center gap-3">
                    <Badge variant="secondary">
                      {(caseData.document_count ?? 0).toString()} {t.case.docsLabel}
                    </Badge>
                    <Link href={`/case/${caseId}/chat`}>
                      <Button variant="outline">{t.case.assistant}</Button>
                    </Link>
                  </div>
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardContent className="p-6 space-y-6">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-gray-900">{t.case.summaryTitle}</span>
                  <Button onClick={refreshSummary} disabled={summaryLoading} variant="outline" className="gap-2">
                    {summaryLoading ? <Loader2 className="h-4 w-4 animate-spin" /> : <RefreshCw className="h-4 w-4" />}
                    {t.case.refreshSummary}
                  </Button>
                </div>

                {summaryError ? (
                  <div className="space-y-3">
                    <p className="text-sm text-gray-600">{summaryError}</p>
                    <Button variant="outline" onClick={refreshSummary}>
                      {t.case.refreshSummary}
                    </Button>
                  </div>
                ) : summary ? (
                  <div className="space-y-6 text-gray-700">
                    <SummarySection title={t.case.summaryCaseTitle} items={summary.case_title} fallbackText={fallbackText} />
                    <SummarySection title={t.case.summaryFacts} items={summary.verified_facts} fallbackText={fallbackText} />
                    <SummarySection title={t.case.summaryPlaintiff} items={summary.plaintiff_requests} fallbackText={fallbackText} />
                    <SummarySection title={t.case.summaryDefendant} items={summary.defendant_defenses} fallbackText={fallbackText} />
                    <KeyDatesSection title={t.case.summaryKeyDates} items={summary.key_dates_procedures} fallbackText={fallbackText} />
                    <EvidenceList title={t.case.summaryEvidence} items={summary.evidence_list} fallbackText={fallbackText} />
                    <SummarySection title={t.case.summaryStatus} items={summary.current_status_outcome} fallbackText={fallbackText} />
                    <MissingSection title={t.case.summaryMissing} items={summary.missing_from_file} fallbackText={fallbackText} />
                  </div>
                ) : (
                  <p>{t.case.noSummary}</p>
                )}
              </CardContent>
            </Card>
          </div>
        )}
      </main>
    </div>
  )
}
