'use client'

import React, { useState, useEffect, useRef } from 'react'
import { useRouter, useParams } from 'next/navigation'
import Link from 'next/link'
import { ArrowRight, Send, Loader2, User } from 'lucide-react'
import { Header } from '@/components/Header'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { chat, getCase, translateTexts, type Role, type ChatResponse, type Citation } from '@/lib/api'
import { useLanguage } from '@/lib/useLanguage'
import { getI18n } from '@/lib/i18n'
import { asList, asString } from '@/lib/normalize'

interface ChatMessage {
  id: string
  role: 'user' | 'assistant'
  original_text: string
  original_lang: 'ar' | 'en'
  translated_text_en?: string
  translated_text_ar?: string
  answer_items?: { text: string; citations?: Citation[] }[]
  translated_items_en?: string[]
  translated_items_ar?: string[]
  displayed_items?: string[]
  displayed_text: string
  missing_evidence?: { text: string; suggested_document: string }[]
  translated_missing_en?: { text: string; suggested_document: string }[]
  translated_missing_ar?: { text: string; suggested_document: string }[]
  displayed_missing?: { text: string; suggested_document: string }[]
  timestamp: Date
}

function AnswerItems({ items, emptyLabel }: { items?: { text: string; citations?: Citation[] }[]; emptyLabel: string }) {
  if (!items || items.length === 0) {
    return <p className="text-gray-500">{emptyLabel}</p>
  }
  return (
    <div className="space-y-3">
      {items.map((item, idx) => (
        <div key={idx} className="space-y-2">
          <p className="whitespace-pre-wrap text-gray-800 leading-relaxed">{item.text}</p>
          <CitationList citations={item.citations} />
        </div>
      ))}
    </div>
  )
}

function CitationList({ citations }: { citations?: Citation[] }) {
  if (!citations || citations.length === 0) return null
  return (
    <div className="mt-3 space-y-1 text-xs text-gray-500">
      {citations.map((cite, idx) => (
        <div key={idx} className="flex gap-2">
          <span className="text-emerald-600">•</span>
          <span>
            {cite.filename || cite.chunk_id} - p.{cite.page} ({cite.chunk_id})
          </span>
        </div>
      ))}
    </div>
  )
}

