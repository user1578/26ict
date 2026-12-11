import { destinationPreviewPhoto, destinationProfile } from '../lib/destinations.ts'
import { popularPlaces, type Endpoint, type MapPlace } from '../services/placeSearch.ts'
import type { FormStop } from '../services/journey.ts'
import { MapViewport, type MapPin } from './MapViewport.tsx'
import { TravelPhoto } from './TravelPhoto.tsx'
import { Icon } from './ui.tsx'

export function ChinaMap({ origin, stops, roundTrip, busy, target, preview, setPreview, setTarget, onChoose, onAdd }: {
  origin: Endpoint; stops: FormStop[]; roundTrip: boolean; busy: boolean; target: string
  preview: MapPlace | null; setPreview: (place: MapPlace | null) => void; setTarget: (id: string) => void
  onChoose: (place: MapPlace, id: string) => void
  onAdd?: (place: MapPlace) => void
}) {
  const routePins: MapPin[] = [
    ...(origin.place ? [{ id: 'origin', name: origin.place.name, location: origin.place.location, mark: '起' }] : []),
    ...stops.flatMap((stop, index) => stop.endpoint.place ? [{ id: stop.id, name: stop.endpoint.place.name,
      location: stop.endpoint.place.location, mark: String(index + 1) }] : []),
    ...(roundTrip && origin.place && stops.every(stop => stop.endpoint.place) ? [{ id: 'return', name: origin.place.name, location: origin.place.location, mark: '返' }] : []),
  ]
  const gap = stops.findIndex(stop => !stop.endpoint.place)
  const route = !origin.place ? [] : gap === -1 ? routePins : routePins.slice(0, gap + 1)
  const quickCities = popularPlaces.filter(place => !routePins.some(pin => pin.name === place.name))
  const pins: MapPin[] = [...routePins.filter(pin => pin.id !== 'return'),
    ...quickCities.map(place => ({ id: `city-${place.name}`, name: place.name, location: place.location, regional: !place.mapLabel }))]
  const previewPin = preview && (pins.find(pin => pin.name === preview.name
    && pin.location.longitude === preview.location.longitude && pin.location.latitude === preview.location.latitude)
    ?? { id: `preview-${preview.name}`, name: preview.name, location: preview.location })
  if (previewPin && !pins.some(pin => pin.id === previewPin.id)) pins.unshift(previewPin)
  const address = preview?.district ?? preview?.address
  const profile = preview ? destinationProfile(preview.planning_city, address) : null

  function pick(pin: MapPin) {
    const place = pin.id === 'origin' ? origin.place : stops.find(stop => stop.id === pin.id)?.endpoint.place
      ?? popularPlaces.find(city => `city-${city.name}` === pin.id)
    if (place) setPreview(place)
  }

  return <section className="china-map" aria-label="探索目的地">
    <MapViewport pins={pins} route={route} onPick={pick} busy={busy} selected={previewPin?.id} focus={previewPin ?? undefined} label="中国地图" />
    <div className="map-planned-places" aria-label="按顺序查看路线地点">
      {routePins.map(pin => <button type="button" key={pin.id} disabled={busy} onClick={() => {
        if (pin.id === 'return' && origin.place) { setPreview(origin.place); return }
        setTarget(pin.id); pick(pin)
      }}><span>{pin.mark}</span>{pin.name}</button>)}
      {routePins.length > 1 && <p>连线表示旅行顺序。具体交通用时和费用在攻略中查看。</p>}
    </div>
    {preview && profile ? <article key={`${preview.name}:${preview.location.longitude}:${preview.location.latitude}`} className="map-preview" data-testid="map-place-preview">
      <TravelPhoto photo={destinationPreviewPhoto(preview.planning_city, preview.name, address)} className="map-preview-photo" sizes="(max-width: 540px) 90vw, (max-width: 760px) 42vw, 28vw" />
      <div><h2>{preview.name}</h2><p>{preview.kind === 'region' ? '想在这里停一站？再选一座城市、一个区县或景点。' : profile.intro}</p>
        {preview.address && <p className="activity-note">{preview.address}</p>}
        <div className="map-preview-actions">
          {preview.kind !== 'region' && <><button className="tour-button subtle-button" type="button" disabled={busy} onClick={() => onChoose(preview, target)}>
            {target === 'origin' ? '设为出发地' : `设为第 ${Math.max(0, stops.findIndex(stop => stop.id === target)) + 1} 站`}
          </button>
            {onAdd && <button type="button" className="text-button" disabled={busy} onClick={() => onAdd(preview)}>加入下一站</button>}</>}
          <button type="button" className="icon-btn" onClick={() => setPreview(null)} aria-label="关闭地点详情"><Icon name="close" /></button>
        </div>
      </div>
    </article> : <p className="map-instruction">点地图上的城市看详情。用滚轮或缩放按钮看近一些。</p>}
  </section>
}
