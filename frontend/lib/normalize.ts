export const DEFAULT_NOT_FOUND = 'Not found in provided documents.'

export function asText(value: unknown, fallback: string = DEFAULT_NOT_FOUND): string {
  if (typeof value === 'string') return value
  if (value && typeof value === 'object' && 'text' in value) {
    const text = (value as { text?: unknown }).text
    if (typeof text === 'string' && text.trim().length > 0) return text
  }
  return fallback
}

export function asList<T>(value: unknown): T[] {
  if (Array.isArray(value)) return value as T[]
  if (value && typeof value === 'object') return [value as T]
  return []
}

export function asString(value: unknown, fallback = ''): string {
  if (typeof value === 'string') return value
  return fallback
}
