import { useRef, useState, type PointerEvent } from 'react'
import { destinationProfile, homeCovers, homeDestinations } from '../lib/destinations.ts'
import { travelPhotos } from '../lib/travelPhotos.ts'
import type { Page } from '../lib/url.ts'
import type { ApiMode } from '../services/client.ts'
import { SiteLink } from './SiteLayout.tsx'
import { Reveal } from './Reveal.tsx'
import { TravelPhoto } from './TravelPhoto.tsx'
import { Icon } from './ui.tsx'

export function HomePage({ mode, onNavigate, onChooseCity }: {
  mode: ApiMode; onNavigate: (page: Page) => void; onChooseCity: (city: string) => void
}) {
  const [cover, setCover] = useState({ selected: 0, shown: 0, loaded: [] as number[] })
  const [spotlight, setSpotlight] = useState(1)
  const pointerStart = useRef<{ x: number; y: number; id: number }>(null)
  const moved = useRef(false)
  const count = homeDestinations.length
  const scene = homeDestinations[spotlight]!
  const advance = (step: number) => setSpotlight(current => (current + step + count) % count)

  function chooseCover(index: number) {
    setCover(current => ({ ...current, selected: index, shown: current.loaded.includes(index) ? index : current.shown }))
  }

  function coverReady(index: number) {
    setCover(current => current.loaded.includes(index) ? current : {
      ...current, loaded: [...current.loaded, index], shown: current.selected === index ? index : current.shown,
    })
  }

  function trackGallery(event: PointerEvent<HTMLDivElement>) {
    if (event.pointerType !== 'mouse' || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return
    const stage = event.currentTarget
    const box = stage.getBoundingClientRect()
    stage.style.setProperty('--gallery-x', `${((event.clientX - box.left) / box.width - .5) * 12}px`)
    stage.style.setProperty('--gallery-y', `${((event.clientY - box.top) / box.height - .5) * 8}px`)
  }

  function endGalleryDrag(event: PointerEvent<HTMLDivElement>) {
    const start = pointerStart.current
    pointerStart.current = null
    if (!start || start.id !== event.pointerId) return
    const horizontal = event.clientX - start.x
    if (Math.abs(horizontal) < 42 || Math.abs(horizontal) < Math.abs(event.clientY - start.y)) return
    moved.current = true
    advance(horizontal < 0 ? 1 : -1)
  }

  return <main id="main" className="tour-page home-page" data-testid="home-page">
    <section className="home-hero" aria-labelledby="home-title">
      {homeCovers.map(({ label, photo }, index) => (cover.shown === index || cover.selected === index || cover.loaded.includes(index)) &&
        <div className={`home-scene${cover.shown === index ? ' is-active' : ''}`} key={label} aria-hidden={cover.shown !== index}>
          <TravelPhoto photo={photo} className="hero-photo" eager={index === 0} preload caption={false}
            sizes="(max-width: 760px) 100vw, 82vw" onReady={() => coverReady(index)} />
        </div>)}
      <div className="home-shade" aria-hidden="true" />
      <div className="home-main site-width">
        <div>
          <h1 id="home-title">找个地方<br />慢慢走走</h1>
          <p>想看山、看海，还是逛一条老街？先挑个喜欢的地方，沿途怎么走，慢慢安排。</p>
          <SiteLink page="explore" mode={mode} className="tour-button home-cta" testId="start-exploring" onNavigate={onNavigate}>开始探索 <Icon name="arrow" size={20} /></SiteLink>
        </div>
      </div>
      <div className="home-hero-bottom site-width">
        <a href="#scenery" className="scenery-link"><span className="scenery-link-icon"><Icon name="arrow" size={17} /></span>看看风景</a>
        <div className="scene-controls" role="group" aria-label="切换首页风景">
          {homeCovers.map(({ label }, index) => <button key={label} type="button" aria-pressed={cover.selected === index} onClick={() => chooseCover(index)}>{label}</button>)}
        </div>
      </div>
    </section>
    <section className="scenery-section site-width" id="scenery">
      <Reveal className="scenery-intro"><h2>想去哪里走走？</h2><p>在岛上吹吹风，到湖边散步，或留一个傍晚给沙丘。</p></Reveal>
      <Reveal className="destination-gallery">
        <div className="destination-stage" onKeyDown={event => {
          if (event.key === 'ArrowLeft' || event.key === 'ArrowRight') { event.preventDefault(); advance(event.key === 'ArrowLeft' ? -1 : 1) }
        }} onPointerDown={event => {
          if (event.button !== 0) return
          moved.current = false
          pointerStart.current = { x: event.clientX, y: event.clientY, id: event.pointerId }
        }} onPointerMove={trackGallery} onPointerUp={endGalleryDrag}
          onPointerLeave={event => {
            event.currentTarget.style.removeProperty('--gallery-x')
            event.currentTarget.style.removeProperty('--gallery-y')
            pointerStart.current = null
          }} onPointerCancel={() => { pointerStart.current = null }}>
          {homeDestinations.map(({ city, photo }, index) => {
            const offset = (index - spotlight + count) % count
            const position = offset === 0 ? 'center' : offset === 1 ? 'right' : offset === count - 1 ? 'left' : 'hidden'
            return <button key={city} type="button" className="destination-card" data-position={position} tabIndex={position === 'hidden' ? -1 : 0}
              aria-hidden={position === 'hidden' || undefined} aria-label={`看${city}的风景`} aria-pressed={offset === 0}
              onClick={event => { if (!moved.current || event.detail === 0) setSpotlight(index) }}>
              <TravelPhoto photo={photo} caption={false} decorative sizes="(max-width: 640px) 70vw, 46vw" />
              <span>{city}</span>
            </button>
          })}
        </div>
        <div className="destination-selection">
          <div role="group" aria-label="切换推荐目的地" className="gallery-controls">
            <button className="gallery-prev" type="button" aria-label="上一个目的地" onClick={() => advance(-1)}><Icon name="arrow" size={19} /></button>
            <button type="button" aria-label="下一个目的地" onClick={() => advance(1)}><Icon name="arrow" size={19} /></button>
          </div>
          <div className="destination-summary" key={scene.city} aria-live="polite"><h3>{scene.title}</h3><p>{destinationProfile(scene.city).intro}</p></div>
          <SiteLink page="explore" mode={mode} onNavigate={onNavigate} beforeNavigate={() => onChooseCity(scene.city)} className="tour-button subtle-button">去{scene.city} <Icon name="arrow" size={18} /></SiteLink>
        </div>
      </Reveal>
      <div className="home-feature">
        <Reveal className="home-feature-wide"><TravelPhoto photo={travelPhotos.hangzhou} sizes="(max-width: 640px) 90vw, 54vw" /></Reveal>
        <Reveal className="home-feature-small"><TravelPhoto photo={travelPhotos.lingyin} sizes="(max-width: 640px) 50vw, 27vw" /></Reveal>
        <Reveal className="home-feature-text"><h2>留点时间，随便走走</h2><p>想在一座城多住两天，或临时加一站，都可以在地图上重新安排。</p>
          <SiteLink page="explore" mode={mode} onNavigate={onNavigate} className="text-button">在地图上找地方 <Icon name="arrow" size={18} /></SiteLink></Reveal>
      </div>
    </section>
  </main>
}
