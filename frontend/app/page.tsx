'use client'

import { useEffect } from 'react'
import { useRouter } from 'next/navigation'
import { useLanguage } from '@/lib/useLanguage'

export default function HomePage() {
  const router = useRouter()
  const { language, setLanguage } = useLanguage()

  useEffect(() => {
    const savedRole = localStorage.getItem('meezan_role')
    if (!savedRole) {
      localStorage.setItem('meezan_role', 'magistrate')
    }
    if (!language) {
      setLanguage('ar')
    }
    router.replace('/dashboard')
  }, [router, language, setLanguage])

  return null
}
