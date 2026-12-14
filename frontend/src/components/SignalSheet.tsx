import { useEffect, useRef, useState } from 'react'
import { POI, poiName } from '../services/dataset.ts'
import { addMinutes, formatDate, formatDateTime } from '../services/time.ts'
import type { Activity, TripView } from '../types.ts'
import { Icon } from './ui.tsx'

export function SignalSheet({ trip, busy, onClose, onReportDelay, onReportClosure, real = false, simulation = !real }: {
  trip: TripView; busy: boolean; real?: boolean; simulation?: boolean; onClose: () => void
  onReportDelay: (activityId: string, minutes: number) => void
  onReportClosure: (poiId: string, effectiveAt: string) => void
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const element = dialog.current
    if (!element) return
    element.showModal()
    return () => element.close()
  }, [])

  const activities = trip.current_plan.plan.activities
  const [openedAt] = useState(() => Date.now())
  const journey = trip.current_plan.plan.journey
  const adjustable = real ? activities.filter(activity => !trip.locked_activity_ids.includes(activity.id)
    && (!journey || (Date.parse(activity.end_at) > openedAt && activity.booking_status !== 'confirmed'))) : activities
  const defaultDelay = adjustable.find(activity => activity.poi_id === POI.eastLakeGreenway) ?? adjustable[1] ?? adjustable[0]
  const defaultClosure = real ? adjustable.at(-1) : adjustable.find(activity => activity.poi_id === POI.yellowCraneTower)
  const [delayId, setDelayId] = useState(defaultDelay?.id ?? '')
  const [closureId, setClosureId] = useState(defaultClosure?.id ?? '')
  const [minutes, setMinutes] = useState('45')
  const [closedAt, setClosedAt] = useState(defaultClosure ? `${formatDate(defaultClosure.start_at)}T08:00` : '')
  const delay = adjustable.find(activity => activity.id === delayId)
  const closure = adjustable.find(activity => activity.id === closureId)
  const delayMinutes = Number(minutes)
  const validDelay = Number.isInteger(delayMinutes) && delayMinutes > 0 && delayMinutes <= 1440
  const duplicateDelay = trip.events.some(event => event.active && event.kind === 'train_delay' && event.activity_id === delayId)
  const duplicateClosure = trip.events.some(event => event.active && event.kind === 'poi_closed' && event.poi_id === closure?.poi_id)

  const option = (activity: Activity) => <option key={activity.id} value={activity.id}>{poiName(activity.poi_id)} · {formatDateTime(activity.start_at)}</option>

  return <dialog className="sheet tour-dialog" ref={dialog} onCancel={event => { event.preventDefault(); onClose() }} aria-labelledby="event-dialog-heading" data-testid="signal-sheet">
    <header className="sheet-head"><div><h2 id="event-dialog-heading" className="sheet-title">上报行程变动</h2>
      <p className="sheet-sub">{simulation ? '选择一项模拟事件，体验行程如何调整。' : '告诉我们哪一段受了影响。资料核实后，可以比较方案并确认新版行程。'}</p></div>
      <button type="button" className="icon-btn" onClick={onClose} aria-label="关闭" data-testid="close-signal"><Icon name="close" /></button></header>
    <div className="sheet-body">
      <form className="event-form" onSubmit={event => { event.preventDefault(); if (delay && validDelay) onReportDelay(delay.id, delayMinutes) }}>
        <h3>交通延误</h3>
        {real && <div className="form-pair">
          <label className="field"><span>受影响的安排</span><select value={delayId} onChange={event => setDelayId(event.target.value)}>{adjustable.map(option)}</select></label>
          <label className="field"><span>延误多久（分钟）</span><input type="number" min="1" max="1440" required value={minutes} onChange={event => setMinutes(event.target.value)} /></label>
        </div>}
        {delay && validDelay && <p>{poiName(delay.poi_id)}最早可在 {formatDateTime(addMinutes(delay.start_at, delayMinutes))} 开始。</p>}
        <button type="submit" className="tour-button subtle-button" disabled={busy || !delay || !validDelay || duplicateDelay} data-testid="signal-delay">{duplicateDelay ? '这段延误已上报' : '上报延误'}</button>
      </form>
      <form className="event-form" onSubmit={event => { event.preventDefault(); if (closure && closedAt) onReportClosure(closure.poi_id, `${closedAt}:00+08:00`) }}>
        <h3>地点关闭</h3>
        {real && <div className="form-pair">
          <label className="field"><span>关闭的地点</span><select value={closureId} onChange={event => {
            const target = adjustable.find(activity => activity.id === event.target.value)
            setClosureId(event.target.value)
            if (target) setClosedAt(`${formatDate(target.start_at)}T08:00`)
          }}>{adjustable.map(option)}</select></label>
          <label className="field"><span>何时开始关闭（当地时间）</span><input type="datetime-local" required value={closedAt} onChange={event => setClosedAt(event.target.value)} /></label>
        </div>}
        {closure && <p>{poiName(closure.poi_id)}的参观可能需要替换或移除。</p>}
        <button type="submit" className="tour-button subtle-button" disabled={busy || !closure || !closedAt || duplicateClosure} data-testid="signal-closure">{duplicateClosure ? '此地点关闭已上报' : '上报地点关闭'}</button>
      </form>
    </div>
  </dialog>
}
