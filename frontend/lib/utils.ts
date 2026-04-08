import { type ClassValue, clsx } from 'clsx'
import { twMerge } from 'tailwind-merge'

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs))
}

export function formatDate(date: string, locale: 'ar' | 'en' = 'ar'): string {
  const d = new Date(date);
  return d.toLocaleDateString(locale === 'ar' ? 'ar-AE' : 'en-US', {
    year: 'numeric',
    month: 'long',
    day: 'numeric',
  });
}

export function truncateText(text: string, maxLength: number): string {
  if (text.length <= maxLength) return text;
  return text.slice(0, maxLength) + '...';
}

export const roleLabels = {
  ar: {
    magistrate: 'قاضي',
    clerk: 'كاتب',
    admin: 'مدير النظام',
  },
  en: {
    magistrate: 'Magistrate',
    clerk: 'Clerk',
    admin: 'Admin',
  },
};

export const confidenceLabels = {
  ar: {
    low: 'منخفضة',
    medium: 'متوسطة',
    high: 'عالية',
  },
  en: {
    low: 'Low',
    medium: 'Medium',
    high: 'High',
  },
};

export const confidenceColors = {
  low: 'bg-red-100 text-red-800',
  medium: 'bg-yellow-100 text-yellow-800',
  high: 'bg-green-100 text-green-800',
};
