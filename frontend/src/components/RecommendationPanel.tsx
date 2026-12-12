import { useState } from 'react'
import { hangzhouGarden } from '../lib/destinations.ts'
import { checkLabel, travelerMessage } from '../lib/labels.ts'
import { statusText } from '../services/guide.ts'
import { formatCny } from '../services/money.ts'
import { recommendationSourceLabel, type PlanningBundle, type Recommendation, type Place } from '../services/recommendations.ts'
import type { TravelPlan } from '../types.ts'
import { PlanChanges } from './PlanChanges.tsx'
import { StayFoodPanel } from './StayFoodPanel.tsx'
import { ItineraryPanel } from './ItineraryPanel.tsx'
import { Badge, CheckList, Icon } from './ui.tsx'

export function RecommendationPanel({ bundle, busy, officialPlan, hasEvents, onSave, onChooseStay }: {
  bundle: PlanningBundle; busy: boolean; officialPlan?: TravelPlan
  hasEvents: boolean
  onSave: (candidate: Recommendation) => void; onChooseStay: (place: Place) => void
}) {
  const [selected, setSelected] = useState<string | null>(null)
  const main = bundle.candidates.find(c => c.recommended && c.feasibility !== 'infeasible')
  const verifiedMain = main?.validation.overall === 'PASS'
  const saved = officialPlan && bundle.candidates.find(c => JSON.stringify(c.plan) === JSON.stringify(officialPlan))
  const candidate = bundle.candidates.find(c => c.profile === selected) ?? saved ?? main ?? bundle.candidates[0]
  const selectedPlace = bundle.map_selection?.destination.place
  const address = selectedPlace?.district ?? selectedPlace?.address
  const stayAreaPhoto = bundle.input.city.trim().replace(/市$/u, '') === '杭州' ? hangzhouGarden : undefined
  const includesNearby = candidate?.days.some(detail => detail.kind !== 'lodging' && detail.place?.location)
  const modes = new Set(candidate?.legs.map(leg => leg.selected?.mode))
  const hardConflicts = candidate?.validation.checks.filter(check => check.status === 'FAIL') ?? []

  return <div className="guide-sections" data-testid="recommendations">
    <section className="guide-section" id="routes">
      <div className="guide-section-heading">
        <div><h2>这趟旅行，可以这样走</h2><p>{bundle.input.origin_city} → {bundle.input.city}</p></div>
        <div className="guide-source" data-testid="recommendation-source">{recommendationSourceLabel(bundle, candidate)}</div>
      </div>
      {!candidate ? <p role="alert" className="travel-callout">{bundle.needs_refresh ? '此前保存的攻略需要更新，请重新查询调整方案。' : '暂未找到可用地点，试试更换地点名称或景点关键词。'}</p> : <>
        {!verifiedMain && <p className="travel-callout" role="status" data-testid="no-feasible-route">
          {bundle.candidates.every(c => c.feasibility === 'infeasible') ? '这些路线都与当前条件有冲突。请先核对下方提醒，再调整行程偏好。' : '这些路线还有待核实的事项。可以先比较，等资料齐全后再保存正式行程。'}
        </p>}
        <div className="route-choices" role="group" aria-label="比较旅行线路">{bundle.candidates.map(choice => <button type="button" key={choice.profile}
          className="route-choice" aria-pressed={candidate.profile === choice.profile}
          onClick={() => setSelected(choice.profile)} data-testid="recommendation-card">
          <span className="route-choice-meta"><span>{choice === saved ? '已保存方案' : choice === main ? (verifiedMain ? '主推方案' : '建议先看') : main ? '备选路线' : '路线参考'}</span>
            <Badge tone={choice.feasibility === 'infeasible' || choice.validation.overall === 'FAIL' ? 'fail' : choice.validation.overall === 'PASS' ? 'pass' : 'unknown'}>{statusText(choice)}</Badge></span>
          <strong>{travelerMessage(choice.label, '路线参考')}</strong><span className="route-reason">{travelerMessage(choice.reason, '可以查看每天的安排和交通时间，再做选择。')}</span>
          <span className="route-choice-price">{formatCny(choice.known_cost_cny)} <small>{choice.cost_complete ? '全程费用估算' : '已知费用小计'}</small></span>
        </button>)}</div>
        {!!bundle.distinct_shortfall && <p className="activity-note">当前条件下找到 {bundle.candidates.length} 条不同的路线。</p>}
        <div className="guide-budget" data-testid="guide-budget">
          <span>已付支出 <strong>{formatCny(candidate.paid_cny)}</strong></span>
          <span>{candidate.cost_complete ? '计划费用估算' : '已知计划费用'} <strong>{formatCny(candidate.estimated_cny)}</strong></span>
          {candidate.known_transport_cny && <span>已知交通费用 <strong>{formatCny(candidate.known_transport_cny)}</strong></span>}
          <span>步行 <strong>{candidate.walking_minutes === null ? '待核实' : `约 ${candidate.walking_minutes} 分钟`}</strong></span>
          {candidate.available_balance_cny !== null ? <span>预计预算剩余 <strong>{formatCny(candidate.available_balance_cny)}</strong></span> : <span className="guide-warning">费用未齐，余额待核实</span>}
        </div>
        {hardConflicts.length > 0 && <div className="travel-callout issue-callout"><strong>这份路线有几处要调整</strong><ul>{hardConflicts.map(check => <li key={check.name}>{checkLabel(check.name)} · {travelerMessage(check.detail, '请核对相应的行程条件。')}</li>)}</ul></div>}
        {hasEvents && officialPlan && candidate !== saved && <div className="travel-callout comparison-callout"><strong>这条路线和已保存行程的区别</strong><PlanChanges base={officialPlan} proposal={candidate.plan} /></div>}
        <div className="guide-warnings" data-testid="travel-warnings">
          {!candidate.cost_complete && <p>{travelerMessage(candidate.missing_costs.join('，'), '还有部分费用待确认')}。</p>}
          {[...new Set(candidate.warnings.map(warning => travelerMessage(warning, '还有些行程信息需要出发前确认。')))].map(warning => <p key={warning}>{warning}</p>)}
          {modes.has('bicycling') && <p>共享单车的取还点、车况和租金请出发前再确认。</p>}
          {modes.has('driving') && <p>驾车用时仅供参考，取车接驳、油费和停车费还需确认。</p>}
        </div>
        {!officialPlan && <div className="save-guide">
          <button type="button" className="tour-button" data-testid="save-recommendation"
            disabled={busy || candidate.validation.overall !== 'PASS'} onClick={() => onSave(candidate)}>选择并保存此行程 <Icon name="arrow" size={18} /></button>
          {candidate.validation.overall !== 'PASS' && <span>请先补齐资料或解决冲突。</span>}
        </div>}
      </>}
    </section>
    {candidate && <>
      <ItineraryPanel key={candidate.profile} candidate={candidate} input={bundle.input} destinationAddress={address} />
      <StayFoodPanel key={`${candidate.profile}:${JSON.stringify(candidate.plan)}`} bundle={bundle} candidate={candidate} busy={busy}
        searchable={!!includesNearby} onChooseStay={onChooseStay} destinationAddress={address} stayAreaPhoto={stayAreaPhoto} />
      <details className="guide-evidence travel-details" data-testid="guide-evidence"><summary>查看详细依据</summary>
        <p>抵达点 {bundle.arrival_candidates[0]?.name ?? '待核实'} · 返程点 {bundle.return_candidates[0]?.name ?? '待核实'}</p>
        <p>{candidate.ranking_note} · 排序分 {candidate.score}</p>
        <CheckList checks={candidate.validation.checks} />
        <ul>{candidate.unverified.map((note, index) => <li key={index}>{note}</li>)}</ul>
        <h4>地点、天气和各段交通的来源与查询时间</h4>
        <pre>{JSON.stringify({ searches: bundle.searches, days: candidate.days, legs: candidate.legs }, null, 2)}</pre>
      </details>
    </>}
  </div>
}
