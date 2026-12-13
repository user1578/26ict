import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { ExplorePage, type TripFormValues } from './components/ExplorePage.tsx'
import { GuidePage } from './components/GuidePage.tsx'
import { JourneyPage } from './components/JourneyPage.tsx'
import { HistoryDrawer } from './components/HistoryDrawer.tsx'
import { HomePage } from './components/HomePage.tsx'
import { SignalSheet } from './components/SignalSheet.tsx'
import { SiteFooter, SiteHeader } from './components/SiteLayout.tsx'
import { CheckList, Icon } from './components/ui.tsx'
import { useTheme } from './hooks/useTheme.ts'
import { lastTripId, pageUrl, readPage, readTripId, rememberTripId, type Page } from './lib/url.ts'
import { ApiError, describeApiError } from './services/apiError.ts'
import { createApi, resolveApiMode } from './services/client.ts'
import { registerPlaces } from './services/dataset.ts'
import { createJourneyDraft, createJourneyTrip, replanJourney } from './services/httpApi.ts'
import { endpoint, resolvePlace, type Endpoint } from './services/placeSearch.ts'
import { farePattern, formLegs, journeyDates, journeyPlace, MAX_TRAVEL_DAYS, recommendJourney, registerJourneyPlaces, stopWithPlace, transferInput, type JourneyBundle, type JourneyInput } from './services/journey.ts'
import { recommend, readPlanning, savePlanning, type PlanningBundle, type PlanningInput, type Recommendation, type Place } from './services/recommendations.ts'
import { buildCandidatePlans, buildClosureEvent, buildCreateTripRequest, buildDelayEvent, buildDraftRequests, newId, nextEventId, type TripFormInput } from './services/planner.ts'
import { addDays, formatDate, formatTime } from './services/time.ts'
import type { DraftView, PutEventRequest, TripView, Validation, VersionView } from './types.ts'

function initialForm(demo: boolean): TripFormValues {
  const today = formatDate(new Date().toISOString())
  const destination = endpoint(demo ? '武汉' : '杭州')
  const station = destination.place?.station ?? destination.text
  return {
    origin: endpoint('上海'), stops: [{ id: 'first', endpoint: destination, days: '2', arrivalPlace: station, departurePlace: station }],
    roundTrip: false, transfers: {},
    startDate: addDays(today, 1), endDate: addDays(today, 2), arrivalTime: '09:00', returnTime: '17:00',
    keywords: '风景名胜', otherCosts: '', partySize: '3', budget: '1300', walkingLimit: '20',
    allowedModes: ['transit', 'walking'], stayTogether: true,
  }
}

function restoreJourneyForm(input: JourneyInput): TripFormValues {
  const placeEndpoint = (place: JourneyInput['origin']): Endpoint => ({ text: place.name,
    place: { ...endpoint(place.name).place, name: place.name, planning_city: place.city, location: place.location, kind: 'area' } })
  const localTime = (value: string | null) => value ? `${formatDate(value)}T${formatTime(value)}` : ''
  return {
    ...initialForm(false), origin: placeEndpoint(input.origin), roundTrip: input.round_trip,
    stops: input.stops.map(stop => ({ id: stop.stop_id, endpoint: placeEndpoint(stop), days: String(stop.days),
      arrivalPlace: stop.arrival_place, departurePlace: stop.departure_place })),
    transfers: Object.fromEntries(input.transfers.map(leg => [`${leg.from_id}:${leg.to_id}`,
      { mode: leg.mode ?? '', depart: localTime(leg.departure_at), arrive: localTime(leg.arrival_at), cost: leg.cost_cny ?? '' }])),
    startDate: input.start_date, endDate: input.end_date, partySize: String(input.party_size), budget: input.budget_cny,
    keywords: input.keywords, otherCosts: input.other_costs_cny ?? '', allowedModes: input.allowed_modes,
    walkingLimit: input.max_walking_minutes_per_leg === null ? '' : String(input.max_walking_minutes_per_leg), stayTogether: input.stay_together,
  }
}

