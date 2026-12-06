import { useState } from 'react'
import { destinationProfile } from '../lib/destinations.ts'
import { checkLabel } from '../lib/labels.ts'
import { mapLink, routeText, statusText } from '../services/guide.ts'
import { formatCny } from '../services/money.ts'
import type { PlanningBundle, Recommendation, Place } from '../services/recommendations.ts'
import { formatDateTime, formatTime, minutesBetween } from '../services/time.ts'
import type { TravelPlan } from '../types.ts'
import { PlanChanges } from './PlanChanges.tsx'
import { StayFoodPanel } from './StayFoodPanel.tsx'
import { TravelPhoto } from './TravelPhoto.tsx'
import { Badge, CheckList, Icon } from './ui.tsx'

const weatherRisks: Record<string, string> = {
  high_temperature: '高温', freezing_temperature: '低温', precipitation: '降水较强',
  strong_wind: '大风', thunder_or_snow: '雷雨或降雪',
}

export function RecommendationPanel({ bundle, busy, officialPlan, hasEvents, onSave, onChooseStay }: {
  bundle: PlanningBundle; busy: boolean; officialPlan?: TravelPlan
  hasEvents: boolean
  onSave: (candidate: Recommendation) => void; onChooseStay: (place: Place) => void
}) {
  const [selected, setSelected] = useState<string | null>(null)
  const main = bundle.candidates.find(c => c.recommended && c.feasibility === 'feasible' && c.validation.overall === 'PASS')
  const saved = officialPlan && bundle.candidates.find(c => JSON.stringify(c.plan) === JSON.stringify(officialPlan))
  const candidate = bundle.candidates.find(c => c.profile === selected) ?? saved ?? main ?? bundle.candidates[0]
  const simulated = bundle.searches.some(result => result.evidence.data_type === 'simulated')
  const profile = destinationProfile(bundle.input.city)
  const days = [...new Set(candidate?.days.map(detail => detail.date) ?? [])]
  const forecasts = candidate?.days.flatMap(detail => detail.weather?.data ? [detail.weather] : []) ?? []
  const liveForecast = forecasts.some(forecast => forecast.evidence.data_type === 'real')
  const demoForecast = forecasts.some(forecast => forecast.evidence.data_type === 'simulated')
  const includesNearby = candidate?.days.some(detail => detail.kind !== 'lodging' && detail.place?.location)
  const modes = new Set(candidate?.legs.map(leg => leg.selected?.mode))
  const hardConflicts = candidate?.validation.checks.filter(check => check.status === 'FAIL') ?? []

  return <div className="guide-sections" data-testid="recommendations">
    <section className="guide-section" id="routes">
      <div className="guide-section-heading">
        <div><h2>这趟旅行，可以这样走</h2><p>{bundle.input.origin_city} → {bundle.input.city}</p></div>
        <div className="guide-source">{simulated ? '演示数据 · 规则推荐' : '规则推荐 · 地点和路线来自高德地图'}</div>
      </div>
      {!candidate ? <p role="alert" className="travel-callout">{bundle.needs_refresh ? '此前保存的攻略需要更新，请重新查询调整方案。' : '暂未找到可用地点，试试更换地点名称或景点关键词。'}</p> : <>
        {!main && <p className="travel-callout" role="status" data-testid="no-feasible-route">
          {bundle.candidates.every(c => c.feasibility === 'infeasible') ? '这些路线都与当前条件有冲突。请先核对下方提醒，再调整行程偏好。' : '这些路线还有待核实的事项。可以先比较，等资料齐全后再保存正式行程。'}
        </p>}
        <div className="route-choices" role="group" aria-label="比较旅行线路">{bundle.candidates.map(choice => <button type="button" key={choice.profile}
          className="route-choice" aria-pressed={candidate.profile === choice.profile}
          onClick={() => setSelected(choice.profile)} data-testid="recommendation-card">
          <span className="route-choice-meta"><span>{choice === saved ? '已保存方案' : choice === main ? '主推方案' : main ? '备选路线' : '路线参考'}</span>
            <Badge tone={choice.feasibility === 'infeasible' || choice.validation.overall === 'FAIL' ? 'fail' : choice.validation.overall === 'PASS' ? 'pass' : 'unknown'}>{statusText(choice)}</Badge></span>
          <strong>{choice.label}</strong><span className="route-reason">{choice.reason}</span>
          <span className="route-choice-price">{formatCny(choice.known_cost_cny)} <small>{choice.cost_complete ? '预计总支出' : '目前可估算'}</small></span>
        </button>)}</div>
        {!!bundle.distinct_shortfall && <p className="activity-note">当前条件下找到 {bundle.candidates.length} 条不同的路线。</p>}
        <div className="guide-budget" data-testid="guide-budget">
          <span>已付支出 <strong>{formatCny(candidate.paid_cny)}</strong></span>
          <span>计划费用估算 <strong>{formatCny(candidate.estimated_cny)}</strong></span>
          <span>步行 <strong>{candidate.walking_minutes === null ? '待核实' : `约 ${candidate.walking_minutes} 分钟`}</strong></span>
          {candidate.available_balance_cny !== null ? <span>预计预算剩余 <strong>{formatCny(candidate.available_balance_cny)}</strong></span> : <span className="guide-warning">费用未齐，余额待核实</span>}
        </div>
        {hardConflicts.length > 0 && <div className="travel-callout issue-callout"><strong>这份路线有冲突</strong><ul>{hardConflicts.map(check => <li key={check.name}>{checkLabel(check.name)} · {check.detail}</li>)}</ul></div>}
        {hasEvents && officialPlan && candidate !== saved && <div className="travel-callout comparison-callout"><strong>这条路线和已保存行程的区别</strong><PlanChanges base={officialPlan} proposal={candidate.plan} /></div>}
        <div className="guide-warnings" data-testid="travel-warnings">
          {!candidate.cost_complete && <p>{candidate.missing_costs.join('；') || '仍有费用待核实'}。</p>}
          {candidate.warnings.map((warning, index) => <p key={index}>{warning}</p>)}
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
      <section className="guide-section day-section" id="daily">
        <div className="guide-section-heading"><div><h2>每日行程</h2><p>{candidate.label}</p></div>
          {liveForecast && <a className="weather-credit" href="https://developer.qweather.com/attribution.html" target="_blank" rel="noreferrer">天气来源 · 和风天气</a>}
          {demoForecast && !liveForecast && <span className="weather-credit">天气预报 · 演示数据</span>}</div>
        <div data-testid="recommendation-itinerary">
          {!days.length && <p>这份方案暂时没有排入游览活动。</p>}
          {days.map((date, dayIndex) => {
            const details = candidate.days.filter(detail => detail.date === date)
            const dayForecasts = details.flatMap(detail => detail.kind !== 'lodging' && detail.weather?.data ? [detail.weather] : [])
            const shownForecast = dayForecasts[0]
            const weather = shownForecast?.data
            const risky = dayForecasts.filter(forecast => forecast.data?.risk_check === 'FAIL')
            const risks = [...new Set(risky.flatMap(forecast => forecast.data?.risk_factors ?? []).map(code => weatherRisks[code]).filter(Boolean))]
            return <article className="itinerary-day" key={date}>
              <div className="itinerary-day-heading">
                <div><h3>第 {dayIndex + 1} 天</h3><time dateTime={date}>{date}</time></div>
                <p data-testid="weather-result"><Icon name="sun" size={17} />{weather ? `${weather.conditions.join(' / ')} · ${Math.round(weather.temperature_min_c)}–${Math.round(weather.temperature_max_c)}°C` : '天气预报待核实'}
                  {shownForecast?.evidence.data_type === 'simulated' && ' · 演示'}</p>
              </div>
              {risky.length > 0 && <p className="travel-callout">当天有户外活动风险{risks.length > 0 && ` · ${risks.join('、')}`}。请留意天气变化。</p>}
              <div className={`itinerary-layout${dayIndex === 0 && profile.itineraryPhoto ? ' with-photo' : ''}`}>
                <ol className="travel-timeline">{details.map(detail => {
                  const activity = candidate.plan.activities.find(a => a.id === detail.activity_id)
                  if (!activity) return null
                  const leg = candidate.legs.find(item => item.activity_id === detail.activity_id)?.selected
                  const href = detail.place ? mapLink(detail.place) : undefined
                  return <li key={activity.id}>
                    <div className="timeline-time"><time dateTime={activity.start_at}>{formatTime(activity.start_at)}</time><time dateTime={activity.end_at}>{detail.kind === 'lodging' ? '次日 ' : ''}{formatTime(activity.end_at)}</time></div>
                    <div className="timeline-activity"><h4 className="activity-name">{detail.place?.name ?? '地点待核实'}</h4>
                      <p>{detail.kind === 'lodging' ? '住宿' : `游览约 ${minutesBetween(activity.start_at, activity.end_at)} 分钟`}{detail.place?.district && ` · ${detail.place.district}`}</p>
                      <p>{routeText(leg)}{leg && ` · 交通预计 ${leg.cost_cny === null ? '费用待核实' : formatCny(leg.cost_cny)}`}</p>
                      {activity.opening_status === 'confirmed_closed' && <p className="guide-warning">地点已关闭，请更换安排。</p>}
                      {activity.opening_status === 'unknown' && <p className="activity-note">{detail.kind === 'lodging' ? '房态和入住条件待确认' : '开放情况与门票待核实'}</p>}
                      {detail.kind !== 'lodging' && detail.rules.status === 'PASS' && activity.booking_required && activity.booking_status !== 'confirmed'
                        && <p className="guide-warning">这里需要预约，出发前请确认。</p>}
                      {detail.kind !== 'lodging' && detail.rules.status === 'PASS' && detail.rules.data?.ticket_price_cny != null
                        && <p>参考门票 · {formatCny(detail.rules.data.ticket_price_cny)}</p>}
                      {href && <a href={href} target="_blank" rel="noreferrer">查看位置</a>}
                    </div>
                  </li>
                })}</ol>
                {dayIndex === 0 && profile.itineraryPhoto && <TravelPhoto className="itinerary-photo" photo={profile.itineraryPhoto} fallback={false} sizes="(max-width: 700px) 92vw, 34vw" />}
              </div>
            </article>
          })}
        </div>
        <div className="return-summary"><Icon name="route" size={21} /><div><strong>返程到达 · {bundle.input.return_station}</strong>
          <p>{routeText(candidate.legs.find(leg => leg.activity_id === null)?.selected)} · {candidate.plan.arrival_at_return_station ? `预计 ${formatDateTime(candidate.plan.arrival_at_return_station)} 到站` : '到站时间待核实'}</p>
          <p>最迟 {bundle.input.end_date} {bundle.input.return_time} 到达</p></div></div>
      </section>
      <StayFoodPanel key={`${candidate.profile}:${JSON.stringify(candidate.plan)}`} bundle={bundle} candidate={candidate} busy={busy}
        searchable={!!includesNearby} onChooseStay={onChooseStay} />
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
