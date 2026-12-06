import { useEffect, useRef, useState, type PointerEvent } from 'react'
import { constrainView, countryView, fitView, flightArc, mapPoint, mapSize, mapSource, zoomAt, type MapView, type Point } from '../lib/chinaMap.ts'
import type { LonLat } from '../services/dataset.ts'
import { Icon } from './ui.tsx'

export interface MapPin {
  id: string
  name: string
  location: LonLat
  mark?: string
  regional?: boolean
}

const mapUrl = `${import.meta.env.BASE_URL}images/maps/china-gs2016-2923.jpg`
const defaultSize = { width: mapSize.width, height: mapSize.height }

function screenPoint(point: Point, view: MapView): Point {
  return { x: countryView.x + (point.x - view.x) * view.zoom, y: countryView.y + (point.y - view.y) * view.zoom }
}

export function MapViewport({ pins, route = [], focus, selected, onPick, compact = false, busy = false, initialFit = false, label = '中国地图' }: {
  pins: MapPin[]; route?: MapPin[]; focus?: MapPin; selected?: string; onPick: (pin: MapPin) => void
  compact?: boolean; busy?: boolean; initialFit?: boolean; label?: string
}) {
  const { x: fitX, y: fitY, zoom: fitZoom } = fitView(route.map(pin => mapPoint(pin.location)))
  const { x: focusX, y: focusY } = focus ? mapPoint(focus.location) : { x: undefined, y: undefined }
  const [view, setView] = useState(() => initialFit ? { x: fitX, y: fitY, zoom: fitZoom } : countryView)
  const [size, setSize] = useState(defaultSize)
  const [moving, setMoving] = useState(false)
  const [touchPan, setTouchPan] = useState(false)
  const [failed, setFailed] = useState(false)
  const [cluster, setCluster] = useState<MapPin[]>([])
  const stage = useRef<HTMLDivElement>(null)
  const drag = useRef<{ id: number; x: number; y: number; view: MapView }>(null)
  const routeKey = route.map(pin => `${pin.id}:${pin.location.longitude},${pin.location.latitude}`).join('|')
  const previousRoute = useRef(routeKey)
  const length = route.length

  useEffect(() => {
    const frame = requestAnimationFrame(() => {
      const changed = previousRoute.current !== routeKey
      previousRoute.current = routeKey
      if (changed && length > 1 && (length > 2 || focusX === undefined)) setView({ x: fitX, y: fitY, zoom: fitZoom })
      else if (focusX !== undefined && focusY !== undefined) setView(constrainView({ x: focusX, y: focusY, zoom: 2.9 }))
      setCluster([])
    })
    return () => cancelAnimationFrame(frame)
  }, [routeKey, length, fitX, fitY, fitZoom, focusX, focusY])

  useEffect(() => {
    const element = stage.current
    if (!element) return
    const observer = new ResizeObserver(([entry]) => {
      if (entry) setSize({ width: entry.contentRect.width, height: entry.contentRect.height })
    })
    observer.observe(element)
    function wheel(event: WheelEvent) {
      if (!element || event.deltaY === 0 || event.shiftKey) return
      const zoom = Number(element.dataset.zoom)
      if ((zoom <= 1 && event.deltaY > 0) || (zoom >= 5 && event.deltaY < 0)) return
      const box = element.getBoundingClientRect()
      const point = { x: (event.clientX - box.left) * mapSize.width / box.width, y: (event.clientY - box.top) * mapSize.height / box.height }
      event.preventDefault()
      setCluster([])
      setView(current => zoomAt(current, point, current.zoom * (event.deltaY < 0 ? 1.2 : 1 / 1.2)))
    }
    element.addEventListener('wheel', wheel, { passive: false })
    return () => { observer.disconnect(); element.removeEventListener('wheel', wheel) }
  }, [])

  function startDrag(event: PointerEvent<HTMLDivElement>) {
    if (event.button !== 0 || (event.target as Element).closest('button') || (event.pointerType === 'touch' && !touchPan)) return
    if (view.zoom === 1) return
    event.currentTarget.setPointerCapture(event.pointerId)
    drag.current = { id: event.pointerId, x: event.clientX, y: event.clientY, view }
    setMoving(true)
    setCluster([])
  }

  function moveDrag(event: PointerEvent<HTMLDivElement>) {
    const start = drag.current
    if (!start || start.id !== event.pointerId) return
    setView(constrainView({ zoom: start.view.zoom,
      x: start.view.x - ((event.clientX - start.x) / size.width) * (mapSize.width / start.view.zoom),
      y: start.view.y - ((event.clientY - start.y) / size.height) * (mapSize.height / start.view.zoom) }))
  }

  function endDrag() { drag.current = null; setMoving(false) }
  function changeView(next: MapView) { setView(next); setCluster([]) }
  function choose(pin: MapPin) { setCluster([]); onPick(pin) }

  const available = pins.filter(pin => !pin.regional || view.zoom >= 1.75 || !!pin.mark)
  const projected = available.map(pin => ({ pin, point: screenPoint(mapPoint(pin.location), view) }))
    .filter(({ point }) => point.x >= 12 && point.x <= mapSize.width - 12 && point.y >= 14 && point.y <= mapSize.height - 14)
  const groups: Array<{ pins: MapPin[]; point: Point }> = []
  for (const { pin, point } of projected) {
    const group = groups.find(({ point: anchor }) =>
      Math.hypot((anchor.x - point.x) * size.width / mapSize.width, (anchor.y - point.y) * size.height / mapSize.height) < (compact ? 23 : 38))
    if (group) group.pins.push(pin)
    else groups.push({ pins: [pin], point })
  }
  const routes = route.slice(1).flatMap((pin, index) => {
    const path = flightArc(mapPoint(route[index]!.location), mapPoint(pin.location))
    return path ? [{ path, returning: pin.id === 'return' }] : []
  })
  const zoomLabel = `${Math.round(view.zoom * 100)}%`

  return <div className={`interactive-map${compact ? ' compact-map' : ''}`}>
    <div className="map-view-toolbar">
      <span>{label}</span>
      <div role="group" aria-label="地图视角">
        <button type="button" className="touch-map-toggle" aria-pressed={touchPan} onClick={() => setTouchPan(current => !current)}>{touchPan ? '退出拖动' : '拖动地图'}</button>
        <button type="button" aria-label="缩小地图" disabled={view.zoom <= 1} onClick={() => changeView(zoomAt(view, countryView, view.zoom / 1.4))}>−</button>
        <span data-testid="map-zoom" aria-live="off">{zoomLabel}</span>
        <button type="button" aria-label="放大地图" disabled={view.zoom >= 5} onClick={() => changeView(zoomAt(view, countryView, view.zoom * 1.4))}>+</button>
        {route.length > 1 && <button type="button" onClick={() => changeView(fitView(route.map(pin => mapPoint(pin.location))))}>查看全程</button>}
        <button type="button" onClick={() => changeView(countryView)}>全国</button>
      </div>
    </div>
    <div ref={stage} className={`map-stage${touchPan ? ' touch-pan' : ''}${moving ? ' is-moving' : ''}`} data-testid="map-sheet" data-zoom={view.zoom}
      tabIndex={0} aria-label={`${label}，方向键移动，按加号或减号缩放`}
      onKeyDown={event => {
        if (event.target !== event.currentTarget) return
        const deltas: Record<string, Point> = { ArrowLeft: { x: -70, y: 0 }, ArrowRight: { x: 70, y: 0 }, ArrowUp: { x: 0, y: -70 }, ArrowDown: { x: 0, y: 70 } }
        const delta = deltas[event.key]
        if (delta) { event.preventDefault(); changeView(constrainView({ ...view, x: view.x + delta.x / view.zoom, y: view.y + delta.y / view.zoom })) }
        if (event.key === '+' || event.key === '-') { event.preventDefault(); changeView(zoomAt(view, countryView, view.zoom * (event.key === '+' ? 1.4 : 1 / 1.4))) }
      }}
      onPointerDown={startDrag} onPointerMove={moveDrag} onPointerUp={endDrag} onPointerCancel={endDrag} onLostPointerCapture={endDrag}>
      {failed ? <p role="status">底图暂未加载。可以继续用地点搜索安排行程。</p> : <>
        <div className="map-world" style={{ transform: `translate(${(countryView.x - view.x * view.zoom) / mapSize.width * 100}%, ${(countryView.y - view.y * view.zoom) / mapSize.height * 100}%) scale(${view.zoom})` }}>
          <img src={mapUrl} width="1920" height="1357" alt="中国标准地图，含南海诸岛附图" draggable={false} onError={() => setFailed(true)} />
          <svg className="map-overlay" viewBox={`0 0 ${mapSize.width} ${mapSize.height}`} aria-hidden="true">
            {routes.length > 0 && <g data-testid="map-flight" key={routes.map(item => item.path).join(' ')}>{routes.map(({ path, returning }, index) => <g key={index}>
              <path d={path} className="flight-buffer" strokeWidth={5.4 / view.zoom} vectorEffect="non-scaling-stroke" />
              <path d={path} pathLength="1" className={`flight-arc${returning ? ' is-return' : ''}`} strokeWidth={3.3 / view.zoom} vectorEffect="non-scaling-stroke" />
            </g>)}</g>}
            {route[0] && <circle data-testid="map-origin" cx={mapPoint(route[0].location).x} cy={mapPoint(route[0].location).y} r={1 / view.zoom} fill="transparent" />}
            {route[1] && <circle data-testid="map-destination" cx={mapPoint(route[1].location).x} cy={mapPoint(route[1].location).y} r={1 / view.zoom} fill="transparent" />}
          </svg>
        </div>
        {groups.map(({ pins: group, point }) => {
          const pin = group[0]!
          const active = group.some(item => item.id === selected)
          return <button type="button" key={pin.id} className={`map-mark${pin.mark ? ' route-mark' : ''}${active ? ' active-mark' : ''}`}
            style={{ left: `${point.x / mapSize.width * 100}%`, top: `${point.y / mapSize.height * 100}%` }}
            aria-label={group.length === 1 ? `查看${pin.name}` : `选择${group.map(item => item.name).join('或')}`}
            aria-pressed={active} disabled={busy} onClick={() => group.length > 1 ? setCluster(group) : choose(pin)}>
            <span>{group.length > 1 ? group.length : pin.mark ?? ''}</span>{group.length === 1 && (pin.mark || !pin.regional || view.zoom >= 2.3) && <b>{pin.name}</b>}
          </button>
        })}
        {view.zoom > 1.2 && !compact && <button type="button" className="map-minimap" onClick={() => changeView(countryView)} aria-label="从全国小地图恢复全国视图">
          <img src={mapUrl} alt="" /><span style={{ left: `${(view.x / mapSize.width - .5 / view.zoom) * 100}%`, top: `${(view.y / mapSize.height - .5 / view.zoom) * 100}%`, width: `${100 / view.zoom}%`, height: `${100 / view.zoom}%` }} />
        </button>}
      </>}
    </div>
    {cluster.length > 0 && <div className="map-place-options" role="group" aria-label="相邻地点">
      {cluster.map(pin => <button key={pin.id} type="button" onClick={() => choose(pin)}>{pin.mark ? `${pin.mark} · ` : ''}{pin.name}</button>)}
      <button type="button" onClick={() => setCluster([])} aria-label="关闭相邻地点"><Icon name="close" /></button>
    </div>}
    <p className="map-credit"><a href={mapSource} target="_blank" rel="noreferrer">自然资源部标准地图</a> · GS(2016)2923号 · <a href={mapUrl} target="_blank" rel="noreferrer">完整图幅</a></p>
  </div>
}
