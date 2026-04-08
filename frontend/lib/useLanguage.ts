import { useCallback, useEffect, useState } from 'react'
import { DEFAULT_LANGUAGE, type Language } from '@/lib/api'
import { getI18n } from '@/lib/i18n'

const STORAGE_KEY = 'meezan_language'

export function applyLanguage(lang: Language) {
  if (typeof document === 'undefined') return
  document.documentElement.lang = lang
  document.documentElement.dir = lang === 'ar' ? 'rtl' : 'ltr'
  document.body.classList.toggle('font-arabic', lang === 'ar')
  document.body.classList.toggle('font-latin', lang === 'en')
  const t = getI18n(lang)
  const metaInfo = (t as { meta?: { title?: string; description?: string } }).meta
  if (metaInfo?.title) {
    document.title = metaInfo.title
  }
  const meta = document.querySelector('meta[name=\"description\"]')
  if (meta) {
    meta.setAttribute('content', metaInfo?.description || '')
  }
}

export function readStoredLanguage(): Language {
  if (typeof window === 'undefined') return DEFAULT_LANGUAGE
  const stored = window.localStorage.getItem(STORAGE_KEY) as Language | null
  return stored || DEFAULT_LANGUAGE
}

export function useLanguage(initial?: Language) {
  const [language, setLanguageState] = useState<Language>(initial || DEFAULT_LANGUAGE)

  useEffect(() => {
    const stored = readStoredLanguage()
    setLanguageState(stored)
    window.localStorage.setItem(STORAGE_KEY, stored)
    applyLanguage(stored)
  }, [])

  const setLanguage = useCallback((lang: Language) => {
    setLanguageState(lang)
    if (typeof window !== 'undefined') {
      window.localStorage.setItem(STORAGE_KEY, lang)
    }
    applyLanguage(lang)
  }, [])

  return { language, setLanguage }
}
