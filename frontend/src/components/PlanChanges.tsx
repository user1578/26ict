import { poiName } from '../services/dataset.ts'
import { formatCny } from '../services/money.ts'
import { summarizePlanChange } from '../services/planner.ts'
import { formatDateTime } from '../services/time.ts'
import type { Activity, TravelPlan } from '../types.ts'

const activityName = (activity: Activity) => {
  const name = poiName(activity.poi_id)
  return name === activity.poi_id ? '地点名称待恢复' : name
}

export function PlanChanges({ base, proposal }: { base: TravelPlan; proposal: TravelPlan }) {
  const diff = summarizePlanChange(base, proposal)
  const changed = new Set(diff.changed)
  const added = new Set(diff.added)
  const removed = new Set(diff.removed)
  const kept = base.activities.filter(activity => !changed.has(activity.id) && !removed.has(activity.id))
  const byId = new Map(base.activities.map(activity => [activity.id, activity]))

  return <div className="plan-changes">
    <p><strong>保留 {kept.length} 项 · 调整 {changed.size} 项 · 新增 {added.size} 项 · 移除 {removed.size} 项</strong></p>
    {kept.length > 0 && <p>继续按原计划 · {kept.map(activityName).join('、')}</p>}
    {(changed.size > 0 || added.size > 0 || removed.size > 0) && <ul>
      {proposal.activities.filter(activity => changed.has(activity.id) || added.has(activity.id)).map(activity => {
        const original = byId.get(activity.id)
        const name = activityName(activity)
        const start = formatDateTime(activity.start_at)
        if (!original) return <li key={activity.id}>新增 {name} · {start}</li>
        if (original.poi_id !== activity.poi_id) return <li key={activity.id}>{activityName(original)}换为{name} · {start}</li>
        if (Date.parse(original.start_at) !== Date.parse(activity.start_at) || Date.parse(original.end_at) !== Date.parse(activity.end_at)) {
          return <li key={activity.id}>{name}改到 {start}–{formatDateTime(activity.end_at)}</li>
        }
        return <li key={activity.id}>更新 {name} 的行程信息</li>
      })}
      {base.activities.filter(activity => removed.has(activity.id)).map(activity => <li key={activity.id}>移除 {activityName(activity)}</li>)}
    </ul>}
    {diff.budgetDeltaCny !== '0.00' && <p>当前估算支出变化 · {formatCny(diff.budgetDeltaCny)}</p>}
  </div>
}
