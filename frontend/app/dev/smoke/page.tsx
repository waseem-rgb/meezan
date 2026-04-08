'use client'

import { useState } from 'react'
import { useLanguage } from '@/lib/useLanguage'
import { getI18n } from '@/lib/i18n'

const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://127.0.0.1:8015'

export default function SmokePage() {
  const { language } = useLanguage('ar')
  const t = getI18n(language)
  const [loading, setLoading] = useState(false)
  const [output, setOutput] = useState<any>(null)

  const runSmoke = async () => {
    setLoading(true)
    try {
      const summaryResp = await fetch(`${API_BASE}/api/cases/0002/summary?lang=${language}&refresh=true&debug=true`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'x-lang': language },
      })
      const summary = await summaryResp.json()
      const summaryTimings = {
        parse: summaryResp.headers.get('x-parse-time'),
        retrieval: summaryResp.headers.get('x-retrieval-time'),
        llm: summaryResp.headers.get('x-llm-time'),
        total: summaryResp.headers.get('x-total-time'),
      }

      const chatResp = await fetch(`${API_BASE}/api/chat?debug=true`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'x-lang': language },
        body: JSON.stringify({
          case_id: '0002',
          question: language === 'ar' ? 'ما هي طلبات الأطراف؟' : 'What are the party requests?',
          lang: language,
        }),
      })
      const chat = await chatResp.json()
      const chatTimings = {
        parse: chatResp.headers.get('x-parse-time'),
        retrieval: chatResp.headers.get('x-retrieval-time'),
        llm: chatResp.headers.get('x-llm-time'),
        total: chatResp.headers.get('x-total-time'),
      }

      const ragDebugResp = await fetch(
        `${API_BASE}/api/rag/debug?case_id=0002&q=${encodeURIComponent(language === 'ar' ? 'الوقائع' : 'facts')}`
      )
      const ragDebug = await ragDebugResp.json()

      setOutput({ summary, summaryTimings, chat, chatTimings, ragDebug })
    } catch (err) {
      console.error(err)
      setOutput({ error: String(err) })
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen bg-gray-50" dir={language === 'ar' ? 'rtl' : 'ltr'}>
      <main className="container mx-auto px-4 py-8 space-y-6">
        <h1 className="text-2xl font-bold text-gray-900">{t.admin.promptsTitle}</h1>
        <button onClick={runSmoke} disabled={loading} className="px-4 py-2 rounded bg-emerald-700 text-white">
          {loading ? t.dashboard.searching : t.admin.runSmoke}
        </button>
        <pre className="bg-white border rounded p-4 text-xs whitespace-pre-wrap">
          {output ? JSON.stringify(output, null, 2) : t.admin.promptPlaceholder}
        </pre>
      </main>
    </div>
  )
}
