import { useState, type ReactNode } from 'react'
import { destinationProfile } from '../lib/destinations.ts'
import { checkLabel, travelerMessage } from '../lib/labels.ts'
import type { Page } from '../lib/url.ts'
import type { ApiMode } from '../services/client.ts'
import { intercityModes, type FormStop, type JourneyBundle, type JourneyLeg, type JourneyStop } from '../services/journey.ts'
import { formatCny } from '../services/money.ts'
import type { Place } from '../services/recommendations.ts'
import { formatDateTime, minutesBetween } from '../services/time.ts'
import { forecastText } from '../services/weather.ts'
import { ItineraryPanel } from './ItineraryPanel.tsx'
import { MapViewport, type MapPin } from './MapViewport.tsx'
import { SiteLink } from './SiteLayout.tsx'
import { StayFoodPanel } from './StayFoodPanel.tsx'
import { TravelPhoto } from './TravelPhoto.tsx'
import { Reveal } from './Reveal.tsx'
import { CheckList, Icon } from './ui.tsx'

export function JourneyTransfers({ transfers }: { transfers: JourneyLeg[] }) {
  return <ol className="intercity-list" data-testid="intercity-list">{transfers.map(leg => <li key={`${leg.from_id}:${leg.to_id}`}>
    <div><h3>{leg.from_name} <Icon name="arrow" /> {leg.to_name}</h3><span>{leg.on_date}{leg.mode && ` · ${intercityModes[leg.mode]}`}</span></div>
    <p>{leg.departure_at ? `出发 ${formatDateTime(leg.departure_at)}` : '出发时间待确认'} · {leg.arrival_at ? `${leg.timing === 'map_estimate' ? '驾车预计抵达' : '抵达'} ${formatDateTime(leg.arrival_at)}` : '抵达时间待确认'}</p>
    <p>{leg.departure_place} → {leg.arrival_place}</p>
    <p>{leg.departure_at && leg.arrival_at ? `约 ${minutesBetween(leg.departure_at, leg.arrival_at)} 分钟 · ` : ''}{leg.timing === 'map_estimate' ? '按选定地图点位测算驾车时间，车站接驳请另外核对。' : leg.timing === 'provided' ? '按你填写的时间安排。' : '请核对可用车次或驾驶安排。'}</p>
    <p>{leg.cost_cny === null ? '跨城费用待确认' : `${leg.paid_evidence_ref ? '已记录付款' : '你填写的整团费用'} ${formatCny(leg.cost_cny)}`}</p>
    {leg.evidence && <details className="travel-details"><summary>查看路线依据</summary><pre>{JSON.stringify(leg.evidence, null, 2)}</pre></details>}
  </li>)}</ol>
}

