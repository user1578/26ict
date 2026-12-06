import { useState } from 'react'
import { homeScenes } from '../lib/destinations.ts'
import type { Page } from '../lib/url.ts'
import type { ApiMode } from '../services/client.ts'
import { SiteLink } from './SiteLayout.tsx'
import { TravelPhoto } from './TravelPhoto.tsx'
import { Icon } from './ui.tsx'

export function HomePage({ mode, onNavigate, onChooseCity }: {
  mode: ApiMode; onNavigate: (page: Page) => void; onChooseCity: (city: string) => void
}) {
  const [active, setActive] = useState(0)
  return <main id="main" className="tour-page home-page" data-testid="home-page">
    <section className="home-hero" aria-labelledby="home-title">
      {homeScenes.map(({ city, photo }, index) => <div className={`home-scene${active === index ? ' is-active' : ''}`} key={city} aria-hidden={active !== index}>
        <TravelPhoto photo={photo} className="hero-photo" eager={active === index} />
      </div>)}
      <div className="home-shade" />
      <div className="home-main site-width">
        <div>
          <h1 id="home-title">山河辽阔，<br />下一站见。</h1>
          <p>选一座想去的城，先看看路线、天气和花费。</p>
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
      <div className="scenery-intro"><h2>有些地方，<br />值得慢慢走。</h2><p>沿江看晨雾，绕着湖走路，也可以在旧城等天黑。选一座想去的城，从这里安排行程。</p></div>
      <div className="scenery-grid">{homeScenes.map(({ city, title, photo }) => <SiteLink
        key={city} page="explore" mode={mode} onNavigate={onNavigate} beforeNavigate={() => onChooseCity(city)} className="scenery-card">
        <TravelPhoto photo={photo} caption={false} fallback={false} sizes="(max-width: 700px) 90vw, 34vw" />
        <div><span>{city}</span><h3>{title}</h3><Icon name="arrow" size={20} /></div>
      </SiteLink>)}</div>
    </section>
  </main>
}
