import type { MouseEvent, ReactNode } from 'react'
import { photoCredits } from '../lib/destinations.ts'
import { pageUrl, type Page } from '../lib/url.ts'
import type { ApiMode } from '../services/client.ts'
import { Icon } from './ui.tsx'

type Navigate = (page: Page) => void

export function SiteLink({ page, mode, tripId, onNavigate, children, className, current, testId, beforeNavigate }: {
  page: Page; mode: ApiMode; tripId?: string | null; onNavigate: Navigate; children: ReactNode; className?: string
  current?: boolean; testId?: string; beforeNavigate?: () => void
}) {
  function follow(event: MouseEvent<HTMLAnchorElement>) {
    if (event.metaKey || event.altKey || event.ctrlKey || event.shiftKey || event.button !== 0) return
    event.preventDefault()
    beforeNavigate?.()
    onNavigate(page)
  }
  return <a href={pageUrl(page, mode, tripId)} onClick={follow} aria-current={current ? 'page' : undefined} className={className} data-testid={testId}>{children}</a>
}

export function SiteHeader({ page, mode, theme, guideId, onNavigate, onToggleTheme }: {
  page: Page; mode: ApiMode; theme: string; guideId: string | null; onNavigate: Navigate; onToggleTheme: () => void
}) {
  return <header className={`site-header${page === 'home' ? ' over-image' : ''}`}>
    <div className="site-header-inner">
      <SiteLink className="brand" page="home" mode={mode} onNavigate={onNavigate}>
        <svg viewBox="0 0 32 32" fill="none" aria-hidden="true"><circle cx="16" cy="16" r="14" /><path d="m20.8 10.2-3.2 7.5-7 4.1 3.3-7.7 6.9-3.9Z" /><path d="m14 14.3 3.5 3.4" /></svg>
        <span>TravelGuard <small>旅途智盾</small></span>
      </SiteLink>
      <nav className="main-nav" aria-label="主导航">
        <SiteLink page="home" mode={mode} current={page === 'home'} onNavigate={onNavigate}>首页</SiteLink>
        <SiteLink page="explore" mode={mode} current={page === 'explore'} onNavigate={onNavigate} testId="nav-explore">旅行探索</SiteLink>
        <SiteLink page="guide" mode={mode} tripId={guideId} current={page === 'guide'} onNavigate={onNavigate} testId="nav-guide">我的行程</SiteLink>
      </nav>
      <button className="theme-control" type="button" data-testid="theme-toggle" onClick={onToggleTheme}
        aria-label={theme === 'dark' ? '使用浅色主题' : '使用深色主题'}><Icon name={theme === 'dark' ? 'sun' : 'moon'} size={18} /></button>
    </div>
  </header>
}

export function SiteFooter() {
  return <footer className="site-footer">
    <div className="site-footer-inner"><span>TravelGuard · 旅途智盾</span>
      <details><summary>图片来源</summary><ul>{photoCredits.map(photo => <li key={photo.src}>
        <a href={photo.source} target="_blank" rel="noreferrer">{photo.caption}</a> · {photo.author} · <a href={photo.licenseUrl} target="_blank" rel="noreferrer">{photo.license}</a>
      </li>)}</ul><p>图片按页面尺寸缩放与裁剪，原图见各来源链接。</p></details>
    </div>
  </footer>
}
