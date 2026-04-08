'use client'

import React, { useState, useEffect } from 'react'
import { useRouter } from 'next/navigation'
import { Upload, RefreshCw, Trash2, Loader2, CheckCircle, AlertCircle } from 'lucide-react'
import { Header } from '@/components/Header'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { uploadPDF, reindex, getStats, deleteCase, getSummaryPrompt, getQaPrompt, type Role } from '@/lib/api'
import { useLanguage } from '@/lib/useLanguage'
import { getI18n } from '@/lib/i18n'

export default function AdminPage() {
  const router = useRouter()
  const [role, setRole] = useState<Role>('admin')
  const { language, setLanguage } = useLanguage('ar')
  const t = getI18n(language)

  const [uploadFile, setUploadFile] = useState<File | null>(null)
  const [uploadCaseId, setUploadCaseId] = useState('')
  const [uploading, setUploading] = useState(false)
  const [uploadResult, setUploadResult] = useState<{ success: boolean; message: string } | null>(null)

  const [reindexCaseId, setReindexCaseId] = useState('')
  const [reindexing, setReindexing] = useState(false)
  const [reindexResult, setReindexResult] = useState<{ success: boolean; message: string } | null>(null)

  const [stats, setStats] = useState<any>(null)
  const [promptText, setPromptText] = useState('')
  const [promptLoading, setPromptLoading] = useState(false)

  useEffect(() => {
    localStorage.setItem('meezan_role', 'admin')
    setRole('admin')
    loadStats()
  }, [language])

  const loadStats = async () => {
    try {
      const data = await getStats('admin', language)
      setStats(data)
    } catch (err) {
      console.error(err)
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

  const handleUpload = async () => {
    if (!uploadFile || !uploadCaseId.trim()) return

    setUploading(true)
    setUploadResult(null)

    try {
      await uploadPDF(uploadFile, uploadCaseId.trim(), 'admin', language)
      setUploadResult({ success: true, message: t.admin.uploadSuccess })
      setUploadFile(null)
      setUploadCaseId('')
      loadStats()
    } catch (err: any) {
      setUploadResult({ success: false, message: err.message || t.admin.uploadFailed })
    } finally {
      setUploading(false)
    }
  }

  const handleReindex = async () => {
    setReindexing(true)
    setReindexResult(null)

    try {
      await reindex(reindexCaseId.trim() || undefined, 'admin', language)
      setReindexResult({ success: true, message: t.admin.reindexSuccess })
      setReindexCaseId('')
      loadStats()
    } catch (err: any) {
      setReindexResult({ success: false, message: err.message || t.admin.reindexFailed })
    } finally {
      setReindexing(false)
    }
  }

  const handleDeleteCase = async (caseId: string) => {
    const confirmMessage = `${t.admin.deleteConfirm} ${caseId}?`
    if (!window.confirm(confirmMessage)) return

    try {
      await deleteCase(caseId, 'admin', language)
      loadStats()
    } catch (err) {
      console.error(err)
    }
  }

  const handlePrompt = async (kind: 'summary' | 'qa') => {
    setPromptLoading(true)
    try {
      const result = kind === 'summary' ? await getSummaryPrompt(language) : await getQaPrompt(language)
      setPromptText(result.prompt || '')
    } catch (err) {
      console.error(err)
      setPromptText('')
    } finally {
      setPromptLoading(false)
    }
  }

  const isRTL = language === 'ar'

  return (
    <div className="min-h-screen bg-gray-50" dir={isRTL ? 'rtl' : 'ltr'}>
      <Header role={role} language={language} onLanguageChange={handleLanguageChange} onLogout={handleLogout} />

      <main className="container mx-auto px-4 py-8">
        <div className="mb-8">
          <h1 className="text-2xl font-bold text-gray-900 mb-2">{t.admin.title}</h1>
          <p className="text-gray-600">{t.admin.subtitle}</p>
        </div>

        <div className="grid lg:grid-cols-2 gap-8 mb-8">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Upload className="h-5 w-5" />
                {t.admin.uploadTitle}
              </CardTitle>
              <p className="text-sm text-gray-500">{t.admin.uploadSubtitle}</p>
            </CardHeader>
            <CardContent className="space-y-4">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-2">{t.admin.caseIdLabel}</label>
                <Input
                  value={uploadCaseId}
                  onChange={(e) => setUploadCaseId(e.target.value)}
                  placeholder={t.admin.caseIdPlaceholder}
                />
              </div>

              <div>
                <label className="block text-sm font-medium text-gray-700 mb-2">{t.admin.pdfLabel}</label>
                <Input type="file" accept="application/pdf" onChange={(e) => setUploadFile(e.target.files?.[0] || null)} />
              </div>

              <Button onClick={handleUpload} disabled={uploading || !uploadFile} className="w-full gap-2">
                {uploading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Upload className="h-4 w-4" />}
                {uploading ? t.admin.uploading : t.admin.uploadButton}
              </Button>

              {uploadResult && (
                <div
                  className={`p-3 rounded-lg flex items-center gap-2 text-sm ${
                    uploadResult.success
                      ? 'bg-green-50 border border-green-200 text-green-700'
                      : 'bg-red-50 border border-red-200 text-red-700'
                  }`}
                >
                  {uploadResult.success ? <CheckCircle className="h-4 w-4" /> : <AlertCircle className="h-4 w-4" />}
                  {uploadResult.message}
                </div>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <RefreshCw className="h-5 w-5" />
                {t.admin.reindexTitle}
              </CardTitle>
              <p className="text-sm text-gray-500">{t.admin.reindexSubtitle}</p>
            </CardHeader>
            <CardContent className="space-y-4">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-2">{t.admin.reindexCaseLabel}</label>
                <Input
                  value={reindexCaseId}
                  onChange={(e) => setReindexCaseId(e.target.value)}
                  placeholder={t.admin.reindexCasePlaceholder}
                />
              </div>

              <Button onClick={handleReindex} disabled={reindexing} className="w-full gap-2" variant="outline">
                {reindexing ? <Loader2 className="h-4 w-4 animate-spin" /> : <RefreshCw className="h-4 w-4" />}
                {reindexing ? t.admin.reindexing : t.admin.reindexButton}
              </Button>

              {reindexResult && (
                <div
                  className={`p-3 rounded-lg flex items-center gap-2 text-sm ${
                    reindexResult.success
                      ? 'bg-green-50 border border-green-200 text-green-700'
                      : 'bg-red-50 border border-red-200 text-red-700'
                  }`}
                >
                  {reindexResult.success ? <CheckCircle className="h-4 w-4" /> : <AlertCircle className="h-4 w-4" />}
                  {reindexResult.message}
                </div>
              )}
            </CardContent>
          </Card>
        </div>

        <Card className="mb-8">
          <CardHeader>
            <CardTitle>{t.admin.statsTitle}</CardTitle>
          </CardHeader>
          <CardContent>
            {stats && (
              <div className="grid md:grid-cols-3 gap-6">
                <div className="p-4 bg-gray-50 rounded-lg">
                  <p className="text-2xl font-bold text-gray-900">{stats.total_cases}</p>
                  <p className="text-sm text-gray-500">{t.admin.totalCases}</p>
                </div>
                <div className="p-4 bg-gray-50 rounded-lg">
                  <p className="text-2xl font-bold text-gray-900">{stats.total_documents}</p>
                  <p className="text-sm text-gray-500">{t.admin.totalDocs}</p>
                </div>
                <div className="p-4 bg-gray-50 rounded-lg">
                  <div className="flex items-center gap-2">
                    {stats.openai_configured ? (
                      <Badge variant="success">{t.admin.active}</Badge>
                    ) : (
                      <Badge variant="secondary">{t.admin.inactive}</Badge>
                    )}
                  </div>
                  <p className="text-sm text-gray-500 mt-2">{t.admin.rewriteService}</p>
                </div>
              </div>
            )}
          </CardContent>
        </Card>

        {stats?.cases && stats.cases.length > 0 && (
          <Card>
            <CardHeader>
              <CardTitle>{t.admin.registeredCases}</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="space-y-3">
                {stats.cases.map((caseItem: any) => (
                  <div key={caseItem.case_id} className="flex items-center justify-between p-3 border rounded-lg">
                    <div>
                      <p className="font-medium text-gray-900">{caseItem.case_id}</p>
                      <p className="text-sm text-gray-500">
                        {caseItem.document_count} {t.admin.docsCount}
                      </p>
                    </div>
                    <Button variant="ghost" size="icon" onClick={() => handleDeleteCase(caseItem.case_id)}>
                      <Trash2 className="h-4 w-4 text-red-600" />
                    </Button>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        )}

        <Card className="mt-8">
          <CardHeader>
            <CardTitle>{t.admin.promptsTitle}</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex gap-3 flex-wrap">
              <Button onClick={() => handlePrompt('summary')} variant="outline" disabled={promptLoading}>
                {t.admin.summaryPromptButton}
              </Button>
              <Button onClick={() => handlePrompt('qa')} variant="outline" disabled={promptLoading}>
                {t.admin.qaPromptButton}
              </Button>
            </div>
            <pre className="p-4 bg-gray-50 border rounded-lg text-xs whitespace-pre-wrap min-h-[120px]">
              {promptText || t.admin.promptPlaceholder}
            </pre>
          </CardContent>
        </Card>
      </main>
    </div>
  )
}