const recoverable = new Set(['revision_conflict', 'draft_token_conflict', 'draft_stale', 'event_set_conflict'])
type RouteState = { page: Page; tripId: string | null }
const readRoute = (): RouteState => ({ page: readPage(), tripId: readTripId() })

export default function App() {
  const [mode] = useState(resolveApiMode)
  const simulationEvents = mode === 'real' && import.meta.env.DEV && import.meta.env.VITE_TRAVELGUARD_SIMULATION_EVENTS === 'true'
  const api = useMemo(() => createApi(mode), [mode])
  const { theme, toggle } = useTheme()
  const [route, setRoute] = useState(readRoute)
  const routeRef = useRef(route)
  const [form, setForm] = useState(() => initialForm(mode === 'mock'))
  const [formError, setFormError] = useState<string | null>(null)
  const [progress, setProgress] = useState<string | null>(null)
  const busy = progress !== null
  const [error, setError] = useState<string | null>(null)
  const [errorValidation, setErrorValidation] = useState<Validation | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [planning, setPlanning] = useState<PlanningBundle | null>(null)
  const [journey, setJourney] = useState<JourneyBundle | null>(null)
  const [trip, setTrip] = useState<TripView | null>(null)
  const [drafts, setDrafts] = useState<DraftView[]>([])
  const [versions, setVersions] = useState<VersionView[]>([])
  const [selectedDraftId, setSelectedDraftId] = useState<string | null>(null)
  const [sheet, setSheet] = useState<'signal' | 'history' | null>(null)
  const [failedRestore, setFailedRestore] = useState<string | null>(null)

  const guideId = mode === 'real' ? trip?.trip_id ?? (planning || journey ? null : lastTripId()) : null
  const restoring = mode === 'real' && route.page === 'guide' && !!route.tripId && route.tripId !== trip?.trip_id && route.tripId !== failedRestore

  function clearMessages() {
    setError(null)
    setErrorValidation(null)
    setNotice(null)
  }

  const navigate = useCallback((page: Page, tripId: string | null, replace = false) => {
    const next = { page, tripId: page === 'guide' && mode === 'real' ? tripId : null }
    const url = pageUrl(page, mode, tripId)
    if (`${location.pathname}${location.search}` !== url) {
      if (replace) window.history.replaceState(null, '', url)
      else window.history.pushState(null, '', url)
    }
    setSheet(null)
    routeRef.current = next
    setRoute(next)
  }, [mode])

  function openPage(page: Page) {
    clearMessages()
    if (page === 'guide') setFailedRestore(null)
    navigate(page, page === 'guide' ? guideId : null)
  }

  function changeForm(patch: Partial<TripFormValues>) {
    setForm(previous => ({ ...previous, ...patch }))
    setFormError(null)
  }

  const readTripState = useCallback(async (id: string) => {
    const [savedTrip, savedDrafts, savedVersions] = await Promise.all([api.getTrip(id), api.getDrafts(id), api.getVersions(id)])
    registerJourneyPlaces([savedTrip.current_plan.plan, ...savedVersions.map(item => item.plan), ...savedDrafts.map(item => item.plan)])
    return { savedTrip, savedDrafts, savedVersions: savedVersions.length ? savedVersions : [savedTrip.current_plan] }
  }, [api])

  const refresh = useCallback(async (id: string) => {
    const { savedTrip, savedDrafts, savedVersions } = await readTripState(id)
    setTrip(savedTrip)
    setDrafts(savedDrafts)
    setVersions(savedVersions)
    return savedTrip
  }, [readTripState])

  async function handleError(caught: unknown, id?: string) {
    setError(describeApiError(caught))
    setErrorValidation(caught instanceof ApiError ? caught.validation ?? null : null)
    if (id && caught instanceof ApiError && recoverable.has(caught.code)) {
      try {
        await refresh(id)
        setNotice('行程已有更新，请查看最新版本，再选择调整方案。')
      } catch { /* Retain the actionable error from the original operation. */ }
    }
  }

  function rememberTrip(saved: TripView) {
    if (mode === 'real') {
      rememberTripId(saved.trip_id)
      if (routeRef.current.page === 'guide') navigate('guide', saved.trip_id, true)
    }
  }

  async function handleCreate() {
    if (busy) return
    const partySize = Number(form.partySize)
    const budget = form.budget.trim()
    const otherCosts = form.otherCosts.trim()
    const walkingLimit = form.walkingLimit.trim() === '' ? null : Number(form.walkingLimit)
    const multiple = form.stops.length > 1
    const firstStop = form.stops[0]!
    const calendar = journeyDates(form.startDate, form.stops)
    const endDate = multiple ? calendar.end : form.endDate
    if (!form.allowedModes.length) { setFormError('请至少选择一种出行方式'); return }
    if (!form.origin.text.trim() || form.stops.some(stop => !stop.endpoint.text.trim())) { setFormError('请填写出发地和所有目的地。'); return }
    if (!form.startDate || !endDate || endDate < form.startDate || endDate > addDays(form.startDate, MAX_TRAVEL_DAYS-1)) {
      setFormError(`行程可选 1 到 ${MAX_TRAVEL_DAYS} 天，结束日期不能早于出发日期。`); return
    }
    if (!multiple && form.startDate === endDate && form.arrivalTime >= form.returnTime) {
      setFormError('当天抵达时间须早于返程到站时间。'); return
    }
    if (!Number.isInteger(partySize) || partySize < 1 || partySize > 10) { setFormError('同行人数可选 1 到 10 人。'); return }
    if (!farePattern.test(budget) || !/[1-9]/.test(budget)) { setFormError('预算须大于 0，最多两位小数。'); return }
    if (otherCosts && !farePattern.test(otherCosts)) { setFormError('其他费用须为非负金额，最多两位小数。'); return }
    if (walkingLimit !== null && (!Number.isInteger(walkingLimit) || walkingLimit < 0 || walkingLimit > 240)) {
      setFormError('每段步行上限须在 0 到 240 分钟之间。'); return
    }
    if (!form.keywords.trim()) { setFormError('请在更多偏好里填写想逛的景点类型。'); return }
    let transfers: JourneyInput['transfers'] = []
    if (multiple) {
      try {
        transfers = transferInput(formLegs(form.startDate, form.stops, form.roundTrip, form.origin.text), form.transfers)
      } catch (caught) {
        setFormError(describeApiError(caught))
        return
      }
    }

    clearMessages()
    setFormError(null)
    setProgress(mode === 'real' ? '正在查找出发地和目的地…' : '正在准备武汉演示行程…')
    const submittedRoute = routeRef.current
    try {
      if (mode === 'real') {
        const [origin, places] = await Promise.all([resolvePlace(form.origin, '出发地'),
          Promise.all(form.stops.map((stop, index) => resolvePlace(stop.endpoint, `第 ${index + 1} 站`)))])
        const stops = form.stops.map((stop, index) => {
          const place = places[index]!
          const anchor = place.station ?? place.name
          return { ...stop, endpoint: { text: place.name, place }, arrivalPlace: stop.arrivalPlace.trim() || anchor,
            departurePlace: stop.departurePlace.trim() || anchor }
        })
        const originEndpoint = { text: origin.name, place: origin }
        const common = { keywords: form.keywords.trim(), start_date: form.startDate, end_date: endDate, party_size: partySize,
          budget_cny: budget, max_walking_minutes_per_leg: walkingLimit, stay_together: form.stayTogether,
          other_costs_cny: otherCosts || null, allowed_modes: form.allowedModes }
        setForm(previous => ({ ...previous, origin: originEndpoint, stops }))
        if (multiple) {
          setProgress('正在按城市查询路线和天气，计算跨城衔接与全程预算…')
          const bundle = await recommendJourney({ ...common, origin: journeyPlace(origin), round_trip: form.roundTrip, transfers,
            stops: stops.map((stop, index) => ({ ...journeyPlace(places[index]!), stop_id: stop.id, days: Number(stop.days),
              arrival_place: stop.arrivalPlace, departure_place: stop.departurePlace })) })
          setJourney(bundle)
          setPlanning(null)
        } else {
          const destination = places[0]!
          const stop = stops[0]!
          const query: PlanningInput = { ...common, origin_city: origin.name, city: destination.planning_city,
            arrival_station: stop.arrivalPlace, return_station: stop.departurePlace, arrival_time: form.arrivalTime, return_time: form.returnTime }
          setProgress('正在查询地图、天气和路线…')
          const bundle = { ...await recommend(query), map_selection: { origin: originEndpoint, destination: stop.endpoint } }
          registerPlaces(bundle.places)
          setPlanning(bundle)
          setJourney(null)
        }
        setTrip(null)
        setDrafts([])
        setVersions([])
      } else {
        if (firstStop.endpoint.place?.name !== '武汉') { setFormError('演示行程只提供武汉样例，请选择武汉。'); return }
        const input: TripFormInput = {
          city: '武汉', startDate: form.startDate, endDate: form.endDate, partySize, budgetCny: budget,
          walkingLimit, returnTime: form.returnTime, stayTogether: form.stayTogether,
        }
        const created = await api.createTrip(buildCreateTripRequest(input))
        setPlanning(null)
        setJourney(null)
        setTrip(created)
        setDrafts([])
        setVersions([created.current_plan])
        setNotice('已创建武汉演示行程。旅行地点、费用和变动均为模拟。')
      }
      setSelectedDraftId(null)
      if (routeRef.current === submittedRoute) navigate('guide', null)
    } catch (caught) {
      await handleError(caught)
    } finally { setProgress(null) }
  }

  async function handleJourneyStay(stopId: string, place: Place) {
    if (!journey || busy) return
    clearMessages()
    setProgress('正在按所选住处更新城内交通及全程预算…')
    try {
      const input = { ...journey.input, stops: journey.input.stops.map(stop => stop.stop_id === stopId
        ? { ...stop, lodging_poi_id: place.poi_id, lodging_name: place.name } : stop) }
      const next = await recommendJourney(input)
      setJourney(next)
      const city = next.segments.find(segment => segment.stop_id === stopId)
      setNotice(city?.planning?.candidates.some(option => option.lodging?.poi_id === place.poi_id)
        ? `已按 ${place.name} 的位置更新交通与费用参考。` : `暂未核实 ${place.name} 的住宿路线，请核对位置。`)
    } catch (caught) { await handleError(caught) }
    finally { setProgress(null) }
  }

  async function handleChooseStay(place: Place) {
    if (!planning || busy) return
    clearMessages()
    setProgress('正在按所选住处重新查询交通…')
    try {
      const input = { ...planning.input, lodging_poi_id: place.poi_id, lodging_name: place.name }
      const bundle = { ...await recommend(input, trip?.trip_id), map_selection: planning.map_selection }
      registerPlaces(bundle.places)
      setPlanning(bundle)
      if (trip) savePlanning(trip.trip_id, bundle)
      if (bundle.candidates.some(candidate => candidate.lodging?.poi_id === place.poi_id)) {
        setNotice(`已按 ${place.name} 的位置更新路线。房态、价格和入住条件请向酒店确认。`)
      } else {
        setNotice(`这次未能核实 ${place.name} 的位置，住宿交通还需确认。`)
      }
    } catch (caught) { await handleError(caught, trip?.trip_id) }
    finally { setProgress(null) }
  }

  async function handleSave(candidate: Recommendation) {
    if (!planning || busy || candidate.validation.overall !== 'PASS') return
    clearMessages()
    setProgress('正在保存行程…')
    try {
      const created = await api.createTrip({ ...planning.trip_request, request_id: newId('create'), trip_id: newId('trip'), plan: candidate.plan })
      setTrip(created)
      setDrafts([])
      setVersions([created.current_plan])
      savePlanning(created.trip_id, planning)
      rememberTrip(created)
      setNotice('已保存为正式行程 V1。')
    } catch (caught) { await handleError(caught) }
    finally { setProgress(null) }
  }

  async function handleJourneySave(proposalId: string) {
    if (mode !== 'real' || busy) return
    clearMessages()
    setProgress('正在保存全程行程…')
    try {
      const saved = await createJourneyTrip({ request_id: newId('create'), trip_id: newId('trip'), proposal_id: proposalId })
      registerJourneyPlaces([saved.current_plan.plan])
      setTrip(saved)
      setJourney(null)
      setDrafts([])
      setVersions([saved.current_plan])
      rememberTrip(saved)
      setNotice('已保存整趟多城旅行为正式行程 V1。')
    } catch (caught) { await handleError(caught) }
    finally { setProgress(null) }
  }

  async function updateJourneyRecommendations(fresh: TripView) {
    const bundle = await replanJourney(fresh.trip_id)
    const options = bundle.candidates.flatMap(candidate => candidate.proposal_id && candidate.validation.overall === 'PASS'
      ? [candidate.proposal_id] : [])
    for (const proposal_id of options) {
      await createJourneyDraft(fresh.trip_id, { proposal_id, request_id: newId('draft-request'), draft_id: newId('draft'),
        base_version: fresh.current_version, event_revision: fresh.event_revision, history_revision: fresh.history_revision })
    }
    await refresh(fresh.trip_id)
    setSelectedDraftId(null)
    return options.length
  }

  async function updateRecommendations(fresh: TripView, context: PlanningBundle) {
    const bundle = { ...await recommend(context.input, fresh.trip_id), map_selection: context.map_selection }
    registerPlaces(bundle.places)
    const eligible = bundle.candidates.filter(candidate => candidate.validation.overall === 'PASS')
    const requests = buildDraftRequests(fresh, eligible.map(candidate => ({
      key: candidate.profile, label: candidate.label, description: candidate.reason, plan: candidate.plan,
    })))
    setPlanning(bundle)
    savePlanning(fresh.trip_id, bundle)
    try {
      for (const request of requests) await api.createDraft(fresh.trip_id, request)
    } catch (caught) {
      try { await refresh(fresh.trip_id) } catch { /* Keep the original draft submission error. */ }
      throw caught
    }
    await refresh(fresh.trip_id)
    setSelectedDraftId(null)
    return requests.length
  }

  async function handleRequery() {
    if (!trip || (!planning && !trip.current_plan.plan.journey) || busy) return
    clearMessages()
    setProgress('正在核对最新变动，查询可用的调整方案…')
    try {
      const fresh = await api.getTrip(trip.trip_id)
      const count = fresh.current_plan.plan.journey ? await updateJourneyRecommendations(fresh)
        : planning ? await updateRecommendations(fresh, planning) : 0
      setNotice(count ? `已找到 ${count} 份可以比较和确认的调整方案。` : '已更新建议。还有条件待核实，暂不能确认新版本。')
    } catch (caught) { await handleError(caught, trip.trip_id) }
    finally { setProgress(null) }
  }

  async function reportEvent(build: (fresh: TripView) => PutEventRequest, label: string) {
    if (!trip || busy) return
    clearMessages()
    setSheet(null)
    if (mode === 'real' && !planning && !trip.current_plan.plan.journey) {
      setError('当前浏览器没有这趟旅行的原始规划资料。请用原来规划旅行的浏览器打开。')
      return
    }
    setProgress('正在保存你上报的行程变动…')
    try {
      const fresh = await api.getTrip(trip.trip_id)
      await api.putEvent(fresh.trip_id, nextEventId(fresh), build(fresh))
      const updated = await refresh(fresh.trip_id)
      setProgress('正在查看哪些安排需要调整…')
      if (updated.current_plan.plan.journey) {
        const count = await updateJourneyRecommendations(updated)
        setNotice(count ? `已记录${label}，可比较 ${count} 份局部调整草案。`
          : `已记录${label}。目前没有通过核验的局部调整，正式行程仍可查看。`)
      } else if (mode === 'real' && planning) {
        await updateRecommendations(updated, planning)
        setNotice(simulationEvents ? `模拟${label}已记录，当前行程仍可查看。`
          : `${label}已记录。变动核实后可以确认新的安排，当前行程仍可查看。`)
      } else {
        for (const request of buildDraftRequests(updated, buildCandidatePlans(updated))) await api.createDraft(updated.trip_id, request)
        await refresh(updated.trip_id)
        setNotice(`${label}已记录（演示）。可以比较调整方案。`)
      }
    } catch (caught) { await handleError(caught, trip.trip_id) }
    finally { setProgress(null) }
  }

  async function handleConfirm(draft: DraftView) {
    if (!trip || busy || draft.status !== 'pending' || draft.validation.overall !== 'PASS') return
    const extra = planning?.candidates.find(candidate => JSON.stringify(candidate.plan) === JSON.stringify(draft.plan))
    if (mode === 'real' && !trip.current_plan.plan.journey && extra?.validation.overall !== 'PASS') { setError('天气、费用或路线资料还需核实，暂不能确认。'); return }
    clearMessages()
    setProgress('正在保存你确认的行程…')
    try {
      const version = await api.confirmDraft(trip.trip_id, draft.draft_id, {
        request_id: newId('confirm'), base_version: draft.base_version, event_revision: draft.event_revision,
        history_revision: draft.history_revision, user_confirmed: true, confirmed_by: 'demo-user',
      })
      await refresh(trip.trip_id)
      setSelectedDraftId(null)
      setNotice(`已保存为正式行程 V${version.version}。`)
    } catch (caught) { await handleError(caught, trip.trip_id) }
    finally { setProgress(null) }
  }

  useEffect(() => {
    function onPopState() {
      routeRef.current = readRoute()
      setRoute(routeRef.current)
      setSheet(null)
      setFailedRestore(null)
    }
    window.addEventListener('popstate', onPopState)
    return () => window.removeEventListener('popstate', onPopState)
  }, [])

  useEffect(() => {
    const id = route.tripId
    if (!restoring || !id) return
    let active = true
    void readTripState(id).then(({ savedTrip, savedDrafts, savedVersions }) => {
      if (!active) return
      const savedJourney = savedTrip.current_plan.plan.journey
      const cached = savedJourney ? null : readPlanning(id)
      if (savedJourney) setForm(restoreJourneyForm(savedJourney.input))
      if (cached) {
        registerPlaces(cached.places)
        const input = cached.input
        setForm({
          origin: cached.map_selection?.origin ?? endpoint(input.origin_city),
          stops: [{ id: 'first', endpoint: cached.map_selection?.destination ?? endpoint(input.city), days: '2',
            arrivalPlace: input.arrival_station, departurePlace: input.return_station }],
          roundTrip: false, transfers: {}, arrivalTime: input.arrival_time, returnTime: input.return_time,
          startDate: input.start_date, endDate: input.end_date, partySize: String(input.party_size), budget: input.budget_cny,
          keywords: input.keywords, otherCosts: input.other_costs_cny ?? '', allowedModes: input.allowed_modes ?? ['transit', 'walking'],
          walkingLimit: input.max_walking_minutes_per_leg === null ? '' : String(input.max_walking_minutes_per_leg), stayTogether: input.stay_together,
        })
      }
      setPlanning(cached)
      setJourney(null)
      setTrip(savedTrip)
      setDrafts(savedDrafts)
      setVersions(savedVersions)
      setSelectedDraftId(null)
      rememberTripId(id)
    }).catch((caught: unknown) => {
      if (!active) return
      setFailedRestore(id)
      setTrip(null)
      setPlanning(null)
      setError(caught instanceof ApiError && caught.status === 404 ? '没有找到这趟行程，请核对链接。' : describeApiError(caught))
    })
    return () => { active = false }
  }, [route.tripId, restoring, readTripState])

  useEffect(() => { window.scrollTo({ top: 0, behavior: 'instant' }) }, [route.page])

  const selectedDraft = drafts.find(draft => draft.draft_id === selectedDraftId && draft.status === 'pending')
    ?? drafts.find(draft => draft.status === 'pending') ?? null
  const messages = <>
    {notice && <div className="travel-message" role="status"><span>{notice}</span><button type="button" className="icon-btn" aria-label="关闭提示" onClick={() => setNotice(null)}><Icon name="close" /></button></div>}
    {error && <div className="travel-callout issue-callout" role="alert"><strong>这一步未完成</strong><p>{error}</p>
      {errorValidation && <details className="travel-details"><summary>查看原因</summary><CheckList checks={errorValidation.checks} /></details>}</div>}
  </>

  return <div className="travel-site">
    <a href="#main" className="skip-link">跳到主要内容</a>
    <SiteHeader page={route.page} mode={mode} theme={theme} guideId={guideId} onNavigate={openPage} onToggleTheme={toggle} />
    {route.page === 'home' && <HomePage mode={mode} onNavigate={openPage} onChooseCity={city => changeForm({
      stops: [stopWithPlace(form.stops[0]!, endpoint(city))], transfers: {}, roundTrip: false,
    })} />}
    {route.page === 'explore' && <ExplorePage values={form} busy={busy} progress={progress} formError={formError} demo={mode === 'mock'} messages={messages} onChange={changeForm} onSubmit={() => void handleCreate()} />}
    {route.page === 'guide' && journey && !route.tripId && <JourneyPage mode={mode} bundle={journey} stops={form.stops} messages={messages} progress={progress}
      busy={busy} onNavigate={openPage} onSave={id => void handleJourneySave(id)} onChooseStay={(id, place) => void handleJourneyStay(id, place)} />}
    {route.page === 'guide' && (!journey || !!route.tripId) && <GuidePage mode={mode} planning={planning} trip={trip} drafts={drafts} draft={selectedDraft} busy={busy}
      restoring={restoring} messages={messages} progress={progress} onNavigate={openPage} onSave={candidate => void handleSave(candidate)}
      onChooseStay={place => void handleChooseStay(place)} onSignal={() => setSheet('signal')} onHistory={() => setSheet('history')}
      onRefresh={() => void handleRequery()} onSelect={setSelectedDraftId} onConfirm={draft => void handleConfirm(draft)} />}
    {sheet === 'signal' && trip && <SignalSheet trip={trip} busy={busy} real={mode === 'real'} simulation={mode === 'mock' || simulationEvents} onClose={() => setSheet(null)}
      onReportDelay={(activityId, minutes) => void reportEvent(fresh => mode === 'real' && !simulationEvents
        ? { ...buildDelayEvent(fresh, activityId, minutes), source: 'reported', verification_status: 'unverified', evidence_ref: `user-report:${newId('delay')}` }
        : buildDelayEvent(fresh, simulationEvents ? activityId : undefined, simulationEvents ? minutes : undefined), '交通延误')}
      onReportClosure={(poiId, effectiveAt) => void reportEvent(fresh => mode === 'real' && !simulationEvents
        ? { ...buildClosureEvent(fresh, poiId, effectiveAt), source: 'reported', verification_status: 'unverified', evidence_ref: `user-report:${newId('closure')}` }
        : buildClosureEvent(fresh, simulationEvents ? poiId : undefined, simulationEvents ? effectiveAt : undefined), '地点关闭')} />}
    {sheet === 'history' && trip && <HistoryDrawer versions={versions} currentVersion={trip.current_version} onClose={() => setSheet(null)} />}
    <SiteFooter />
  </div>
}
