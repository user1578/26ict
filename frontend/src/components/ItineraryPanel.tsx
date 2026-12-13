import { useState } from 'react'
import { destinationProfile } from '../lib/destinations.ts'
import { travelerMessage } from '../lib/labels.ts'
import { attractionPhoto } from '../lib/travelPhotos.ts'
import { mapLink, routeText } from '../services/guide.ts'
import { formatCny } from '../services/money.ts'
import type { CalendarDay, PlanningInput, Recommendation } from '../services/recommendations.ts'
import { addDays, formatDateTime, formatTime, minutesBetween } from '../services/time.ts'
import { forecastText, weatherRisks } from '../services/weather.ts'
import { MapViewport, type MapPin } from './MapViewport.tsx'
import { TravelPhoto } from './TravelPhoto.tsx'
import { Icon } from './ui.tsx'
import { Reveal } from './Reveal.tsx'

function calendarFor(candidate: Recommendation, input: PlanningInput): CalendarDay[] {
  if (candidate.calendar?.length) return candidate.calendar
  const days: CalendarDay[] = []
  for (let date = input.start_date; date <= input.end_date && days.length < 30; date = addDays(date, 1)) {
    const visits = candidate.days.filter(detail => detail.date === date && detail.kind !== 'lodging')
    days.push({ date, kind: visits.length ? 'visit' : 'flexible',
      weather: visits.find(visit => visit.weather?.data)?.weather ?? visits[0]?.weather ?? null })
  }
  return days
}

