import type { Validation } from '../types.ts'
import { travelerMessage } from '../lib/labels.ts'

export interface ValidationIssue {
  path: string
  message: string
}

/** 统一错误类型：真实后端与本地 mock 共用，App 只认 code / validation / issues。 */
export class ApiError extends Error {
  readonly status: number
  readonly code: string
  readonly validation?: Validation
  readonly issues?: ValidationIssue[]

  constructor(
    status: number,
    code: string,
    message: string,
    options: { validation?: Validation; issues?: ValidationIssue[] } = {},
  ) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.validation = options.validation
    this.issues = options.issues
  }
}

export function describeApiError(error: unknown): string {
  const retry = '这次操作未能完成，请稍后再试。'
  if (error instanceof ApiError) {
    if (error.issues && error.issues.length > 0) {
      const fields: Record<string, string> = {
        city: '目的地', origin_city: '出发地', start_date: '出发日期', end_date: '返回日期',
        party_size: '同行人数', budget_cny: '预算', max_walking_minutes_per_leg: '步行时长',
        arrival_station: '抵达地点', return_station: '返程地点', arrival_time: '抵达时间',
        return_time: '返程截止时间', effective_at: '变动开始时间', earliest_start_at: '最早出发时间',
      }
      const inputs = new Set(error.issues.flatMap(issue => issue.path.split('.').flatMap(part =>
        Object.hasOwn(fields, part) ? [fields[part]!] : [])))
      return inputs.size ? `请检查${[...inputs].join('、')}后再试。` : '有些行程资料不完整，请核对日期、地点和偏好后再试。'
    }
    if (error.code === 'revision_conflict') {
      return '这趟行程已有更新，请查看最新安排后再操作。'
    }
    if (error.code === 'verification_blocked') {
      return '还有条件需要核对。解决下方提醒后即可确认行程。'
    }
    if (error.status === 0 || error.status >= 500) return '暂时无法连接行程服务，请稍后再试。'
    if (error.status === 401 || error.status === 403) return '暂时无法访问这项服务，请检查访问权限后再试。'
    return travelerMessage(error.message, retry)
  }
  if (error instanceof Error) {
    return travelerMessage(error.message, retry)
  }
  return retry
}
