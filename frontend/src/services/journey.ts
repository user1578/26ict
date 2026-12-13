import { registerPlaces, type LonLat } from './dataset.ts'
import type { TravelPlan, Validation } from '../types.ts'
import type { Endpoint, MapPlace } from './placeSearch.ts'
import type { CalendarDay, Evidence, PlanningBundle, Recommendation, TransportMode } from './recommendations.ts'
import { addDays } from './time.ts'

export const MAX_TRAVEL_DAYS = 30
export const MAX_STOPS = 6
export const farePattern = /^\d+(\.\d{1,2})?$/
export const intercityModes = { rail: '火车 / 高铁', coach: '长途客车', driving: '驾车', other: '其他方式' } as const
export type IntercityMode = keyof typeof intercityModes

export interface FormStop {
  id: string
  endpoint: Endpoint
  days: string
  arrivalPlace: string
  departurePlace: string
}
export interface TransferFields {
  mode: IntercityMode | ''
  depart: string
  arrive: string
  cost: string
}
export interface FormLeg {
  key: string
  from: string
  to: string
  date: string
  earliestDeparture: string
}
interface JourneyPlace { name: string; city: string; location: LonLat }
export interface JourneyStop extends JourneyPlace { stop_id: string; days: number; arrival_place: string; departure_place: string
  lodging_poi_id?: string; lodging_name?: string }
interface TransferInput {
  from_id: string; to_id: string; mode: IntercityMode | null; departure_at: string | null; arrival_at: string | null; cost_cny: string | null
  paid_evidence_ref?: string | null
}
export interface JourneyInput {
  origin: JourneyPlace; stops: JourneyStop[]; start_date: string; end_date: string; round_trip: boolean; transfers: TransferInput[]
  party_size: number; budget_cny: string; other_costs_cny: string | null; keywords: string; allowed_modes: TransportMode[]
  max_walking_minutes_per_leg: number | null; stay_together: boolean
}
export interface JourneyLeg extends TransferInput {
  from_name: string; to_name: string; departure_place: string; arrival_place: string; on_date: string
  timing: 'provided' | 'map_estimate' | 'pending'; evidence: Evidence | null
}
export interface JourneySegment {
  stop_id: string; start_date: string; end_date: string; visit_start: string; visit_end: string
  budget_cny: string; planning: PlanningBundle | null; requires_return: boolean
  transfer_days: Pick<CalendarDay, 'date' | 'weather'>[]
}
export interface JourneyCandidate {
  profile: string; label: string; reason: string; selected: (string | null)[]
  known_cost_cny: string; known_local_cny: string; known_transfer_cny: string; cost_complete: boolean
  budget_exceeded: boolean; status: 'conflict' | 'review'
  validation: Validation; proposal_id?: string; agentarts_option_id?: string
}
export interface JourneyBundle {
  generator: 'rules-journey-v1'; agentarts_connected: boolean
  agentarts_status?: 'validated' | 'insufficient_evidence' | 'not_configured' | 'execution_failed' | 'no_usable_candidate' | 'needs_verification'
  input: JourneyInput; transfers: JourneyLeg[]; segments: JourneySegment[]; candidates: JourneyCandidate[]
}

export interface JourneyReplan {
  affected_stop_ids: string[]
  candidates: Pick<JourneyCandidate, 'validation' | 'proposal_id' | 'agentarts_option_id'>[]
}

export interface JourneySnapshot {
  input: JourneyInput
  transfers: JourneyLeg[]
  sections: { stop_id: string; activity_ids: string[]; days: Recommendation['days'] }[]
  source: 'rules' | 'agentarts'
}

export function registerJourneyPlaces(plans: TravelPlan[]) {
  for (const plan of plans) {
    registerPlaces(plan.journey?.sections.flatMap(section => section.days.flatMap(day => day.place ? [day.place] : [])) ?? [])
  }
}