export function JourneyPage({ mode, bundle, stops, messages, progress, busy, onNavigate, onSave, onChooseStay }: {
  mode: ApiMode; bundle: JourneyBundle; messages: ReactNode; progress: string | null; busy: boolean
  stops: FormStop[]; onNavigate: (page: Page) => void; onSave: (proposalId: string) => void
  onChooseStay: (id: string, place: Place) => void
}) {
  const [chosen, setChosen] = useState<string>()
  const [selectedStop, setSelectedStop] = useState(0)
  const [mapFocus, setMapFocus] = useState<MapPin>()
  const { input, segments, transfers } = bundle
  const candidate = bundle.candidates.find(option => option.profile === chosen) ?? bundle.candidates[0]
  const segment = segments[selectedStop]
  const stop = input.stops[selectedStop]
  const local = segment?.planning
  const localChoice = local?.candidates.find(option => option.profile === candidate?.selected[selectedStop])
  const hardChecks = localChoice?.validation.checks.filter(check => check.status === 'FAIL') ?? []
  const addressFor = (place: JourneyStop | undefined) => {
    const selected = stops.find(value => value.id === place?.stop_id && value.endpoint.place?.name === place?.name)?.endpoint.place
    return selected?.district ?? selected?.address
  }
  const stopAddress = addressFor(stop)
  const firstStop = input.stops[0]
  const profile = destinationProfile(stop?.city ?? '', stopAddress)
  const origin = { id: 'origin', name: input.origin.name, location: input.origin.location, mark: '起' }
  const markers = [origin, ...input.stops.map((place, index) => ({ id: place.stop_id, name: place.name, location: place.location, mark: String(index + 1) }))]
  const route = input.round_trip ? [...markers, { ...origin, id: 'return' }] : markers
  const demo = segments.some(item => item.planning?.searches.some(search => search.evidence.data_type === 'simulated'))
  const bodyTitle = input.stops.map(place => place.name).join(' · ')

  function chooseStop(index: number) {
    setSelectedStop(index)
    setMapFocus(markers[index + 1])
  }

  return <main className="tour-page journey-page" id="main" data-testid="journey-guide">
    <header className="journey-hero">
      <TravelPhoto photo={destinationProfile(firstStop?.city ?? '', addressFor(firstStop)).banner} className="journey-cover" eager />
      <div className="site-width journey-hero-inner">
        <SiteLink page="explore" mode={mode} onNavigate={onNavigate} className="guide-back" testId="edit-trip"><Icon name="arrow" /> 调整路线</SiteLink>
        <div className="journey-hero-card">
          <h1 aria-label={bodyTitle}>{input.stops.map((place, index) => <span className="journey-title-city" key={place.stop_id}>
            {index > 0 && <span aria-hidden="true"> · </span>}{place.name}
          </span>)}</h1>
          <p>{input.origin.name}出发{input.round_trip ? `，最后返回${input.origin.name}` : ''}</p>
          <p>{input.start_date} 至 {input.end_date} · {input.party_size} 人 · 预算 {formatCny(input.budget_cny)}</p>
        </div>
      </div>
    </header>
    <nav className="guide-anchor-nav" aria-label="攻略章节"><div className="site-width">
      <a href="#journey-map">全程地图</a><a href="#journey-routes">路线对比</a><a href="#intercity">跨城交通</a><a href="#journey-stops">各站攻略</a>
    </div></nav>
    <div className="guide-body site-width">
      {messages}
      {progress && <p className="tour-form-progress" role="status"><span className="loading-mark" />{progress}</p>}
      <section id="journey-map" className="guide-section journey-map">
        <div className="guide-section-heading"><div><h2>连起来看这趟旅行</h2><p>点地图或地点名称，查看对应的城市安排。</p></div></div>
        <MapViewport pins={markers} route={route} focus={mapFocus} selected={stop?.stop_id} busy={busy} initialFit label="全程地图"
          onPick={pin => { setMapFocus(pin); const index = input.stops.findIndex(place => place.stop_id === pin.id); if (index >= 0) setSelectedStop(index) }} />
        <p className="activity-note">连线表示旅行顺序。各段用时请查看跨城交通和每日攻略。</p>
        {stop && <a href="#journey-stops" className="text-button">查看{stop.name}的攻略</a>}
      </section>
      <section id="journey-routes" className="guide-section">
        <div className="guide-section-heading"><div><h2>比较这几种走法</h2><p>各站的支出与跨城交通、其他费用合并核验全程预算。</p></div>
          <span className="guide-source" data-testid="journey-source">{demo ? '路线使用演示数据' : candidate?.agentarts_option_id
            ? 'AgentArts 推荐 · 后端已复核' : '规则推荐 · 路程参考高德地图'}</span></div>
        <div className="route-choices" role="group" aria-label="比较多城路线">
          {bundle.candidates.map((option, index) => <button type="button" className="route-choice" key={option.profile} data-testid="journey-option"
            aria-pressed={option.profile === candidate?.profile} onClick={() => setChosen(option.profile)}>
            <span className="route-choice-meta">{option.status === 'conflict' ? '需要调整' : index === 0 ? '建议先看' : '备选走法'}</span>
            <strong>{travelerMessage(option.label, '路线参考')}</strong><span className="route-reason">{travelerMessage(option.reason, '可以依次查看每一站的安排。')}</span>
            <span className="route-choice-price">{formatCny(option.known_cost_cny)} <small>{option.cost_complete ? '全程估算' : '已知费用小计'}</small></span>
          </button>)}
        </div>
        {candidate && <div className="guide-budget" data-testid="journey-budget">
          <span>各地已知费用 <strong>{formatCny(candidate.known_local_cny)}</strong></span>
          <span>已填跨城费用 <strong>{formatCny(candidate.known_transfer_cny)}</strong></span>
          {input.other_costs_cny !== null && <span>其他费用估算 <strong>{formatCny(input.other_costs_cny)}</strong></span>}
          <span>合计已知 <strong>{formatCny(candidate.known_cost_cny)}</strong></span>
        </div>}
        {candidate?.budget_exceeded && <p className="travel-callout issue-callout" role="alert">已知费用小计就超过了全程预算，请调整路线或预算。</p>}
        {candidate && !candidate.budget_exceeded && candidate.status === 'conflict' && <p className="travel-callout issue-callout" role="alert">部分城市的路线存在冲突。请查看各站提醒后再决定。</p>}
        {candidate && <>
          <div className="save-guide">
            <button type="button" className="tour-button" data-testid="save-journey" disabled={busy || !candidate.proposal_id}
              onClick={() => { if (candidate.proposal_id) onSave(candidate.proposal_id) }}>保存全程行程 <Icon name="arrow" size={17} /></button>
            {!candidate.proposal_id && <span>全程时间、费用与各站安排通过核验后可保存。</span>}
          </div>
          <details className="travel-details"><summary>查看全程核验</summary><CheckList checks={candidate.validation.checks} /></details>
        </>}
      </section>
      <section id="intercity" className="guide-section">
        <div className="guide-section-heading"><div><h2>跨城怎么走</h2><p>没有抵达时间的跨城日先留给交通。车票与出发时间确认后，可回地图补填。</p></div></div>
        <JourneyTransfers transfers={transfers} />
      </section>
      <section id="journey-stops" className="guide-section">
        <div className="guide-section-heading"><div><h2>一站一站，慢慢逛</h2></div></div>
        <div className="journey-stop-nav" role="group" aria-label="选择城市攻略">{input.stops.map((place, index) => <button key={place.stop_id}
          type="button" aria-pressed={index === selectedStop} onClick={() => chooseStop(index)} data-testid="journey-city">{place.name}</button>)}</div>
        {stop && segment && <>
          <Reveal className="journey-city-intro" key={stop.stop_id}>
            <div><h2>{stop.name}</h2><p>{profile.intro}</p><p>{segment.start_date} 至 {segment.end_date} · 预算参考 {formatCny(segment.budget_cny)}</p></div>
            <TravelPhoto photo={profile.banner} className="journey-city-photo" sizes="(max-width: 700px) 90vw, 40vw" />
          </Reveal>
          {segment.visit_start > segment.start_date && <p className="transfer-day">抵达前的日期已留给跨城交通。</p>}
          {segment.visit_end < segment.end_date && <p className="transfer-day">末段预留给离开本城与返程。</p>}
          {segment.transfer_days.length > 0 && <div className="transfer-weather" aria-label="跨城日天气">
            {segment.transfer_days.map(day => <p key={day.date}><time dateTime={day.date}>{day.date}</time> · 跨城或接驳 · {forecastText(day.weather, day.date)}</p>)}
            {segment.transfer_days.some(day => day.weather?.data && day.weather.evidence.data_type === 'real') && <a className="weather-credit" href="https://developer.qweather.com/attribution.html" target="_blank" rel="noreferrer">天气来源 · 和风天气</a>}
          </div>}
          {local && localChoice ? <>
            {hardChecks.length > 0 && <div className="travel-callout issue-callout"><strong>这份本地路线有冲突</strong>
              <ul>{hardChecks.map(check => <li key={check.name}>{checkLabel(check.name)} · {travelerMessage(check.detail, '请核对相应的行程条件。')}</li>)}</ul></div>}
            <ItineraryPanel key={`${stop.stop_id}:${localChoice.profile}`} candidate={localChoice} input={local.input} compact
              requiresReturn={segment.requires_return} destinationAddress={stopAddress} stationDeadline={transfers[selectedStop + 1]?.departure_at} />
            <StayFoodPanel key={`${stop.stop_id}:${localChoice.profile}:${localChoice.lodging?.poi_id ?? ''}`} bundle={local} candidate={localChoice} busy={busy}
              searchable={localChoice.days.some(day => day.kind !== 'lodging' && !!day.place?.location)} onChooseStay={place => onChooseStay(stop.stop_id, place)} destinationAddress={stopAddress} />
            <section className="guide-section travel-advice"><h2>出发前再核对</h2>
              <p>先确认下一段车票或自驾安排，再核对预约、开放时间和酒店入住。住宿还没选好时，次日市内交通以行程中的已知地点为参考。</p>
              {!localChoice.cost_complete && <p>本地预算只计入已知费用，门票、餐饮或住宿仍可能有待补充的费用。</p>}
              <details className="travel-details"><summary>查看本地路线详细依据</summary><CheckList checks={localChoice.validation.checks} />
                <pre>{JSON.stringify({ searches: local.searches, days: localChoice.days, legs: localChoice.legs }, null, 2)}</pre></details>
            </section>
          </> : <p className="travel-callout">这一站没有排入游览。可以增加停留天数、补充抵达时间，或调整景点关键词。</p>}
        </>}
      </section>
    </div>
  </main>
}
