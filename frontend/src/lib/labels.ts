import type { CheckStatus } from '../types.ts'

const checkLabels: Record<string, string> = {
  time_check: '时间冲突',
  opening_check: '开放状态',
  booking_check: '预约要求',
  budget_check: '预算',
  walking_check: '步行强度',
  return_check: '返程截止',
  return_timeline_check: '返程时间线',
  state_check: '已锁定的安排',
  evidence_check: '行程资料',
  financial_state_check: '已发生的费用',
  locked_evidence_check: '已锁定安排的资料',
  booking_state_check: '预约状态',
  recommendation_risk: '行程风险',
  recommendation_data: '路线与费用资料',
  recommendation_weather: '天气待核实事项',
}

export function checkLabel(name: string): string {
  if (name.startsWith('event:')) return name.endsWith(':evidence') ? '变动信息' : '行程变动'
  return Object.hasOwn(checkLabels, name) ? checkLabels[name]! : '行程条件'
}

const statusLabels: Record<CheckStatus, string> = {
  PASS: '已核对', FAIL: '需要调整', UNKNOWN: '待确认', NOT_APPLICABLE: '无此要求',
}

export function checkStatusText(status: CheckStatus): string {
  return statusLabels[status] ?? '待确认'
}

export function travelerMessage(value: string, fallback: string): string {
  const readable = value
    .replace(/\b(?:amap|event|simulation):[\w.:-]+/gu, '相关记录')
    .replace(/\b(?:HTTP\s*\d{3}|X-Tool-Key|GCJ-02|WGS84)\b/gu, '')
    .replace(/\b(?:PASS|FAIL|UNKNOWN|NOT_APPLICABLE)\b/gu, status => checkStatusText(status as CheckStatus))
    .replace(/\b[a-z][a-z0-9]*(?:_[a-z0-9]+)+\b/giu, checkLabel)
    .replace(/^Value error,\s*/u, '')
    .trim()
  return /\p{Script=Han}/u.test(readable) ? readable : fallback
}

export function checkTone(status: CheckStatus): 'pass' | 'fail' | 'unknown' | 'neutral' {
  if (status === 'PASS') return 'pass'
  if (status === 'FAIL') return 'fail'
  if (status === 'UNKNOWN') return 'unknown'
  return 'neutral'
}
