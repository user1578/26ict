import { useState, type ReactNode } from 'react'
import { transportLabels } from '../services/guide.ts'
import { formLegs, intercityModes, journeyDates, MAX_STOPS, MAX_TRAVEL_DAYS, stopWithPlace, type FormStop, type TransferFields } from '../services/journey.ts'
import { endpoint, type Endpoint, type MapPlace } from '../services/placeSearch.ts'
import { newId } from '../services/planner.ts'
import type { TransportMode } from '../services/recommendations.ts'
import { addDays } from '../services/time.ts'
import { ChinaMap } from './ChinaMap.tsx'
import { PlaceField } from './PlaceField.tsx'
import { Icon } from './ui.tsx'

export interface TripFormValues {
  origin: Endpoint
  stops: FormStop[]
  roundTrip: boolean
  transfers: Record<string, TransferFields>
  arrivalTime: string
  returnTime: string
  keywords: string
  otherCosts: string
  startDate: string
  endDate: string
  partySize: string
  budget: string
  walkingLimit: string
  allowedModes: TransportMode[]
  stayTogether: boolean
}

const modes: TransportMode[] = ['transit', 'bicycling', 'walking', 'driving']
const emptyTransfer: TransferFields = { mode: '', depart: '', arrive: '', cost: '' }

