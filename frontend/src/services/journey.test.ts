import { describe, expect, it } from 'vitest'
import { countryView, fitView, mapPoint, zoomAt } from '../lib/chinaMap.ts'
import { formLegs, journeyDates, transferInput, type FormStop } from './journey.ts'
import { endpoint, popularPlace } from './placeSearch.ts'

function stop(id: string, text: string, days: string): FormStop {
  return { id, endpoint: endpoint(text), days, arrivalPlace: `${text}站`, departurePlace: `${text}站` }
}

describe('journey dates and transport', () => {
  const stops = [stop('hangzhou', '杭州', '7'), stop('huangshan', '黄山', '9'), stop('jingdezhen', '景德镇', '14')]

  it('allocates a thirty-day trip across the year boundary', () => {
    const start = '2026-12-20'
    expect(journeyDates(start, stops)).toEqual({ duration: 30, valid: true, end: '2027-01-18' })
    const legs = formLegs(start, stops, true, '上海')
    expect(legs.map(leg => [leg.from, leg.to, leg.date])).toEqual([
      ['上海', '杭州', '2026-12-20'], ['杭州', '黄山', '2026-12-27'], ['黄山', '景德镇', '2027-01-05'],
      ['景德镇', '上海', '2027-01-18'],
    ])
    expect(legs[2]?.earliestDeparture).toBe('2027-01-04')
  })

  it('drops transfer facts for pairs whose order has changed and preserves explicit zero fares', () => {
    const legs = formLegs('2026-12-20', [stops[1]!, stops[0]!], false, '上海')
    const rail = { mode: 'rail', depart: '2026-12-20T08:00', arrive: '2026-12-20T11:00', cost: '0.00' } as const
    expect(transferInput(legs, { 'origin:hangzhou': rail, 'origin:huangshan': rail })).toEqual([
      { from_id: 'origin', to_id: 'huangshan', mode: 'rail', departure_at: '2026-12-20T08:00:00+08:00',
        arrival_at: '2026-12-20T11:00:00+08:00', cost_cny: '0.00' },
    ])
    expect(journeyDates('2026-12-20', [...stops, stop('extra', '南京', '1')]).valid).toBe(false)
  })

  it('asks for a new arrival date when a preceding stay changes', () => {
    const legs = formLegs('2026-12-20', [{ ...stops[0]!, days: '8' }, stops[1]!], false, '上海')
    expect(() => transferInput(legs, { 'hangzhou:huangshan': { mode: 'rail', depart: '2026-12-27T22:00',
      arrive: '2026-12-27T23:30', cost: '' } })).toThrow('抵达日期应为 2026-12-28')
  })
})

it('keeps direction and limits while zooming the national sheet to the whole route', () => {
  const points = ['上海', '杭州', '黄山', '景德镇'].map(city => mapPoint(popularPlace(city)!.location))
  expect(points[0]!.x).toBeGreaterThan(points[3]!.x)
  const fit = fitView(points)
  expect(fit.zoom).toBeGreaterThan(1)
  for (const point of points) {
    expect(Math.abs((point.x - fit.x) * fit.zoom)).toBeLessThan(countryView.x)
    expect(Math.abs((point.y - fit.y) * fit.zoom)).toBeLessThan(countryView.y)
  }
  expect(zoomAt(fit, points[1]!, 10).zoom).toBe(5)
  expect(zoomAt(fit, points[1]!, .1)).toEqual(countryView)
})
