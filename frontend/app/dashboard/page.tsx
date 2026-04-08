'use client'

import React, { useState, useEffect, useRef } from 'react'
import { useRouter } from 'next/navigation'
import Link from 'next/link'
import { Search, FileText, Scale, ChevronLeft, Loader2, RefreshCw, CheckCircle, AlertCircle } from 'lucide-react'
import { Header } from '@/components/Header'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Card, CardContent } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { searchCases, reindex, type CaseListItem, type Role } from '@/lib/api'
import { useLanguage } from '@/lib/useLanguage'
import { getI18n } from '@/lib/i18n'

export default function DashboardPage() {
  const router = useRouter()
  const [role, setRole] = useState<Role>('magistrate')
  const { language, setLanguage } = useLanguage('ar')
  const t = getI18n(language)
  const [searchQuery, setSearchQuery] = useState('')
  const [cases, setCases] = useState<CaseListItem[]>([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [hasSearched, setHasSearched] = useState(false)
  const [reindexing, setReindexing] = useState(false)
  const [reindexResult, setReindexResult] = useState<{ success: boolean; message: string } | null>(null)
  const debounceRef = useRef<NodeJS.Timeout | null>(null)

  useEffect(() => {
    localStorage.setItem('meezan_role', 'magistrate')
    setRole('magistrate')
  }, [])

  const searchForCases = async (query: string) => {
    if (!query.trim()) {
      setCases([])
      setHasSearched(false)
      return
    }

    setLoading(true)
    setError('')
    setHasSearched(true)

    try {
      const trimmed = query.trim()
      const isDigitsOnly = /^[0-9]+$/.test(trimmed)
      const mode = isDigitsOnly ? 'exact' : 'partial'
      const response = await searchCases(role, language, trimmed, mode)
      setCases(response.cases || [])
    } catch (err) {
      setError(t.dashboard.loadFailed)
      console.error(err)
    } finally {
      setLoading(false)
    }
  }

  // Smart search: debounced as-you-type
  useEffect(() => {
    if (debounceRef.current) clearTimeout(debounceRef.current)
    
    debounceRef.current = setTimeout(() => {
      searchForCases(searchQuery)
    }, 300)

    return () => {
      if (debounceRef.current) clearTimeout(debounceRef.current)
    }
  }, [searchQuery, role, language])

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    searchForCases(searchQuery)
  }

  const handleReindex = async () => {
    setReindexing(true)
    setReindexResult(null)

    try {
      await reindex(undefined, 'admin', language)
      setReindexResult({
        success: true,
        message: t.dashboard.reindexSuccess,
      })
    } catch (err: any) {
      setReindexResult({
        success: false,
        message: err.message || t.dashboard.reindexFailed,
      })
    } finally {
      setReindexing(false)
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

  return (
    <div className="min-h-screen bg-gray-50" dir={isRTL ? 'rtl' : 'ltr'}>
      <Header role={role} language={language} onLanguageChange={handleLanguageChange} onLogout={handleLogout} />

      <main className="container mx-auto px-4 py-8">
        <div className="flex items-center justify-between mb-8">
          <div>
            <h1 className="text-2xl font-bold text-gray-900 mb-2">{t.dashboard.title}</h1>
            <p className="text-gray-600">{t.dashboard.subtitle}</p>
          </div>

          {role === 'admin' && (
            <Button onClick={handleReindex} disabled={reindexing} variant="outline" className="gap-2">
              {reindexing ? <Loader2 className="h-4 w-4 animate-spin" /> : <RefreshCw className="h-4 w-4" />}
              {reindexing ? t.dashboard.reindexing : t.dashboard.reindex}
            </Button>
          )}
        </div>

        {reindexResult && (
          <div
            className={`mb-6 p-4 rounded-lg flex items-center gap-3 ${
              reindexResult.success
                ? 'bg-green-50 border border-green-200 text-green-700'
                : 'bg-red-50 border border-red-200 text-red-700'
            }`}
          >
            {reindexResult.success ? <CheckCircle className="h-5 w-5" /> : <AlertCircle className="h-5 w-5" />}
            {reindexResult.message}
          </div>
        )}

        {/* Search Box - Always Visible */}
        <Card className="mb-8">
          <CardContent className="pt-6">
            <form onSubmit={handleSearchSubmit} className="flex gap-3">
              <div className="flex-1 relative">
                <Search
                  className={`absolute ${isRTL ? 'right-3' : 'left-3'} top-1/2 -translate-y-1/2 h-5 w-5 text-gray-400`}
                />
                <Input
                  type="text"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder={t.dashboard.searchPlaceholder}
                  className={`h-12 ${isRTL ? 'pr-10' : 'pl-10'} text-lg`}
                  autoFocus
                />
              </div>
              <Button type="submit" className="h-12 px-8 bg-emerald-700 hover:bg-emerald-800">
                {loading ? <Loader2 className="h-5 w-5 animate-spin" /> : t.dashboard.searchButton}
              </Button>
            </form>
            {!hasSearched && (
              <p className="text-gray-500 text-sm mt-3 text-center">
                {language === 'ar' ? 'أدخل رقم القضية للبحث' : 'Enter case number to search'}
              </p>
            )}
          </CardContent>
        </Card>

        {error && <div className="mb-6 p-4 bg-red-50 border border-red-200 rounded-lg text-red-700">{error}</div>}

        {/* Search Results - Only shown after searching */}
        {hasSearched && (
          <div className="space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-semibold text-gray-900">
                {t.dashboard.casesTitle}
                <span className="text-gray-500 font-normal mr-2">({cases.length})</span>
              </h2>
            </div>

            {loading ? (
              <div className="text-center py-12">
                <Loader2 className="h-8 w-8 animate-spin mx-auto text-emerald-600 mb-3" />
                <p className="text-gray-500">{t.dashboard.searching}</p>
              </div>
            ) : cases.length === 0 ? (
              <Card>
                <CardContent className="py-12 text-center">
                  <FileText className="h-12 w-12 mx-auto text-gray-300 mb-4" />
                  <p className="text-gray-500">{t.dashboard.noCases}</p>
                </CardContent>
              </Card>
            ) : (
              <div className="grid gap-4">
                {cases.map((caseItem) => (
                  <Link key={caseItem.case_id} href={`/case/${caseItem.case_id}`}>
                    <Card className="hover:border-emerald-300 hover:shadow-md transition-all cursor-pointer">
                      <CardContent className="p-6">
                        <div className="flex items-center justify-between">
                          <div className="flex items-center gap-4">
                            <div className="h-12 w-12 rounded-lg bg-emerald-50 flex items-center justify-center">
                              <Scale className="h-6 w-6 text-emerald-600" />
                            </div>
                            <div>
                              <h3 className="font-semibold text-gray-900 text-lg">
                                {language === 'ar'
                                  ? caseItem.case_number_ar
                                  : caseItem.case_number_en || caseItem.case_number_ar}
                              </h3>
                              <p className="text-sm text-gray-500">{t.dashboard.caseFile}</p>
                            </div>
                          </div>
                          <div className="flex items-center gap-3">
                            <Badge variant="secondary">
                              {(caseItem.document_count ?? 0).toString()} {t.dashboard.docsLabel}
                            </Badge>
                            <ChevronLeft className={`h-5 w-5 text-gray-400 ${!isRTL && 'rotate-180'}`} />
                          </div>
                        </div>
                      </CardContent>
                    </Card>
                  </Link>
                ))}
              </div>
            )}
          </div>
        )}
      </main>
    </div>
  )
}
