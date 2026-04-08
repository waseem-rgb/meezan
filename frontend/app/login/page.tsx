'use client'

import React, { useEffect, useState } from 'react'
import { useRouter } from 'next/navigation'
import { useLanguage } from '@/lib/useLanguage'
import { getI18n } from '@/lib/i18n'

export default function LoginPage() {
  const router = useRouter()
  const { language, setLanguage } = useLanguage('ar')
  const t = getI18n(language)
  const isRTL = language === 'ar'
  const [mounted, setMounted] = useState(false)

  useEffect(() => {
    setMounted(true)
  }, [])

  const handleLogin = () => {
    localStorage.setItem('meezan_role', 'magistrate')
    router.push('/dashboard')
  }

  const toggleLanguage = () => {
    const newLang = language === 'ar' ? 'en' : 'ar'
    setLanguage(newLang)
  }

  // Prevent hydration mismatch by not rendering until client-side
  if (!mounted) {
    return (
      <div className="min-h-screen bg-gradient-to-br from-emerald-900 via-emerald-800 to-emerald-900" />
    )
  }

  return (
    <div className="min-h-screen bg-gradient-to-br from-emerald-900 via-emerald-800 to-emerald-900" dir={isRTL ? 'rtl' : 'ltr'}>
      <div className="container mx-auto px-4 py-8">
        <div className="flex justify-end mb-8">
          <button
            onClick={toggleLanguage}
            className="px-4 py-2 bg-white/10 text-white rounded-lg hover:bg-white/20 transition"
          >
            {t.login.toggleLanguage}
          </button>
        </div>

        <div className="max-w-4xl mx-auto">
          <div className="text-center mb-12">
            <h1 className="text-4xl font-bold text-white mb-4">{t.login.systemName}</h1>
            <p className="text-emerald-100 text-lg">{t.login.systemTagline}</p>
          </div>

          <div className="bg-white/95 backdrop-blur rounded-2xl shadow-2xl p-8">
            <h2 className="text-2xl font-semibold text-gray-900 mb-6">{t.login.enterAs}</h2>

            <div className="grid md:grid-cols-2 gap-6">
              <div className="p-6 border border-emerald-200 rounded-xl bg-emerald-50">
                <h3 className="text-lg font-semibold text-emerald-900 mb-2">{t.login.roleTitle}</h3>
                <p className="text-emerald-700 text-sm">{t.login.roleDesc}</p>
              </div>
            </div>

            <div className="mt-8 flex justify-center">
              <button
                onClick={handleLogin}
                className="px-8 py-3 bg-emerald-700 text-white rounded-xl hover:bg-emerald-800 transition font-medium"
              >
                {t.login.enterButton}
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
