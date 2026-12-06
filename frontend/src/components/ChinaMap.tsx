import { useState } from 'react'
import { flightArc, mapPoint, mapSize, mapSource } from '../lib/chinaMap.ts'
import { popularPlaces, type Endpoint, type MapPlace } from '../services/placeSearch.ts'
import { Icon } from './ui.tsx'

export function ChinaMap({ origin, destination, busy, onChoose }: {
  origin: Endpoint; destination: Endpoint; busy: boolean
  onChoose: (place: MapPlace, field: 'origin' | 'destination') => void
}) {
  const [target, setTarget] = useState<'origin' | 'destination'>('destination')
  const [choosingEast, setChoosingEast] = useState(false)
  const [mapUnavailable, setMapUnavailable] = useState(false)
  const endpoints = [origin.place, destination.place].map(place => place ? mapPoint(place.location) : null)
  const [start, end] = endpoints
  const arc = start && end ? flightArc(start, end) : null
  const mapUrl = `${import.meta.env.BASE_URL}images/maps/china-gs2016-2923.jpg`
  const visiblePlaces = popularPlaces.filter(place => place.mapLabel && place.name !== origin.place?.name && place.name !== destination.place?.name)
  const eastPlaces = visiblePlaces.filter(place => place.name === '上海' || place.name === '杭州')
  const groupedEast = eastPlaces.length > 1
  const [firstEast, secondEast] = eastPlaces.map(place => mapPoint(place.location))

  function choose(place: MapPlace) {
    setChoosingEast(false)
    onChoose(place, target)
  }

  return <section className="china-map" aria-labelledby="map-title">
    <div className="map-toolbar">
      <h2 id="map-title">中国地图</h2>
      <div className="map-target" aria-label="地图选点">
        <button type="button" aria-pressed={target === 'origin'} disabled={busy} onClick={() => setTarget('origin')}>设为出发地</button>
        <button type="button" aria-pressed={target === 'destination'} disabled={busy} onClick={() => setTarget('destination')}>设为目的地</button>
      </div>
    </div>
    <div className="map-sheet" data-testid="map-sheet">
      {mapUnavailable ? <p role="status">底图加载失败，仍可使用地点搜索和行程规划。</p> : <>
        <img src={mapUrl} width="1920" height="1357" alt="中国标准地图，附南海诸岛图" onError={() => setMapUnavailable(true)} />
        <svg className="map-overlay" viewBox={`0 0 ${mapSize.width} ${mapSize.height}`} aria-hidden="true">
          {arc && <g key={arc} data-testid="map-flight"><path className="flight-buffer" d={arc} /><path className="flight-arc" pathLength="1" d={arc} /></g>}
          {start && <circle data-testid="map-origin" cx={start.x} cy={start.y} r={end && !arc ? 11 : 8} className="map-pin map-origin" />}
          {end && <circle data-testid="map-destination" cx={end.x} cy={end.y} r={start && !arc ? 5 : 8} className="map-pin map-destination" />}
        </svg>
        {visiblePlaces.filter(place => !groupedEast || !eastPlaces.includes(place)).map(place => {
          const { x, y } = mapPoint(place.location)
          return <button key={place.name} type="button" className="map-city" disabled={busy} title={place.name}
            aria-label={`将${place.name}设为${target === 'origin' ? '出发地' : '目的地'}`}
            style={{ left: `${x / mapSize.width * 100}%`, top: `${y / mapSize.height * 100}%` }}
            onClick={() => choose(place)}><span>{place.name}</span></button>
        })}
        {firstEast && secondEast && <button type="button" className="map-city map-city-group" disabled={busy} aria-expanded={choosingEast}
          aria-label="选择上海或杭州" style={{ left: `${(firstEast.x + secondEast.x) / (2 * mapSize.width) * 100}%`, top: `${(firstEast.y + secondEast.y) / (2 * mapSize.height) * 100}%` }} onClick={() => setChoosingEast(previous => !previous)}>
          <span>上海 / 杭州</span>
        </button>}
      </>}
    </div>
    {choosingEast && groupedEast && <div className="map-place-options" role="group" aria-label={`选择${target === 'origin' ? '出发地' : '目的地'}`}>
      {eastPlaces.map(place => <button type="button" key={place.name} disabled={busy} onClick={() => choose(place)}>{place.name}</button>)}
    </div>}
    <div className="map-legend">
      <div className="map-endpoints"><span><i />{origin.place?.name ?? '选择出发地'}</span><Icon name="arrow" /><span><i />{destination.place?.name ?? '选择目的地'}</span></div>
      <p>{arc ? '连线仅示意两地位置，实际交通以攻略为准。' : '可在地图选点，也可搜索城市、区县或具体地点。'}</p>
    </div>
    <p className="map-credit"><a href={mapSource} target="_blank" rel="noreferrer">自然资源部标准地图</a> · GS(2016)2923号 · <a href={mapUrl} target="_blank" rel="noreferrer">查看完整底图</a></p>
  </section>
}