export function ExplorePage({ values, busy, progress, formError, demo, messages, onChange, onSubmit }: {
  values: TripFormValues; busy: boolean; progress: string | null; formError: string | null; demo: boolean; messages: ReactNode
  onChange: (patch: Partial<TripFormValues>) => void; onSubmit: () => void
}) {
  const [target, setTarget] = useState(values.stops[0]?.id ?? 'origin')
  const [preview, setPreview] = useState<MapPlace | null>(null)
  const multiple = values.stops.length > 1
  const calendar = journeyDates(values.startDate, values.stops)
  const legs = multiple ? formLegs(values.startDate, values.stops, values.roundTrip, values.origin.text) : []

  function editStop(id: string, patch: Partial<FormStop>) {
    onChange({ stops: values.stops.map(stop => stop.id === id ? { ...stop, ...patch } : stop) })
  }

  function choose(value: Endpoint, id: string) {
    if (value.place) setPreview(value.place)
    if (id === 'origin') { onChange({ origin: value }); return }
    onChange({ stops: values.stops.map(stop => stop.id === id ? stopWithPlace(stop, value) : stop) })
  }

  function addStop(place?: MapPlace) {
    if (values.stops.length >= MAX_STOPS) return
    const id = newId('stop')
    const next = stopWithPlace({ id, endpoint: endpoint(''), days: '2', arrivalPlace: '', departurePlace: '' },
      place ? { text: place.name, place } : endpoint(''))
    onChange({ stops: [...values.stops, next] })
    setTarget(id)
    setPreview(place ?? null)
  }

  function reorder(index: number, direction: -1 | 1) {
    const stops = [...values.stops]
    const [stop] = stops.splice(index, 1)
    if (!stop) return
    stops.splice(index + direction, 0, stop)
    onChange({ stops })
    setPreview(null)
  }

  function remove(id: string) {
    const stops = values.stops.filter(stop => stop.id !== id)
    if (!stops.length) return
    onChange({ stops })
    if (target === id) setTarget(stops[0]!.id)
    setPreview(null)
  }

  function setTransfer(key: string, patch: Partial<TransferFields>) {
    onChange({ transfers: { ...values.transfers, [key]: { ...(values.transfers[key] ?? emptyTransfer), ...patch } } })
  }

  return <main id="main" className="tour-page explore-page explorer-shell" data-testid="explore-page">
    <header className="explore-heading">
      <h1>下一站，想去哪里？</h1>
      <p>从地图上挑几个地方，再按想去的顺序排好。</p>
    </header>
    {messages}
    <div className="explore-grid">
      <ChinaMap origin={values.origin} stops={values.stops} roundTrip={multiple && values.roundTrip} target={target} setTarget={setTarget}
        preview={preview} setPreview={setPreview} busy={busy} onChoose={(place, id) => choose({ text: place.name, place }, id)}
        onAdd={!demo && values.stops.length < MAX_STOPS ? addStop : undefined} />
      <form className="explore-form" onSubmit={event => { event.preventDefault(); onSubmit() }} aria-busy={busy}>
        <h2>安排这趟旅行</h2>
        <fieldset disabled={busy} className="trip-fields">
          <div className="route-form-stops">
            <PlaceField label="从哪里出发" placeholder="城市或地点" value={values.origin} testId="field-origin" disabled={busy}
              remoteEnabled={!demo} onChange={value => choose(value, 'origin')} onFocus={() => setTarget('origin')} />
            {values.stops.map((stop, index) => <div key={stop.id} className={`destination-field${multiple ? ' multiple-stop' : ''}`} data-testid="destination-stop">
              <PlaceField label={multiple ? `第 ${index + 1} 站` : '想去哪里'} placeholder="城市、区县或地点" value={stop.endpoint}
                testId={index === 0 ? 'field-city' : `field-stop-${index + 1}`} disabled={busy} remoteEnabled={!demo}
                onChange={value => choose(value, stop.id)} onFocus={() => setTarget(stop.id)} />
              {multiple && <>
                <label className="field stay-days"><span>停留天数</span><input data-testid="stay-days" type="number" min="1" max={MAX_TRAVEL_DAYS} step="1" required
                  value={stop.days} onChange={event => editStop(stop.id, { days: event.target.value })} /></label>
                <div className="stop-order" aria-label={`调整第 ${index + 1} 站顺序`}>
                  <button className="icon-btn" type="button" aria-label={`上移第 ${index + 1} 站`} disabled={index === 0} onClick={() => reorder(index, -1)}>↑</button>
                  <button className="icon-btn" type="button" aria-label={`下移第 ${index + 1} 站`} disabled={index === values.stops.length - 1} onClick={() => reorder(index, 1)}>↓</button>
                  <button className="icon-btn" type="button" aria-label={`移除第 ${index + 1} 站`} onClick={() => remove(stop.id)}><Icon name="close" /></button>
                </div>
              </>}
            </div>)}
            {!demo && values.stops.length < MAX_STOPS && <button className="tour-button subtle-button add-stop" type="button" onClick={() => addStop()} data-testid="add-stop"><Icon name="plus" /> 加一站</button>}
          </div>
          <div className="form-pair date-fields">
            <label className="field"><span>出发日期</span><input type="date" required value={values.startDate} onChange={event => onChange({ startDate: event.target.value })} /></label>
            <label className="field"><span>{multiple ? values.roundTrip ? '返回出发地日期' : '旅行结束日期' : '返回日期'}</span>
              <input type="date" required readOnly={multiple} min={values.startDate || undefined} max={values.startDate ? addDays(values.startDate, MAX_TRAVEL_DAYS-1) : undefined}
                value={multiple ? calendar.end : values.endDate} onChange={event => onChange({ endDate: event.target.value })} /></label>
          </div>
          {multiple && <div className="travel-days-row">
            <span>{calendar.valid ? `共 ${calendar.duration} 天，含跨城日` : '各站至少停留 1 天，全程最多 30 天。'}</span>
            <label className="together-field"><input type="checkbox" checked={values.roundTrip} onChange={event => onChange({ roundTrip: event.target.checked })} />最后回到出发地</label>
          </div>}
          <div className="form-pair size-fields">
            <label className="field"><span>同行人数</span><input type="number" min="1" max="10" step="1" required value={values.partySize} onChange={event => onChange({ partySize: event.target.value })} /></label>
            <label className="field"><span>全程预算（元）</span><input type="text" inputMode="decimal" required value={values.budget} onChange={event => onChange({ budget: event.target.value })} /></label>
          </div>
          <fieldset className="transport-field"><legend>城内出行方式 <small>可多选</small></legend>
            <div className="transport-grid">{modes.map(mode => <label className="transport-option" key={mode}>
              <input type="checkbox" data-testid={`mode-${mode}`} checked={values.allowedModes.includes(mode)}
                onChange={event => onChange({ allowedModes: event.target.checked ? [...values.allowedModes, mode] : values.allowedModes.filter(value => value !== mode) })} />
              <span>{transportLabels[mode]}</span>
            </label>)}</div>
          </fieldset>
          {multiple && <details className="travel-preferences transfer-fields"><summary>补充跨城交通（选填）</summary>
            <p>可填已知车次的出发、抵达时间和全团费用。缺少抵达时间时，跨城当天会留给交通。驾车填写出发时间后，可查询参考用时。</p>
            {legs.map(leg => {
              const current = values.transfers[leg.key] ?? emptyTransfer
              return <div className="transfer-form-leg" key={leg.key}>
                <strong>{leg.from} → {leg.to}</strong><small>{leg.date}</small>
                <div className="form-pair">
                  <label className="field"><span>跨城方式</span><select value={current.mode} onChange={e => setTransfer(leg.key, { mode: e.target.value as TransferFields['mode'] })}>
                    <option value="">待确认</option>{Object.entries(intercityModes).map(([mode, label]) => <option key={mode} value={mode}>{label}</option>)}</select></label>
                  <label className="field"><span>全团交通费用（元）</span><input inputMode="decimal" value={current.cost} onChange={e => setTransfer(leg.key, { cost: e.target.value })} /></label>
                  <label className="field"><span>出发（当地时间）</span><input type="datetime-local"
                    value={current.depart} onChange={e => setTransfer(leg.key, { depart: e.target.value })} /></label>
                  <label className="field"><span>抵达（当地时间）</span><input type="datetime-local"
                    value={current.arrive} onChange={e => setTransfer(leg.key, { arrive: e.target.value })} /></label>
                </div>
              </div>
            })}
          </details>}
          <details className="travel-preferences"><summary>更多偏好</summary>
            {values.stops.map((stop, index) => <div className="form-pair" key={stop.id}>
              {multiple && <strong className="wide-field">第 {index + 1} 站 · {stop.endpoint.text}</strong>}
              <label className="field"><span>抵达地点</span><input value={stop.arrivalPlace} maxLength={200} onChange={e => editStop(stop.id, { arrivalPlace: e.target.value })} /></label>
              <label className="field"><span>离开车站或地点</span><input value={stop.departurePlace} maxLength={200} onChange={e => editStop(stop.id, { departurePlace: e.target.value })} /></label>
            </div>)}
            <div className="form-pair">
              {!multiple && <><label className="field"><span>抵达时间</span><input type="time" required value={values.arrivalTime} onChange={event => onChange({ arrivalTime: event.target.value })} /></label>
                <label className="field"><span>返程到站截止</span><input type="time" required value={values.returnTime} onChange={event => onChange({ returnTime: event.target.value })} /></label></>}
              <label className="field"><span>每段步行上限</span><select data-testid="walking-preference" value={values.walkingLimit} onChange={event => onChange({ walkingLimit: event.target.value })}>
                <option value="">不限</option>{[0, 10, 15, 20, 30, 45, 60, 90, 120].map(minutes => <option key={minutes} value={minutes}>{minutes} 分钟</option>)}
              </select></label>
              <label className="field"><span>其他费用估算（元）</span><input inputMode="decimal" placeholder={multiple ? '如餐饮、住宿' : '如餐饮、住宿、车票'} value={values.otherCosts} onChange={event => onChange({ otherCosts: event.target.value })} /></label>
              <label className="field wide-field"><span>想逛什么</span><input value={values.keywords} maxLength={200} onChange={event => onChange({ keywords: event.target.value })} /></label>
            </div>
            <label className="together-field"><input type="checkbox" checked={values.stayTogether} onChange={event => onChange({ stayTogether: event.target.checked })} />同伴尽量一起活动</label>
          </details>
        </fieldset>
        {demo && <p className="tour-form-note">这是武汉示例行程。地点与变动为演示数据。</p>}
        {formError && <p className="tour-form-error" role="alert">{formError}</p>}
        {progress && <p className="tour-form-progress" role="status"><span className="loading-mark" />{progress}</p>}
        <button className="tour-button generate-button" data-testid="create-trip" type="submit" disabled={busy}>生成旅行攻略 <Icon name="arrow" size={19} /></button>
      </form>
    </div>
  </main>
}