export function stopWithPlace(stop: FormStop, value: Endpoint): FormStop {
  const previous = stop.endpoint.place
  const next = value.place
  const changed = previous?.name !== next?.name || previous?.location.longitude !== next?.location.longitude
    || previous?.location.latitude !== next?.location.latitude
  const anchor = value.place?.station ?? value.place?.name ?? ''
  return { ...stop, endpoint: value, ...(changed ? { arrivalPlace: anchor, departurePlace: anchor } : {}) }
}

export function journeyPlace(place: MapPlace): JourneyPlace {
  return { name: place.name, city: place.planning_city, location: place.location }
}

const plannedDays = (stop: FormStop) => /^[1-9]\d*$/.test(stop.days) && Number(stop.days) <= MAX_TRAVEL_DAYS ? Number(stop.days) : 0

export function journeyDates(start: string, stops: FormStop[]) {
  const duration = stops.reduce((sum, stop) => sum + plannedDays(stop), 0)
  const valid = stops.every(stop => plannedDays(stop) > 0) && duration <= MAX_TRAVEL_DAYS && !!start
  return { duration, valid, end: valid ? addDays(start, duration - 1) : '' }
}

export function formLegs(startDate: string, stops: FormStop[], roundTrip: boolean, originName: string): FormLeg[] {
  if (!journeyDates(startDate, stops).valid) return []
  let date = startDate
  let fromId = 'origin'
  let from = originName || '出发地'
  let earliestDeparture = startDate
  const legs: FormLeg[] = []
  stops.forEach((stop, index) => {
    const name = stop.endpoint.text || `第 ${index + 1} 站`
    legs.push({ key: `${fromId}:${stop.id}`, from, to: name, date, earliestDeparture })
    earliestDeparture = addDays(date, plannedDays(stop) - 1)
    date = addDays(earliestDeparture, 1)
    fromId = stop.id
    from = name
  })
  if (roundTrip) legs.push({ key: `${fromId}:return`, from, to: originName || '出发地', date: earliestDeparture, earliestDeparture })
  return legs
}

export function transferInput(legs: FormLeg[], values: Record<string, TransferFields>): TransferInput[] {
  return legs.flatMap(leg => {
    const fields = values[leg.key]
    if (!fields || !Object.values(fields).some(Boolean)) return []
    const [from_id, to_id] = leg.key.split(':') as [string, string]
    const span = `${leg.from}到${leg.to}`
    const departureDate = fields.depart.slice(0, 10)
    if (departureDate && (departureDate < leg.earliestDeparture || departureDate > leg.date)) {
      throw new Error(`${span}的出发日期请填在 ${leg.earliestDeparture} 至 ${leg.date} 之间。`)
    }
    if (fields.arrive && fields.arrive.slice(0, 10) !== leg.date) throw new Error(`${span}的抵达日期应为 ${leg.date}。`)
    if (fields.depart && fields.arrive && fields.depart >= fields.arrive) throw new Error(`${span}的出发时间须早于抵达时间。`)
    const local = (value: string) => value ? `${value}:00+08:00` : null
    if (fields.cost && !farePattern.test(fields.cost)) throw new Error(`${span}的交通费用须为非负金额，最多两位小数。`)
    return [{ from_id, to_id, mode: fields.mode || null, departure_at: local(fields.depart), arrival_at: local(fields.arrive), cost_cny: fields.cost || null }]
  })
}

export async function recommendJourney(input: JourneyInput): Promise<JourneyBundle> {
  const response = await fetch('/api/journeys/recommendations', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(input),
  })
  if (!response.ok) {
    if (response.status === 422) {
      const problem = await response.json() as { detail?: Array<{ msg: string }> }
      const message = problem.detail?.[0]?.msg.replace(/^Value error, /, '')
      if (message && /[\u3400-\u9fff]/.test(message)) throw new Error(message)
      throw new Error('请检查各站天数、出行时间和预算。')
    }
    throw new Error('多城路线暂时查不到，请稍后再试。')
  }
  return response.json() as Promise<JourneyBundle>
}
