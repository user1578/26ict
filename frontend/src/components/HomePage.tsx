import { useRef, useState } from 'react'
import { destinationProfile, homeScenes } from '../lib/destinations.ts'
import type { Page } from '../lib/url.ts'
import type { ApiMode } from '../services/client.ts'
import { SiteLink } from './SiteLayout.tsx'
import { Reveal } from './Reveal.tsx'
import { TravelPhoto } from './TravelPhoto.tsx'
import { Icon } from './ui.tsx'

export function HomePage({ mode, onNavigate, onChooseCity }: {
  mode: ApiMode; onNavigate: (page: Page) => void; onChooseCity: (city: string) => void
}) {
  const [active, setActive] = useState(0)
  const [spotlight, setSpotlight] = useState(1)
  const touchStart = useRef<number>(null)
  const moved = useRef(false)
  const count = homeScenes.length
  const scene = homeScenes[spotlight]!
  const advance = (step: number) => setSpotlight(current => (current + step + count) % count)
  return <main id="main" className="tour-page home-page" data-testid="home-page">
    <section className="home-hero" aria-labelledby="home-title">
      {homeScenes.map(({ city, photo }, index) => <div className={`home-scene${active === index ? ' is-active' : ''}`} key={city} aria-hidden={active !== index}>
        <TravelPhoto photo={photo} className="hero-photo" eager={active === index} preload={index <= 1} sizes="(max-width: 700px) 100vw, 78vw" />
      </div>)}
      <div className="home-shade" />
      <div className="home-main site-width">
        <div>
          <h1 id="home-title">山河辽阔，<br />下一站见。</h1>
          <p>选几处想去的地方，把沿途的风景、天气和花费一起安排好。</p>
          <SiteLink page="explore" mode={mode} className="tour-button home-cta" testId="start-exploring" onNavigate={onNavigate}>开始探索 <Icon name="arrow" size={20} /></SiteLink>
        </div>
      </div>
      <div className="home-hero-bottom site-width">
        <a href="#scenery" className="scenery-link"><span className="scenery-link-icon"><Icon name="arrow" size={17} /></span>看看风景</a>
        <div className="scene-controls" role="group" aria-label="切换首页风景">
          {homeScenes.map(({ city }, index) => <button key={city} type="button" aria-pressed={active === index} onClick={() => setActive(index)}>{city}</button>)}
        </div>
      </div>
    </section>
    <section className="scenery-section site-width" id="scenery">
      <Reveal className="scenery-intro"><h2>想去哪里走走？</h2><p>沿江看晨雾，绕着湖走路，也可以去旧城看一看窑火。</p></Reveal>
      <Reveal className="destination-gallery">
        <div className="destination-stage" onKeyDown={event => {
          if (event.key === 'ArrowLeft' || event.key === 'ArrowRight') { event.preventDefault(); advance(event.key === 'ArrowLeft' ? -1 : 1) }
        }} onPointerDown={event => {
          moved.current = false
          if (event.pointerType === 'touch') touchStart.current = event.clientX
        }} onPointerUp={event => {
          const start = touchStart.current
          touchStart.current = null
          if (start === null || Math.abs(event.clientX - start) < 38) return
          moved.current = true
          advance(event.clientX < start ? 1 : -1)
        }} onPointerCancel={() => { touchStart.current = null }}>
          {homeScenes.map(({ city, photo }, index) => {
            const offset = (index - spotlight + count) % count
            const position = offset === 0 ? 'center' : offset === 1 ? 'right' : offset === count - 1 ? 'left' : 'hidden'
            return <button key={city} type="button" className="destination-card" data-position={position} tabIndex={position === 'hidden' ? -1 : 0}
              aria-hidden={position === 'hidden' || undefined} aria-label={`看${city}的风景`} aria-pressed={offset === 0}
              onClick={() => { if (!moved.current) setSpotlight(index) }}>
              <TravelPhoto photo={photo} caption={false} sizes="(max-width: 640px) 70vw, 43vw" />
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
        <Reveal className="home-feature-wide"><TravelPhoto photo={homeScenes[2]!.photo} sizes="(max-width: 640px) 90vw, 54vw" /></Reveal>
        <Reveal className="home-feature-small"><TravelPhoto photo={destinationProfile('杭州').itineraryPhoto} sizes="(max-width: 640px) 50vw, 27vw" /></Reveal>
        <Reveal className="home-feature-text"><h2>有些地方，值得慢慢走。</h2><p>想多走一站，直接把它加进路线。每座城住几天、一路怎么走，都由你安排。</p>
          <SiteLink page="explore" mode={mode} onNavigate={onNavigate} className="text-button">在地图上找地方 <Icon name="arrow" size={18} /></SiteLink></Reveal>
      </div>
    </section>
  </main>
}
