import { useState } from 'react'
import { landscapeArtwork } from '../lib/destinations.ts'
import type { TravelPhoto as Photo } from '../lib/travelPhotos.ts'

const imageUrl = (path: string) => `${import.meta.env.BASE_URL}images/${path}`

export function TravelPhoto({ photo, className = '', eager = false, preload = false, caption = true, fallback = true, decorative = false, sizes = '100vw', onReady }: {
  photo?: Photo; className?: string; eager?: boolean; preload?: boolean; caption?: boolean; fallback?: boolean; decorative?: boolean; sizes?: string
  onReady?: () => void
}) {
  const [failed, setFailed] = useState<string[]>([])
  const preferred = photo && !failed.includes(photo.src) ? photo : undefined
  const active = preferred ?? (fallback && !failed.includes(landscapeArtwork.src) ? landscapeArtwork : undefined)
  const responsive = active?.compact && active.width
    ? `${imageUrl(active.compact.src)} ${active.compact.width}w, ${imageUrl(active.src)} ${active.width}w` : undefined
  return <figure className={`travel-photo ${className}${active === landscapeArtwork ? ' artwork-photo' : ''}`}>
    {active && <img src={imageUrl(active.src)} alt={decorative ? '' : active.caption} draggable={decorative ? false : undefined} loading={eager || preload ? 'eager' : 'lazy'}
      decoding="async" fetchPriority={eager ? 'high' : 'auto'} style={{ objectPosition: active.focus }}
      srcSet={responsive} sizes={responsive ? sizes : undefined} onLoad={onReady} onError={() => setFailed(previous => [...previous, active.src])} />}
    {caption && active && <figcaption>{active.caption}</figcaption>}
  </figure>
}
