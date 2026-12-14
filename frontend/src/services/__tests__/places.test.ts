import { afterEach, describe, expect, it, vi } from 'vitest'
import { flightArc, mapPoint } from '../../lib/chinaMap.ts'
import { endpoint, resolvePlace } from '../placeSearch.ts'

afterEach(() => vi.unstubAllGlobals())

describe('地点选择与全国路线示意', () => {
  it('常用城市从已知坐标解析，不必请求高德', async () => {
    const fetcher = vi.fn()
    vi.stubGlobal('fetch', fetcher)
    const beijing = await resolvePlace(endpoint('北京市'), '出发地')
    expect(mapPoint(beijing.location)).toMatchObject({
      x: expect.closeTo(587, -1),
      y: expect.closeTo(288, -1),
    })
    expect(fetcher).not.toHaveBeenCalled()
  })

  it('重名地点不能自动代选', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => Response.json({ status: 'PASS', data: [{ name: '人民公园' }, { name: '人民公园' }] })))
    await expect(resolvePlace(endpoint('人民公园'), '目的地')).rejects.toThrow('请从下拉结果中选择目的地')
  })

  it('使用选点的投影坐标生成不同端点之间的曲线', () => {
    const departure = mapPoint({ longitude: 116.4074, latitude: 39.9042 })
    const arrival = mapPoint({ longitude: 110.496, latitude: 24.778 })
    expect(arrival.y).toBeGreaterThan(departure.y)
    expect(flightArc(departure, arrival)).toMatch(/^M .+ Q .+$/)
    expect(flightArc(arrival, arrival)).toBeNull()
  })
})
