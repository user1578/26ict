import { describe, expect, it } from 'vitest'
import { ApiError, describeApiError } from '../services/apiError.ts'
import { destinationPreviewPhoto, destinationProfile } from './destinations.ts'
import { checkLabel, travelerMessage } from './labels.ts'
import { attractionPhoto, provincePhotos, travelPhotos } from './travelPhotos.ts'

describe('旅行图片的地点标注', () => {
  it('优先显示本城图片，并明确标注同省配图', () => {
    expect(destinationProfile('杭州市').banner).toBe(travelPhotos.hangzhou)
    const fallback = destinationProfile('合肥市').banner
    expect(fallback?.src).toBe(provincePhotos.安徽.banner.src)
    expect(fallback?.caption).toBe('同省风景 · 安徽 · 徽州水乡')
    expect(destinationProfile('某街道', '广西壮族自治区桂林市某街道').banner?.src).toBe(travelPhotos.longji.src)
    expect(destinationProfile('地点待定').banner).toBeUndefined()
  })

  it('只在同城地点名称匹配时展示景点照片', () => {
    expect(attractionPhoto('杭州市', '灵隐寺')).toBe(travelPhotos.lingyin)
    expect(attractionPhoto('杭州市', '灵隐寺停车场')).toBeUndefined()
    expect(attractionPhoto('北京', '灵隐寺')).toBeUndefined()
    expect(destinationPreviewPhoto('北京', '天坛公园')).toBe(travelPhotos.templeOfHeaven)
  })

  it('每个素材路径唯一，小屏图宽度小于原幅', () => {
    const paths = Object.values(travelPhotos).flatMap(photo => [photo.src, ...(photo.compact ? [photo.compact.src] : [])])
    expect(new Set(paths).size).toBe(paths.length)
    for (const photo of Object.values(travelPhotos)) {
      if (photo.compact) expect(photo.compact.width).toBeLessThan(photo.width!)
    }
  })
})

describe('面向旅行者的行程反馈', () => {
  it('保留提醒的含义并转换内部状态和编号', () => {
    expect(checkLabel('event:closure_18:evidence')).toBe('变动信息')
    expect(checkLabel('new_agent_check')).toBe('行程条件')
    const warning = travelerMessage('recommendation_risk: UNKNOWN，仍需核对返程时间', '待确认')
    expect(warning).toContain('待确认')
    expect(warning).toContain('仍需核对返程时间')
    expect(warning).not.toMatch(/recommendation_risk|UNKNOWN/)
  })

  it('输入错误显示表单用语，不暴露响应正文中的字段和服务信息', () => {
    const invalid = new ApiError(422, 'validation_error', 'invalid', { issues: [{ path: 'body.end_date', message: 'Input should be a date' }] })
    expect(describeApiError(invalid)).toBe('请检查返回日期后再试。')
    const unavailable = new ApiError(503, 'tool_error', 'X-Tool-Key is missing')
    expect(describeApiError(unavailable)).toBe('暂时无法连接行程服务，请稍后再试。')
    const blocked = new ApiError(422, 'verification_blocked', 'UNKNOWN')
    expect(describeApiError(blocked)).toContain('还有条件需要核对')
  })
})