export function ItineraryPanel({ candidate, input, compact = false, requiresReturn = true, destinationAddress, stationDeadline }: {
  candidate: Recommendation; input: PlanningInput; compact?: boolean; requiresReturn?: boolean; destinationAddress?: string | null
  stationDeadline?: string | null
}) {
  const [week, setWeek] = useState(0)
  const [mapOpen, setMapOpen] = useState(false)
  const [focused, setFocused] = useState<string>()
  const calendar = calendarFor(candidate, input)
  const pages = Math.max(1, Math.ceil(calendar.length / 7))
  const current = Math.min(week, pages - 1)
  const slice = calendar.slice(current * 7, current * 7 + 7)
  const photos = destinationProfile(input.city, destinationAddress)
  const firstVisitDay = slice.find(day => candidate.days.some(detail => detail.date === day.date && detail.kind === 'visit'))?.date
  const pinDetails = candidate.days.filter(day => day.kind !== 'lodging' && day.place?.location && slice.some(date => date.date === day.date))
  const pins: MapPin[] = pinDetails.map((day, index) => ({ id: day.activity_id, name: day.place!.name, location: day.place!.location!, mark: String(index + 1) }))
  const live = calendar.some(day => day.weather?.data && day.weather.evidence.data_type === 'real')
  const demo = calendar.some(day => day.weather?.data && day.weather.evidence.data_type === 'simulated')
  const returnLeg = candidate.legs.find(leg => leg.activity_id === null)

  return <section className="guide-section day-section" id={compact ? undefined : 'daily'}>
    <div className="guide-section-heading"><div><h2>每日行程</h2><p>{travelerMessage(candidate.label, '所选路线')}</p></div>
      {live && <a className="weather-credit" href="https://developer.qweather.com/attribution.html" target="_blank" rel="noreferrer">天气来源 · 和风天气</a>}
      {demo && !live && <span className="weather-credit">天气预报 · 演示数据</span>}</div>
    <div className="itinerary-toolbar">
      {calendar.length > 7 && <label className="field"><span>查看日期</span><select data-testid="itinerary-week" value={current} onChange={event => { setWeek(Number(event.target.value)); setFocused(undefined) }}>
        {Array.from({ length: pages }, (_, index) => <option value={index} key={index}>{calendar[index * 7]?.date} — {calendar[Math.min(index * 7 + 6, calendar.length - 1)]?.date}</option>)}
      </select></label>}
      {!!pins.length && <button type="button" className="tour-button subtle-button" aria-expanded={mapOpen} onClick={() => setMapOpen(open => !open)}>
        <Icon name="pin" />{mapOpen ? '收起景点地图' : '在地图上看景点'}
      </button>}
    </div>
    {mapOpen && !!pins.length && <div className="itinerary-map-view">
      <MapViewport pins={pins} route={pins} compact label="游览地点示意" selected={focused} focus={pins.find(pin => pin.id === focused) ?? pins[0]}
        onPick={pin => setFocused(pin.id)} />
      {focused && pinDetails.some(detail => detail.activity_id === focused) && <div className="itinerary-map-detail">
        <strong>{pinDetails.find(detail => detail.activity_id === focused)?.place?.name}</strong>
        <a href={mapLink(pinDetails.find(detail => detail.activity_id === focused)!.place!)} target="_blank" rel="noreferrer">在高德查看详细位置</a>
      </div>}
      <p className="activity-note">连接线表示游览顺序。查看实际路段的交通方式与耗时，请看每日安排。</p>
    </div>}
    <div data-testid="recommendation-itinerary">
      {slice.map(({ date, weather: dailyWeather }, index) => {
        const details = candidate.days.filter(detail => detail.date === date)
        const sight = details.filter(detail => detail.kind === 'visit' && detail.place)
          .map(detail => attractionPhoto(input.city, detail.place!.name)).find(Boolean)
        const photo = sight ?? (date === firstVisitDay ? photos.itineraryPhoto : undefined)
        const dayForecasts = details.flatMap(detail => detail.kind !== 'lodging' && detail.weather?.data ? [detail.weather] : [])
        const shownForecast = dayForecasts[0] ?? dailyWeather
        const risky = dayForecasts.filter(forecast => forecast.data?.risk_check === 'FAIL')
        const risks = [...new Set(risky.flatMap(forecast => forecast.data?.risk_factors ?? []).map(code => weatherRisks[code]).filter(Boolean))]
        return <article className="itinerary-day" key={date} data-testid="itinerary-day">
          <div className="itinerary-day-heading">
            <div><h3>第 {current * 7 + index + 1} 天</h3><time dateTime={date}>{date}</time></div>
            <p data-testid="weather-result"><Icon name="sun" size={17} />{forecastText(shownForecast, date)}</p>
          </div>
          {risky.length > 0 && <p className="travel-callout">当天有户外活动风险{risks.length > 0 && ` · ${risks.join('、')}`}。请留意天气变化。</p>}
          {!details.some(detail => detail.kind !== 'lodging') && <p className="flex-day">这天留给休息或自由活动。需要交通或预约的安排请再核对时间。</p>}
          <div className={`itinerary-layout${photo ? ' with-photo' : ''}`}>
            <ol className="travel-timeline">{details.map(detail => {
              const activity = candidate.plan.activities.find(item => item.id === detail.activity_id)
              if (!activity) return null
              const leg = candidate.legs.find(item => item.activity_id === detail.activity_id)?.selected
              const href = detail.place ? mapLink(detail.place) : undefined
              return <li key={activity.id} className={focused === activity.id ? 'active-visit' : undefined}>
                <div className="timeline-time"><time dateTime={activity.start_at}>{formatTime(activity.start_at)}</time><time dateTime={activity.end_at}>{detail.kind === 'lodging' ? '次日 ' : ''}{formatTime(activity.end_at)}</time></div>
                <div className="timeline-activity"><h4 className="activity-name">{detail.place?.name ?? '地点待核实'}</h4>
                  <p>{detail.kind === 'lodging' ? '住宿' : `游览约 ${minutesBetween(activity.start_at, activity.end_at)} 分钟`}{detail.place?.district && ` · ${detail.place.district}`}</p>
                  <p>{routeText(leg)}{leg && ` · ${leg.cost_cny === null ? '交通费用待核实' : `这段交通参考 ${formatCny(leg.cost_cny)}`}`}</p>
                  {activity.opening_status === 'confirmed_closed' && <p className="guide-warning">地点已关闭，请更换安排。</p>}
                  {activity.opening_status === 'unknown' && <p className="activity-note">{detail.kind === 'lodging' ? '房态和入住条件待确认' : '开放情况与门票待核实'}</p>}
                  {detail.kind !== 'lodging' && detail.rules.status === 'PASS' && activity.booking_required && activity.booking_status !== 'confirmed'
                    && <p className="guide-warning">这里需要预约，出发前请确认。</p>}
                  {detail.kind !== 'lodging' && detail.rules.status === 'PASS' && detail.rules.data?.ticket_price_cny != null
                    && <p>参考门票 · {formatCny(detail.rules.data.ticket_price_cny)}</p>}
                  {href && <a href={href} target="_blank" rel="noreferrer">查看位置</a>}
                  {mapOpen && pins.some(pin => pin.id === activity.id) && <button className="text-button" type="button" onClick={() => setFocused(activity.id)}>地图定位</button>}
                </div>
              </li>
            })}</ol>
            {photo && <Reveal>
              <TravelPhoto className="itinerary-photo" photo={photo} fallback={false} sizes="(max-width: 760px) 92vw, 34vw" />
            </Reveal>}
          </div>
        </article>
      })}
    </div>
    {requiresReturn && <div className="return-summary"><Icon name="route" size={21} /><div><strong>{compact ? '离开本城' : '返程到达'} · {input.return_station}</strong>
      <p>{routeText(returnLeg?.selected)} · {candidate.plan.arrival_at_return_station ? `预计 ${formatDateTime(candidate.plan.arrival_at_return_station)} 到站` : '到站时间待核实'}</p>
      <p>最迟 {stationDeadline ? formatDateTime(stationDeadline) : `${input.end_date} ${input.return_time}`} 到达</p></div></div>}
  </section>
}
