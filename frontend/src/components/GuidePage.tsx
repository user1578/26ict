import type { ReactNode } from 'react'
import { destinationProfile } from '../lib/destinations.ts'
import type { Page } from '../lib/url.ts'
import type { ApiMode } from '../services/client.ts'
import { poiName } from '../services/dataset.ts'
import { formatCny } from '../services/money.ts'
import type { PlanningBundle, Place, Recommendation } from '../services/recommendations.ts'
import { formatDateTime } from '../services/time.ts'
import type { DraftView, TripView } from '../types.ts'
import { BudgetRail } from './BudgetRail.tsx'
import { DecisionDock } from './DecisionDock.tsx'
import { JourneyTransfers } from './JourneyPage.tsx'
import { RecommendationPanel } from './RecommendationPanel.tsx'
import { RouteSpine } from './RouteSpine.tsx'
import { SiteLink } from './SiteLayout.tsx'
import { TravelPhoto } from './TravelPhoto.tsx'
import { Icon } from './ui.tsx'

function tripActivityName(trip: TripView, id: string | null) {
  const placeId = trip.current_plan.plan.activities.find(activity => activity.id === id)?.poi_id
  return placeId ? poiName(placeId) : '原行程中的活动'
}

export function GuidePage({ mode, planning, trip, drafts, draft, busy, restoring, messages, progress, onNavigate,
  onSave, onChooseStay, onSignal, onHistory, onRefresh, onSelect, onConfirm }: {
  mode: ApiMode; planning: PlanningBundle | null; trip: TripView | null; drafts: DraftView[]; draft: DraftView | null
  busy: boolean; restoring: boolean; messages: ReactNode; progress: string | null; onNavigate: (page: Page) => void
  onSave: (candidate: Recommendation) => void; onChooseStay: (place: Place) => void; onSignal: () => void
  onHistory: () => void; onRefresh: () => void; onSelect: (id: string) => void; onConfirm: (draft: DraftView) => void
}) {
  const city = trip?.city ?? planning?.input.city ?? (trip ? '我的旅行' : '')
  if (restoring || !city) return <main id="main" className="tour-page guide-empty site-width" data-testid="guide-page">
    <h1>我的行程</h1>{messages}
    {restoring ? <p role="status">正在读取已保存的行程…</p> : <><p>选好目的地后，就可以在这里比较路线和查看已保存的行程。</p>
      <SiteLink page="explore" mode={mode} onNavigate={onNavigate} className="tour-button">去规划旅行 <Icon name="arrow" size={19} /></SiteLink></>}
  </main>

  const journey = trip?.current_plan.plan.journey
  const simulatedJourney = journey?.sections.some(section => section.days.some(day =>
    day.rules.evidence.data_type === 'simulated' || day.weather?.evidence.data_type === 'simulated'))
  const selectedPlace = planning?.map_selection?.destination.place
  const profile = destinationProfile(journey?.input.stops[0]?.city ?? city, selectedPlace?.district ?? selectedPlace?.address)
  const hasGuide = !!planning?.candidates.length
  const activeEvents = trip?.events.filter(event => event.active) ?? []
  const unverified = activeEvents.some(event => event.verification_status !== 'verified')
  const start = trip?.start_date ?? planning?.input.start_date
  const end = trip?.end_date ?? planning?.input.end_date
  const party = trip?.party_size ?? planning?.input.party_size
  const budget = trip?.constraints.budget_cny ?? planning?.input.budget_cny

  return <main id="main" className="tour-page guide-page" data-testid="guide-page">
    <header className="guide-hero">
      <TravelPhoto photo={profile.banner} className="hero-photo" eager />
      <div className="guide-hero-shade" />
      <div className="guide-hero-content site-width">
        <SiteLink page="explore" mode={mode} onNavigate={onNavigate} className="guide-back" testId="edit-trip"><Icon name="arrow" size={17} /> 调整旅行条件</SiteLink>
        <div className="guide-hero-main">
          <h1>{city}</h1><p className="city-line">{journey ? `${journey.input.origin.name}出发` : profile.line}</p>
          {!journey && profile.citation && <a className="poetry-citation" href={profile.citation.url} target="_blank" rel="noreferrer">{profile.citation.label}</a>}
        </div>
        <div className="guide-trip-meta" aria-label="旅行信息">
          {start && end && <span>{start === end ? start : `${start} 至 ${end}`}</span>}
          {party && <span>{party} 人</span>}{budget && <span>预算 {formatCny(budget)}</span>}
          {trip && <a href="#saved-plan" className="mission-meta">已保存 · V{trip.current_version}</a>}
          {(mode === 'mock' || simulatedJourney) && <span>演示数据</span>}
        </div>
      </div>
    </header>
    <nav className="guide-anchor-nav" aria-label="攻略章节"><div className="site-width">
      {planning && <a href="#routes">路线方案</a>}
      {hasGuide && <><a href="#daily">每日行程</a><a href="#food">美食</a><a href="#stay">住宿</a></>}
      {journey && <a href="#intercity">跨城交通</a>}
      {trip && <a href="#saved-plan">已保存行程</a>}
      <a href="#adjustments">{trip ? '行程调整' : '出发前提醒'}</a>
    </div></nav>
    <div className="guide-body site-width">
      {!journey && <section className="destination-intro"><h2>去{city === '我的旅行' ? '旅行' : city}</h2><p>{profile.intro}</p></section>}
      {messages}
      {progress && <p className="tour-form-progress" role="status"><span className="loading-mark" />{progress}</p>}
      {unverified && <p className="travel-callout" role="status">还有变动待核实，新版本暂不能确认。<a href="#adjustments">查看受影响的安排</a></p>}
      {planning && <RecommendationPanel key={`${planning.input.city}/${planning.input.start_date}/${planning.input.lodging_poi_id ?? ''}`}
        bundle={planning} busy={busy} officialPlan={trip?.current_plan.plan} hasEvents={activeEvents.length > 0} onSave={onSave} onChooseStay={onChooseStay} />}
      {journey && <section id="intercity" className="guide-section">
        <div className="guide-section-heading"><h2>跨城交通</h2>{journey.source === 'agentarts' && <span className="guide-source">AgentArts 推荐 · 后端已复核</span>}</div>
        <JourneyTransfers transfers={journey.transfers} />
      </section>}
      <section id="adjustments" className="guide-section adjustments-section">
        <div className="guide-section-heading"><div><h2>{trip ? '计划有变，旅行继续' : '出发前，留意这些'}</h2></div></div>
        {trip ? <>
          <div className="adjustment-controls">
            <button type="button" className="tour-button" disabled={busy || !trip.current_plan.plan.activities.length} data-testid="open-signal" onClick={onSignal}><Icon name="signal" size={18} /> 上报行程变动</button>
            <button type="button" className="tour-button subtle-button" disabled={busy} data-testid="open-history" onClick={onHistory}><Icon name="history" size={18} /> 历史版本</button>
            {(planning || journey) && <button type="button" className="tour-button subtle-button" disabled={busy} data-testid="refresh-recommendations" onClick={onRefresh}><Icon name="refresh" size={18} /> 重新查询调整方案</button>}
          </div>
          {activeEvents.length > 0 ? <ul className="trip-events">{activeEvents.map(event => <li key={event.event_id}>
            <div><strong>{event.kind === 'train_delay' ? '交通延误' : '地点关闭'}</strong><span>{event.source === 'simulation' ? '演示事件' : event.verification_status === 'verified' ? '已核实' : '你已上报，待核实'}</span></div>
            <p>{event.kind === 'train_delay' ? `${tripActivityName(trip, event.activity_id)}最早可在 ${formatDateTime(event.earliest_start_at)} 开始，后续安排可能顺延。` : `${event.poi_id ? poiName(event.poi_id) : '该地点'}从 ${formatDateTime(event.effective_at)} 起关闭，受影响的参观需要替换或移除。`}</p>
          </li>)}</ul> : <p className="activity-note">目前没有需要处理的行程变动。</p>}
          {trip.locked_activity_ids.length > 0 && <p className="activity-note">已完成或锁定的安排会保留，历史费用继续计入预算。</p>}
          {drafts.length > 0 && <DecisionDock trip={trip} drafts={drafts} busy={busy} selectedDraftId={draft?.draft_id ?? null}
            recommendationChecks={planning?.candidates} requireRecommendation={mode === 'real' && !journey} onSelect={onSelect} onConfirm={onConfirm} />}
          <details className="travel-details saved-plan" id="saved-plan" open={!planning || undefined}>
            <summary>查看已保存的行程 V{trip.current_version} 与预算{draft ? '，对照所选调整' : ''}</summary>
            <BudgetRail trip={trip} />
            <RouteSpine trip={trip} candidatePlan={draft?.plan ?? null} candidateLabel={draft ? '所选调整方案' : null} demo={mode === 'mock'} />
          </details>
        </> : <p>出发前再查一次天气、开放时间和预约要求。保存行程后，如果遇到延误或闭馆，可以回来比较调整方案。</p>}
      </section>
    </div>
  </main>
}
