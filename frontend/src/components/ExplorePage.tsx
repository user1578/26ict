import type { ReactNode } from 'react'
import { transportLabels } from '../services/guide.ts'
import type { Endpoint } from '../services/placeSearch.ts'
import type { TransportMode } from '../services/recommendations.ts'
import { ChinaMap } from './ChinaMap.tsx'
import { PlaceField } from './PlaceField.tsx'
import { Icon } from './ui.tsx'

export interface TripFormValues {
  origin: Endpoint
  destination: Endpoint
  arrivalStation: string
  returnStation: string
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

export function ExplorePage({ values, busy, progress, formError, demo, messages, onChange, onSubmit }: {
  values: TripFormValues; busy: boolean; progress: string | null; formError: string | null; demo: boolean; messages: ReactNode
  onChange: (patch: Partial<TripFormValues>) => void; onSubmit: () => void
}) {
  return <main id="main" className="tour-page explore-page site-width" data-testid="explore-page">
    <header className="explore-heading">
      <h1>下一站，想去哪里？</h1>
      <p>从地图上选一座城，或者搜到你想去的那条街。</p>
    </header>
    {messages}
    <div className="explore-grid">
      <ChinaMap origin={values.origin} destination={values.destination} busy={busy}
        onChoose={(place, field) => onChange({ [field]: { text: place.name, place } })} />
      <form className="explore-form" onSubmit={event => { event.preventDefault(); onSubmit() }} aria-busy={busy}>
        <h2>安排这趟旅行</h2>
        <fieldset disabled={busy} className="trip-fields">
          <div className="form-pair endpoints-fields">
            <PlaceField label="从哪里出发" placeholder="城市或地点" value={values.origin} testId="field-origin" disabled={busy} remoteEnabled={!demo} onChange={origin => onChange({ origin })} />
            <PlaceField label="想去哪里" placeholder="城市、区县或地点" value={values.destination} testId="field-city" disabled={busy} remoteEnabled={!demo} onChange={destination => onChange({ destination })} />
          </div>
          <div className="form-pair date-fields">
            <label className="field"><span>出发日期</span><input type="date" required value={values.startDate} onChange={event => onChange({ startDate: event.target.value })} /></label>
            <label className="field"><span>返回日期</span><input type="date" required min={values.startDate || undefined} value={values.endDate} onChange={event => onChange({ endDate: event.target.value })} /></label>
          </div>
          <div className="form-pair size-fields">
            <label className="field"><span>同行人数</span><input type="number" min="1" max="10" step="1" required value={values.partySize} onChange={event => onChange({ partySize: event.target.value })} /></label>
            <label className="field"><span>总预算（元）</span><input type="text" inputMode="decimal" required value={values.budget} onChange={event => onChange({ budget: event.target.value })} /></label>
          </div>
          <fieldset className="transport-field"><legend>城内出行方式 <small>可多选</small></legend>
            <div className="transport-grid">{modes.map(mode => <label className="transport-option" key={mode}>
              <input type="checkbox" data-testid={`mode-${mode}`} checked={values.allowedModes.includes(mode)}
                onChange={event => onChange({ allowedModes: event.target.checked ? [...values.allowedModes, mode] : values.allowedModes.filter(value => value !== mode) })} />
              <span>{transportLabels[mode]}</span>
            </label>)}</div>
          </fieldset>
          <details className="travel-preferences"><summary>更多偏好</summary>
            <div className="form-pair">
              <label className="field"><span>抵达地点</span><input value={values.arrivalStation} maxLength={200} onChange={event => onChange({ arrivalStation: event.target.value })} /></label>
              <label className="field"><span>返程车站或地点</span><input value={values.returnStation} maxLength={200} onChange={event => onChange({ returnStation: event.target.value })} /></label>
              <label className="field"><span>抵达时间</span><input type="time" required value={values.arrivalTime} onChange={event => onChange({ arrivalTime: event.target.value })} /></label>
              <label className="field"><span>返程到站截止</span><input type="time" required value={values.returnTime} onChange={event => onChange({ returnTime: event.target.value })} /></label>
              <label className="field"><span>每段步行上限</span><select data-testid="walking-preference" value={values.walkingLimit} onChange={event => onChange({ walkingLimit: event.target.value })}>
                <option value="">不限</option>{[0, 10, 15, 20, 30, 45, 60, 90, 120].map(minutes => <option key={minutes} value={minutes}>{minutes} 分钟</option>)}
              </select></label>
              <label className="field"><span>其他费用估算（元）</span><input inputMode="decimal" placeholder="如餐饮、住宿、车票" value={values.otherCosts} onChange={event => onChange({ otherCosts: event.target.value })} /></label>
              <label className="field wide-field"><span>想逛什么</span><input value={values.keywords} maxLength={200} onChange={event => onChange({ keywords: event.target.value })} /></label>
            </div>
            <label className="together-field"><input type="checkbox" checked={values.stayTogether} onChange={event => onChange({ stayTogether: event.target.checked })} />同伴尽量一起活动</label>
          </details>
        </fieldset>
        {demo && <p className="tour-form-note">武汉行程演示，地点和异常均为模拟。</p>}
        {formError && <p className="tour-form-error" role="alert">{formError}</p>}
        {progress && <p className="tour-form-progress" role="status"><span className="loading-mark" />{progress}</p>}
        <button className="tour-button generate-button" data-testid="create-trip" type="submit" disabled={busy}>生成旅行攻略 <Icon name="arrow" size={19} /></button>
      </form>
    </div>
  </main>
}