export default function ChatPage() {
  const router = useRouter()
  const params = useParams()
  const caseId = params.caseId as string

  const [role, setRole] = useState<Role>('magistrate')
  const { language, setLanguage } = useLanguage('ar')
  const t = getI18n(language)

  const [caseNumber, setCaseNumber] = useState('')
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [inputValue, setInputValue] = useState('')
  const [loading, setLoading] = useState(false)
  const [suggestions, setSuggestions] = useState<string[]>([])

  const messagesEndRef = useRef<HTMLDivElement>(null)
  const inputRef = useRef<HTMLTextAreaElement>(null)

  useEffect(() => {
    localStorage.setItem('meezan_role', 'magistrate')
    setRole('magistrate')

    getCase(caseId, 'magistrate', language)
      .then((data) => {
        setCaseNumber(language === 'ar' ? data.case_number_ar : data.case_number_en || data.case_number_ar)
      })
      .catch(console.error)

    setSuggestions(t.chat.defaultSuggestions)

    setMessages((prev) => {
      if (prev.length > 0) return prev
      return [
        {
          id: 'welcome',
          role: 'assistant',
          original_text: t.chat.welcome,
          original_lang: language,
          displayed_text: t.chat.welcome,
          timestamp: new Date(),
        },
      ]
    })
  }, [caseId])

  useEffect(() => {
    getCase(caseId, 'magistrate', language)
      .then((data) => {
        setCaseNumber(language === 'ar' ? data.case_number_ar : data.case_number_en || data.case_number_ar)
      })
      .catch(console.error)
  }, [caseId, language])

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  useEffect(() => {
    const updateDisplayed = async () => {
      const needTranslation: { id: string; text: string; itemIndex?: number; missingIndex?: number; missingField?: 'text' | 'doc' }[] = []

      setMessages((prev) =>
        prev.map((msg) => {
          if (msg.answer_items) {
            if (msg.original_lang === language) {
              return {
                ...msg,
                displayed_items: msg.answer_items.map((item) => item.text),
                displayed_missing: msg.missing_evidence || [],
              }
            }
            const cachedItems = language === 'ar' ? msg.translated_items_ar : msg.translated_items_en
            const cachedMissing = language === 'ar' ? msg.translated_missing_ar : msg.translated_missing_en
            if (cachedItems && cachedItems.length === msg.answer_items.length) {
              return { ...msg, displayed_items: cachedItems, displayed_missing: cachedMissing || [] }
            }
            msg.answer_items.forEach((item, idx) => {
              needTranslation.push({ id: msg.id, text: item.text, itemIndex: idx })
            })
            if (msg.missing_evidence && msg.missing_evidence.length > 0) {
              msg.missing_evidence.forEach((item, idx) => {
                needTranslation.push({ id: msg.id, text: item.text, missingIndex: idx, missingField: 'text' })
                needTranslation.push({ id: msg.id, text: item.suggested_document, missingIndex: idx, missingField: 'doc' })
              })
            }
            return msg
          }

          if (msg.original_lang === language) {
            return { ...msg, displayed_text: msg.original_text }
          }
          const cached = language === 'ar' ? msg.translated_text_ar : msg.translated_text_en
          if (cached) {
            return { ...msg, displayed_text: cached }
          }
          needTranslation.push({ id: msg.id, text: msg.original_text })
          return msg
        })
      )

      if (needTranslation.length === 0) return

      try {
        const response = await translateTexts(
          needTranslation.map((item) => item.text),
          language
        )
        const byMessage: Record<
          string,
          { text?: string; items?: string[]; missing?: { text: string; suggested_document: string }[] }
        > = {}
        needTranslation.forEach((item, idx) => {
          const translated = response.translations[idx]
          const entry = byMessage[item.id] || {}
          if (typeof item.itemIndex === 'number') {
            const items = entry.items ? [...entry.items] : []
            items[item.itemIndex] = translated
            entry.items = items
          } else if (typeof item.missingIndex === 'number') {
            const missing = entry.missing ? [...entry.missing] : []
            const current = missing[item.missingIndex] || { text: '', suggested_document: '' }
            if (item.missingField === 'doc') {
              current.suggested_document = translated
            } else {
              current.text = translated
            }
            missing[item.missingIndex] = current
            entry.missing = missing
          } else {
            entry.text = translated
          }
          byMessage[item.id] = entry
        })

        setMessages((prev) =>
          prev.map((msg) => {
            const entry = byMessage[msg.id]
            if (!entry) return msg
            if (msg.answer_items && entry.items) {
              if (language === 'ar') {
                return {
                  ...msg,
                  translated_items_ar: entry.items,
                  displayed_items: entry.items,
                  translated_missing_ar: entry.missing || msg.translated_missing_ar,
                  displayed_missing: entry.missing || msg.displayed_missing,
                }
              }
              return {
                ...msg,
                translated_items_en: entry.items,
                displayed_items: entry.items,
                translated_missing_en: entry.missing || msg.translated_missing_en,
                displayed_missing: entry.missing || msg.displayed_missing,
              }
            }
            if (entry.text) {
              if (language === 'ar') {
                return { ...msg, translated_text_ar: entry.text, displayed_text: entry.text }
              }
              return { ...msg, translated_text_en: entry.text, displayed_text: entry.text }
            }
            return msg
          })
        )
      } catch (error) {
        setMessages((prev) =>
          prev.map((msg) => {
            if (msg.original_lang === language) return msg
            if (msg.answer_items) {
              const cachedItems = language === 'ar' ? msg.translated_items_ar : msg.translated_items_en
              const cachedMissing = language === 'ar' ? msg.translated_missing_ar : msg.translated_missing_en
              if (cachedItems && cachedItems.length === msg.answer_items.length) {
                return { ...msg, displayed_items: cachedItems, displayed_missing: cachedMissing || [] }
              }
              return {
                ...msg,
                displayed_items: msg.answer_items.map(() => t.chat.translationFailed),
                displayed_missing: (msg.missing_evidence || []).map(() => ({
                  text: t.chat.translationFailed,
                  suggested_document: t.chat.translationFailed,
                })),
              }
            }
            const cached = language === 'ar' ? msg.translated_text_ar : msg.translated_text_en
            if (cached) return msg
            return { ...msg, displayed_text: t.chat.translationFailed }
          })
        )
        console.error(error)
      }
    }

    updateDisplayed()
  }, [language, t.chat.translationFailed])

  const handleLogout = () => {
    localStorage.removeItem('meezan_role')
    localStorage.removeItem('meezan_language')
    router.push('/login')
  }

  const handleLanguageChange = (lang: 'ar' | 'en') => {
    setLanguage(lang)
    setSuggestions(getI18n(lang).chat.defaultSuggestions)
  }

  const sendQuestion = async (text: string) => {
    if (!text.trim() || loading) return

    const userMessage: ChatMessage = {
      id: Date.now().toString(),
      role: 'user',
      original_text: text,
      original_lang: language,
      displayed_text: text,
      timestamp: new Date(),
    }

    setMessages((prev) => [...prev, userMessage])
    setLoading(true)

    try {
      const response: ChatResponse = await chat(caseId, text, role, language)
      const answerItems = asList<{ text?: string; citations?: Citation[] }>(response.answer).map((item) => ({
        text: asString(item?.text, t.chat.noAnswerText),
        citations: item?.citations || [],
      }))
      const missingEvidence = asList<{ text?: string; suggested_document?: string }>(response.missing_evidence).map(
        (item) => ({
          text: asString(item?.text, t.case.notFoundInDocs),
          suggested_document: asString(item?.suggested_document, ''),
        })
      )
      const answerText = answerItems.length > 0 ? answerItems.map((item) => item.text).join('\n') : t.chat.noAnswerText
      const assistantMessage: ChatMessage = {
        id: (Date.now() + 1).toString(),
        role: 'assistant',
        original_text: answerText,
        original_lang: language,
        displayed_text: answerText,
        answer_items: answerItems,
        displayed_items: answerItems.map((item) => item.text),
        missing_evidence: missingEvidence,
        timestamp: new Date(),
      }
      setMessages((prev) => [...prev, assistantMessage])
      
      // Update suggested questions from API response
      if (response.suggested_questions && response.suggested_questions.length > 0) {
        setSuggestions(response.suggested_questions)
      }
    } catch (error) {
      const errorMessage: ChatMessage = {
        id: (Date.now() + 1).toString(),
        role: 'assistant',
        original_text: t.chat.errorMessage,
        original_lang: language,
        displayed_text: t.chat.errorMessage,
        timestamp: new Date(),
      }
      setMessages((prev) => [...prev, errorMessage])
      console.error(error)
    } finally {
      setLoading(false)
    }
  }

  const handleSendMessage = async () => {
    const text = inputValue
    setInputValue('')
    await sendQuestion(text)
  }

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSendMessage()
    }
  }

  const isRTL = language === 'ar'

  return (
    <div className="min-h-screen bg-gray-50 flex flex-col" dir={isRTL ? 'rtl' : 'ltr'}>
      <Header role={role} language={language} onLanguageChange={handleLanguageChange} onLogout={handleLogout} />

      <div className="bg-white border-b px-4 py-3">
        <div className="container mx-auto flex items-center justify-between">
          <div className="flex items-center gap-3">
            <Link href={`/case/${caseId}`}>
              <Button variant="ghost" size="sm">
                <ArrowRight className={`h-4 w-4 ${!isRTL && 'rotate-180'}`} />
                {t.chat.backToCase}
              </Button>
            </Link>
            <span className="text-gray-400">|</span>
            <h1 className="font-semibold text-gray-900">{t.chat.assistantTitle}</h1>
            <Badge variant="outline">{caseNumber}</Badge>
          </div>
        </div>
      </div>

      <div className="flex-1 overflow-hidden flex flex-col">
        <div className="flex-1 overflow-y-auto p-4">
          <div className="container mx-auto max-w-4xl space-y-4">
            {messages.map((message) => (
              <div
                key={message.id}
                className={`flex gap-3 ${message.role === 'user' ? 'justify-end' : 'justify-start'}`}
              >
                <div
                  className={`max-w-[80%] rounded-2xl px-4 py-3 ${
                    message.role === 'user' ? 'bg-emerald-700 text-white' : 'bg-white border border-gray-200'
                  }`}
                >
                  {message.role === 'assistant' ? (
                    <>
                      <AnswerItems
                        items={
                          message.displayed_items
                            ? message.displayed_items.map((text, idx) => ({
                                text,
                                citations: message.answer_items?.[idx]?.citations,
                              }))
                            : message.answer_items
                        }
                        emptyLabel={t.chat.noAnswerText}
                      />
                      {(message.displayed_missing || message.missing_evidence) &&
                        (message.displayed_missing || message.missing_evidence)!.length > 0 && (
                        <div className="mt-4 space-y-2 text-xs text-gray-500">
                          {(message.displayed_missing || message.missing_evidence)!.map((item, idx) => (
                            <div key={idx} className="flex gap-2">
                              <span className="text-amber-600">•</span>
                              <span>
                                {item.text} — {item.suggested_document}
                              </span>
                            </div>
                          ))}
                        </div>
                      )}
                    </>
                  ) : (
                    <p className="whitespace-pre-wrap text-white">{message.displayed_text}</p>
                  )}
                </div>

                {message.role === 'user' && (
                  <div className="h-8 w-8 rounded-full bg-gray-200 flex items-center justify-center flex-shrink-0">
                    <User className="h-4 w-4 text-gray-600" />
                  </div>
                )}
              </div>
            ))}

            {loading && (
              <div className="flex gap-3 justify-start">
                <div className="bg-white border border-gray-200 rounded-2xl px-4 py-3">
                  <div className="flex items-center gap-2 text-gray-500">
                    <Loader2 className="h-4 w-4 animate-spin" />
                    <span className="text-sm">{t.chat.searching}</span>
                  </div>
                </div>
              </div>
            )}

            <div ref={messagesEndRef} />
          </div>
        </div>

        {suggestions.length > 0 && (
          <div className="border-t bg-gray-50 p-4">
            <div className="container mx-auto max-w-4xl">
              <p className="text-sm text-gray-500 mb-3">{t.chat.suggestedQuestions}</p>
              <div className="flex flex-wrap gap-2">
                {suggestions.map((text, i) => (
                  <button
                    key={i}
                    onClick={() => sendQuestion(text)}
                    className="px-3 py-2 bg-white border border-gray-200 rounded-lg text-sm text-gray-700 hover:border-emerald-300 hover:bg-emerald-50 transition-colors"
                  >
                    {text}
                  </button>
                ))}
              </div>
            </div>
          </div>
        )}

        <div className="border-t bg-white p-4">
          <div className="container mx-auto max-w-4xl">
            <div className="flex gap-3">
              <textarea
                ref={inputRef}
                value={inputValue}
                onChange={(e) => setInputValue(e.target.value)}
                onKeyDown={handleKeyDown}
                placeholder={t.chat.inputPlaceholder}
                rows={1}
                className="flex-1 px-4 py-3 border border-gray-200 rounded-xl resize-none focus:outline-none focus:ring-2 focus:ring-emerald-500 focus:border-transparent"
              />
              <Button
                onClick={handleSendMessage}
                disabled={!inputValue.trim() || loading}
                className="h-12 w-12 rounded-xl bg-emerald-700 hover:bg-emerald-800"
              >
                {loading ? <Loader2 className="h-5 w-5 animate-spin" /> : <Send className={`h-5 w-5 ${isRTL && 'rotate-180'}`} />}
              </Button>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
