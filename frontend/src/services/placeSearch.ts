import type { LonLat } from './dataset.ts'
import type { ToolResult } from './recommendations.ts'

export interface MapPlace {
  name: string
  planning_city: string
  location: LonLat
  kind: 'area' | 'place' | 'region'
  district?: string | null
  address?: string | null
  station?: string
  mapLabel?: boolean
}

export interface Endpoint {
  text: string
  place: MapPlace | null
}

// City centres for starting a search before asking the map service for a specific address.
const cities = [
  ['北京', 116.4074, 39.9042, '北京站', true], ['上海', 121.4737, 31.2304, '上海站', true],
  ['杭州', 120.1551, 30.2741, '杭州站', true], ['南京', 118.7969, 32.0603, '南京站', false],
  ['武汉', 114.3055, 30.5928, '武汉站', true], ['成都', 104.0665, 30.5728, '成都东站', true],
  ['西安', 108.9398, 34.3416, '西安站', true], ['广州', 113.2644, 23.1291, '广州站', true],
  ['桂林', 110.2902, 25.2736, '桂林站', true], ['昆明', 102.8329, 24.8801, '昆明站', true],
  ['南昌', 115.8582, 28.6829, '南昌站', false], ['重庆', 106.5516, 29.5630, '重庆北站', false],
  ['兰州', 103.8343, 36.0611, '兰州站', true], ['乌鲁木齐', 87.6168, 43.8256, '乌鲁木齐站', true],
  ['拉萨', 91.1322, 29.6604, '拉萨站', true], ['哈尔滨', 126.535, 45.8038, '哈尔滨站', true],
  ['黄山', 118.3375, 29.7147, '黄山北站', false], ['景德镇', 117.1784, 29.2688, '景德镇北站', false],
  ['厦门', 118.08891, 24.479627, '厦门站', false], ['丽江', 100.225936, 26.855165, '丽江站', false],
  ['敦煌', 94.66201, 40.142141, '敦煌站', false],
] as const

export const popularPlaces: MapPlace[] = cities.map(([name, longitude, latitude, station, mapLabel]) => ({
  name, planning_city: name, kind: 'area', location: { longitude, latitude }, station, mapLabel,
}))

function cityKey(value: string): string {
  return value.trim().replace(/市$/, '')
}

export function popularPlace(value: string): MapPlace | undefined {
  return popularPlaces.find(place => place.name === cityKey(value))
}

export function endpoint(value: string): Endpoint {
  return { text: value, place: popularPlace(value) ?? null }
}

export async function searchPlaces(query: string, signal?: AbortSignal): Promise<MapPlace[]> {
  const params = new URLSearchParams({ q: query.trim() })
  const response = await fetch(`/api/guide/places?${params}`, { signal })
  if (!response.ok) throw new Error('暂时无法搜索地点，请稍后再试。')
  const result = await response.json() as ToolResult<MapPlace[]>
  if (result.status !== 'PASS') throw new Error('高德地点搜索暂不可用，可先选择常用城市。')
  return result.data ?? []
}

export async function resolvePlace(selection: Endpoint, label: string): Promise<MapPlace> {
  const known = selection.place ?? popularPlace(selection.text)
  if (known?.kind === 'region') throw new Error(`请从${known.name}选一个城市、区县或具体地点作为${label}。`)
  if (known) return known
  const results = await searchPlaces(selection.text)
  const exact = results.filter(place => cityKey(place.name) === cityKey(selection.text))
  if (exact.length === 1 && exact[0]?.kind !== 'region') return exact[0]!
  throw new Error(results.length ? `请从下拉结果中选择${label}，以便确认位置。` : `没有找到${label}，请试试完整的城市、区县或地点名。`)
}
