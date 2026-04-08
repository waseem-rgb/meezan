'use client'

import React from 'react'
import Link from 'next/link'
import { usePathname } from 'next/navigation'
import { Scale, LogOut, User, Home, Settings } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'
import { getI18n, getRoleLabel } from '@/lib/i18n'
import type { Role, Language } from '@/lib/api'

interface HeaderProps {
  role: Role
  language: Language
  onLanguageChange: (lang: Language) => void
  onLogout: () => void
}

export function Header({ role, language, onLanguageChange, onLogout }: HeaderProps) {
  const pathname = usePathname()
  const isRTL = language === 'ar'
  const t = getI18n(language)

  return (
    <header className="bg-white border-b sticky top-0 z-40" dir={isRTL ? 'rtl' : 'ltr'}>
      <div className="container mx-auto px-4">
        <div className="flex items-center justify-between h-16">
          <Link href="/dashboard" className="flex items-center gap-3">
            <div className="h-10 w-10 rounded-lg bg-emerald-700 flex items-center justify-center">
              <Scale className="h-6 w-6 text-white" />
            </div>
            <div>
              <h1 className="font-bold text-gray-900 text-lg">{t.header.appName}</h1>
              <p className="text-xs text-gray-500">{t.header.appTagline}</p>
            </div>
          </Link>

          <nav className="hidden md:flex items-center gap-1">
            <Link href="/dashboard">
              <Button variant={pathname === '/dashboard' ? 'secondary' : 'ghost'} size="sm" className="gap-2">
                <Home className="h-4 w-4" />
                {t.header.navCases}
              </Button>
            </Link>
            {role === 'admin' && (
              <Link href="/admin">
                <Button variant={pathname === '/admin' ? 'secondary' : 'ghost'} size="sm" className="gap-2">
                  <Settings className="h-4 w-4" />
                  {t.header.navAdmin}
                </Button>
              </Link>
            )}
          </nav>

          <div className="flex items-center gap-3">
            <div className="flex items-center bg-gray-100 rounded-full p-0.5">
              <button
                onClick={() => onLanguageChange('ar')}
                className={cn(
                  'px-3 py-1.5 rounded-full text-sm transition-all',
                  language === 'ar' ? 'bg-white shadow text-gray-900' : 'text-gray-600 hover:text-gray-900'
                )}
              >
                {t.header.langArabic}
              </button>
              <button
                onClick={() => onLanguageChange('en')}
                className={cn(
                  'px-3 py-1.5 rounded-full text-sm transition-all',
                  language === 'en' ? 'bg-white shadow text-gray-900' : 'text-gray-600 hover:text-gray-900'
                )}
              >
                {t.header.langEnglish}
              </button>
            </div>

            <div className="flex items-center gap-2 px-3 py-1.5 bg-gray-50 rounded-full">
              <User className="h-4 w-4 text-gray-500" />
              <span className="text-sm font-medium text-gray-700">{getRoleLabel(language, role)}</span>
            </div>

            <Button variant="ghost" size="icon" onClick={onLogout} className="text-gray-500 hover:text-gray-700">
              <LogOut className="h-4 w-4" />
            </Button>
          </div>
        </div>
      </div>
    </header>
  )
}
