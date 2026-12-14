import { useCallback, useEffect, useRef, useState } from 'react'
import { destinationProfile } from '../lib/destinations.ts'
import type { TravelPhoto as Photo } from '../lib/travelPhotos.ts'
import { externalPlatforms, findNearby, mapLink, routeText, type NearbyGuide } from '../services/guide.ts'
import type { Place, PlanningBundle, Recommendation } from '../services/recommendations.ts'
import { TravelPhoto } from './TravelPhoto.tsx'
import { Reveal } from './Reveal.tsx'
import { Icon } from './ui.tsx'

function PlaceLocation({ place }: { place: Place }) {
  const href = mapLink(place)
  return <><h4>{place.name}</h4><p>{place.address ?? place.district ?? '地址待核实'} {href && <a href={href} target="_blank" rel="noreferrer">查看位置</a>}</p></>
}

export function StayFoodPanel({ bundle, candidate, busy, searchable, onChooseStay, destinationAddress, stayAreaPhoto }: {
  bundle: PlanningBundle; candidate: Recommendation; busy: boolean; searchable: boolean; destinationAddress?: string | null
  stayAreaPhoto?: Photo
  onChooseStay: (place: Place) => void
}) {
  const profile = destinationProfile(bundle.input.city, destinationAddress)
  const dates = [...new Set(candidate.days.filter(detail => detail.kind !== 'lodging' && detail.place?.location).map(detail => detail.date))]
  const [day, setDay] = useState(dates[0] ?? '')
  const [hotelKeyword, setHotelKeyword] = useState('酒店')
  const [foodKeyword, setFoodKeyword] = useState(profile.foodSearch)
  const [guide, setGuide] = useState<NearbyGuide | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [copied, setCopied] = useState(false)
  const foodSection = useRef<HTMLElement>(null)
  const staySection = useRef<HTMLElement>(null)
  const autoStarted = useRef(false)
  const request = useRef(0)
  useEffect(() => () => { request.current += 1 }, [])
  const searchWords = `${bundle.input.city} ${bundle.input.keywords} 住宿 美食`
  const simulated = guide?.hotels.evidence.data_type === 'simulated' || guide?.meals.some(meal => meal.candidates.evidence.data_type === 'simulated')
  const stayPhoto = stayAreaPhoto ?? profile.itineraryPhoto ?? profile.banner

  const search = useCallback(async (refresh: boolean) => {
    autoStarted.current = true
    const sequence = ++request.current
    setLoading(true)
    setError(null)
    try {
      const result = await findNearby(bundle.input, candidate, day, hotelKeyword.trim(), foodKeyword.trim(), refresh)
      if (sequence === request.current) setGuide(result)
    } catch (caught) {
      if (sequence === request.current) setError(caught instanceof Error ? caught.message : '附近地点查询未完成。')
    } finally {
      if (sequence === request.current) setLoading(false)
    }
  }, [bundle.input, candidate, day, hotelKeyword, foodKeyword, setGuide, setLoading, setError])

  useEffect(() => {
    if (!searchable || !day || busy || autoStarted.current) return
    const observer = new IntersectionObserver(entries => {
      if (!entries.some(entry => entry.isIntersecting) || autoStarted.current) return
      observer.disconnect()
      void search(false)
    }, { rootMargin: '0px 0px 100px' })
    if (foodSection.current) observer.observe(foodSection.current)
    if (staySection.current) observer.observe(staySection.current)
    return () => observer.disconnect()
  }, [searchable, day, busy, search])

  return <div className="guide-extras" data-testid="stay-food">
    <section ref={foodSection} id="food" className="guide-section food-section" data-testid={guide ? 'nearby-results' : undefined}>
      <Reveal className={`food-intro${profile.foodPhoto ? ' with-photo' : ''}`}>
        <div>
          <h2>一城一味</h2>
          <p>{profile.eatingArea ?? '在当天景点附近找个地方歇歇脚，顺便尝尝当地的味道。'}</p>
          {profile.specialties.length > 0 && <ul className="specialties" aria-label="当地风味">{profile.specialties.map(dish => <li key={dish}>{dish}</li>)}</ul>}
        </div>
        {profile.foodPhoto && <TravelPhoto photo={profile.foodPhoto} className="food-photo" fallback={false} sizes="(max-width: 700px) 92vw, 46vw" />}
      </Reveal>
      {profile.foodFeature && <Reveal className="food-intro food-feature with-photo">
        <TravelPhoto photo={profile.foodFeature.photo} className="food-photo" fallback={false} sizes="(max-width: 700px) 92vw, 46vw" />
        <div><h3>{profile.foodFeature.title}</h3><p>{profile.foodFeature.description}</p></div>
      </Reveal>}
      {searchable ? <form className="guide-search" onSubmit={event => { event.preventDefault(); void search(true) }} aria-busy={loading}>
        <label className="field"><span>哪一天</span><select value={day} disabled={loading} onChange={event => { setDay(event.target.value); setGuide(null) }} data-testid="guide-day">{dates.map(date => <option key={date}>{date}</option>)}</select></label>
        <label className="field"><span>想吃什么</span><input value={foodKeyword} maxLength={100} disabled={loading} onChange={event => { setFoodKeyword(event.target.value); setGuide(null) }} data-testid="food-keyword" /></label>
        <label className="field"><span>住宿关键词</span><input value={hotelKeyword} maxLength={100} disabled={loading} onChange={event => { setHotelKeyword(event.target.value); setGuide(null) }} data-testid="hotel-keyword" /></label>
        <button type="submit" className="tour-button subtle-button" disabled={loading || busy || !day || !hotelKeyword.trim() || !foodKeyword.trim()}
          data-testid="search-nearby">{loading ? '正在找附近地点…' : '查找附近美食与住宿'} <Icon name="arrow" size={17} /></button>
      </form> : <p className="activity-note">当前路线缺少可定位的景点，暂时无法按日搜索附近地点。</p>}
      {error && <p role="alert" className="travel-callout issue-callout">{error}</p>}
      {simulated && <p className="activity-note">下方附近地点为演示数据。</p>}
      {guide?.meals.map(meal => <section key={meal.period} className="meal-suggestions">
        <h3>{meal.period === 'lunch' ? '午餐' : '晚餐'} · {meal.suggested_time}</h3><p>{meal.anchor.name}附近</p>
        {!!meal.candidates.data?.length && <div className="meal-results">{meal.candidates.data.map((place, index) => <article key={place.poi_id}>
          <PlaceLocation place={place} />{index === 0 && meal.route && <p>{routeText(meal.route.selected)}</p>}
        </article>)}</div>}
        {!meal.candidates.data?.length && <p>{meal.candidates.status === 'PASS' ? '没有搜到符合条件的餐饮地点，试试别的关键词。' : '附近餐饮地点暂时查不到，请稍后再试。'}</p>}
        <p className="activity-note">{meal.note}</p>
      </section>)}
    </section>
    <section ref={staySection} className="guide-section stay-section" id="stay">
      <Reveal className={`stay-intro${stayPhoto ? ' with-photo' : ''}`}>
        <div><h2>找个舒服的地方住下</h2><p>{profile.stayNote ?? '可以先看离最后一站近的区域，再核对第二天出发是否方便。'}</p></div>
        {stayPhoto && <TravelPhoto photo={stayPhoto} className="food-photo" sizes="(max-width: 700px) 92vw, 37vw" />}
      </Reveal>
      {candidate.lodging && <div className="chosen-hotel"><Icon name="pin" size={22} /><div><strong>这份方案已按 {candidate.lodging.name} 计算交通</strong><p>房态、价格和入住条件请向酒店确认。</p></div></div>}
      {guide ? <div className="stay-results">
        <h3>建议住在 {guide.area.name}</h3><p>可以先看看这天要去的地方附近有哪些住处。{simulated ? '以下地点为演示数据。' : '地点参考高德地图。'}</p>
        <div className="stay-list">{(guide.hotels.data ?? []).map(place => <article key={place.poi_id}>
          <PlaceLocation place={place} />
          {guide.hotel_routes?.hotel_id === place.poi_id && <p>当天到住处 · {routeText(guide.hotel_routes.to_hotel.selected)}{guide.hotel_routes.next_morning && <><br />次日出发 · {routeText(guide.hotel_routes.next_morning.selected)}</>}</p>}
          <button type="button" className="tour-button subtle-button" disabled={busy || !place.location} onClick={() => onChooseStay(place)} data-testid="choose-stay">按此住处重算交通 <Icon name="arrow" size={16} /></button>
        </article>)}</div>
        {!guide.hotels.data?.length && <p>{guide.hotels.status === 'PASS' ? '没有搜到符合条件的住宿，试试别的关键词。' : '附近住宿暂时查不到，请稍后再试。'}</p>}
        <details className="travel-details"><summary>查看附近地点与交通依据</summary><p>{guide.area.basis}</p><p>{guide.note}</p><pre>{JSON.stringify(guide, null, 2)}</pre></details>
      </div> : searchable && (loading ? <p role="status">正在查找行程附近的住处…</p> : <p><a href="#food">按当天行程找附近住处 <Icon name="arrow" size={16} /></a></p>)}
      <div className="external-options">
        <h3>到其他平台看看</h3><p>搜索词 · {searchWords}</p>
        <nav aria-label="外部旅行平台">{externalPlatforms.map(platform => <a key={platform.name} href={platform.url} target="_blank" rel="noreferrer">{platform.name} <Icon name="arrow" size={16} /></a>)}</nav>
        <button type="button" className="text-button" onClick={async () => { try { await navigator.clipboard.writeText(searchWords); setCopied(true) } catch { setCopied(false) } }}>{copied ? '已复制搜索词' : '复制搜索词'}</button>
        <p className="activity-note">价格、评分、营业时间、余票和房态请在平台或到店核对。</p>
      </div>
    </section>
  </div>
}
