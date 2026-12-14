import type { LonLat } from '../services/dataset.ts'

export const mapSize = { width: 960, height: 678.5 }
export const mapSource = 'http://bzdt.ch.mnr.gov.cn/browse.html?picId=4o28b0625501ad13015501ad2bfc0135'
export type Point = { x: number; y: number }
export type MapView = Point & { zoom: number }
export const countryView: MapView = { x: mapSize.width / 2, y: mapSize.height / 2, zoom: 1 }

export function constrainView(view: MapView): MapView {
  const zoom = Math.min(5, Math.max(1, view.zoom))
  const halfX = mapSize.width / (2 * zoom)
  const halfY = mapSize.height / (2 * zoom)
  return { zoom, x: Math.min(mapSize.width - halfX, Math.max(halfX, view.x)),
    y: Math.min(mapSize.height - halfY, Math.max(halfY, view.y)) }
}

export function fitView(points: Point[]): MapView {
  if (!points.length) return countryView
  const [minX, maxX] = [Math.min(...points.map(p => p.x)), Math.max(...points.map(p => p.x))]
  const [minY, maxY] = [Math.min(...points.map(p => p.y)), Math.max(...points.map(p => p.y))]
  return constrainView({ x: (minX + maxX) / 2, y: (minY + maxY) / 2,
    zoom: Math.min(3.65, mapSize.width / (maxX - minX + 175), mapSize.height / (maxY - minY + 145)) })
}

export function zoomAt(view: MapView, point: Point, nextZoom: number): MapView {
  const zoom = Math.max(1, Math.min(5, nextZoom))
  const ratio = 1 / view.zoom - 1 / zoom
  return constrainView({ zoom, x: view.x + (point.x - countryView.x) * ratio, y: view.y + (point.y - countryView.y) * ratio })
}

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
  return `M ${origin.x} ${origin.y} Q ${(origin.x + destination.x) / 2 + dy / distance * rise} ${(origin.y + destination.y) / 2 - dx / distance * rise} ${destination.x} ${destination.y}`
}
