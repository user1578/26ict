import type { LonLat } from '../services/dataset.ts'

export const mapSize = { width: 960, height: 678.5 }
export const mapSource = 'http://bzdt.ch.mnr.gov.cn/browse.html?picId=4o28b0625501ad13015501ad2bfc0135'

// Approximate equal-area conic registration to the sheet's reference cities. The
// original raster stays intact. Marks show national-scale location, not navigation.
export function mapPoint({ longitude, latitude }: LonLat) {
  const radians = Math.PI / 180
  const cone = 0.5569217121
  const radius = Math.sqrt(1.2876062385 - 2 * cone * Math.sin(latitude * radians))
  const angle = cone * (longitude - 109.8) * radians
  return { x: 509.3874 + 1629.86 * radius * Math.sin(angle), y: -942.9939 + 1629.86 * radius * Math.cos(angle) }
}

export function flightArc(origin: ReturnType<typeof mapPoint>, destination: ReturnType<typeof mapPoint>): string | null {
  const dx = destination.x - origin.x
  const dy = destination.y - origin.y
  const distance = Math.hypot(dx, dy)
  if (distance < 0.1) return null
  const rise = Math.min(100, Math.max(8, distance * 0.23))
  return `M ${origin.x} ${origin.y} Q ${(origin.x + destination.x) / 2} ${(origin.y + destination.y) / 2 - rise} ${destination.x} ${destination.y}`
}
