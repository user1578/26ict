import type { ApiMode } from '../services/client.ts'

const TRIP_PARAM = 'trip'
const LAST_TRIP = 'travelguard:last-trip'

export type Page = 'home' | 'explore' | 'guide'
const paths: Record<Page, string> = { home: '', explore: 'explore', guide: 'guide' }

export function readTripId(): string | null {
  return new URLSearchParams(window.location.search).get(TRIP_PARAM)
}

export function readPage(): Page {
  const path = window.location.pathname.slice(import.meta.env.BASE_URL.length).replace(/\/$/, '')
  if (path === paths.explore) return 'explore'
  if (path === paths.guide || readTripId()) return 'guide'
  return 'home'
}

export function pageUrl(page: Page, mode: ApiMode, tripId: string | null = null): string {
  const params = new URLSearchParams(window.location.search)
  if (page === 'guide' && tripId && mode === 'real') params.set(TRIP_PARAM, tripId)
  else params.delete(TRIP_PARAM)
  if (mode === 'mock') params.set('mode', 'mock')
  else params.delete('mode')
  const query = params.toString()
  return `${import.meta.env.BASE_URL}${paths[page]}${query ? `?${query}` : ''}`
}

export function lastTripId(): string | null {
  try { return localStorage.getItem(LAST_TRIP) }
  catch { return null }
}

export function rememberTripId(tripId: string) {
  try { localStorage.setItem(LAST_TRIP, tripId) }
  catch { /* The trip URL can still open the saved trip. */ }
}
