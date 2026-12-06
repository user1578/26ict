import { useEffect, useRef } from 'react'
import type { VersionView } from '../types.ts'
import { formatCny } from '../services/money.ts'
import { formatDateTime } from '../services/time.ts'
import { Badge, CheckBadge, Icon } from './ui.tsx'

interface Props {
  versions: VersionView[]
  currentVersion: number
  onClose: () => void
}

export function HistoryDrawer({ versions, currentVersion, onClose }: Props) {
  const dialog = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const element = dialog.current
    if (!element) return
    element.showModal()
    return () => element.close()
  }, [])

  return (
      <dialog
        className="drawer tour-dialog history-dialog"
        ref={dialog}
        aria-labelledby="history-heading"
        onCancel={(event) => { event.preventDefault(); onClose() }}
        data-testid="history-drawer"
      >
        <header className="drawer-head">
          <div>
            <h2 className="drawer-title" id="history-heading">历史版本</h2>
            <p className="sheet-sub">每次确认都会留下当时的行程和费用记录。</p>
          </div>
          <button type="button" className="icon-btn" onClick={onClose} aria-label="关闭">
            <Icon name="close" />
          </button>
        </header>
        <div className="drawer-body">
          {[...versions].reverse().map((version) => (
            <article
              key={version.version}
              className={`version-row ${version.version === currentVersion ? 'current' : ''}`}
            >
              <div className="version-head">
                <span className="version-id">V{version.version}</span>
                {version.version === currentVersion && <Badge tone="action">当前</Badge>}
                <CheckBadge status={version.validation.overall} />
              </div>
              <p className="version-meta">
                {formatDateTime(version.created_at)} · 记入预算的支出{' '}
                {formatCny(version.budget.conservative_total_cny)}
              </p>
              {version.confirmation && (
                <p className="version-meta">
                  确认时间 {formatDateTime(version.confirmation.confirmed_at)}
                </p>
              )}
              <details><summary>查看版本依据</summary><p className="version-meta">变动记录 {version.event_revision} · 历史锁定记录 {version.history_revision} · {version.source_draft_id ?? '初次保存'}</p></details>
            </article>
          ))}
          {versions.length === 0 && <p className="form-hint">还没有版本记录。</p>}
        </div>
      </dialog>
  )
}
