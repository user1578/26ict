import type { Recommendation } from '../services/recommendations.ts'
import type { DraftView, TripView } from '../types.ts'
import { PlanChanges } from './PlanChanges.tsx'
import { CheckList, DraftStateBadge, Icon } from './ui.tsx'

export function DecisionDock({ trip, drafts, busy, selectedDraftId, onSelect, onConfirm, recommendationChecks = [], requireRecommendation = false }: {
  trip: TripView; drafts: DraftView[]; busy: boolean; selectedDraftId: string | null
  recommendationChecks?: Recommendation[]; requireRecommendation?: boolean
  onSelect: (draftId: string) => void; onConfirm: (draft: DraftView) => void
}) {
  const pending = drafts.filter(draft => draft.status === 'pending')
  const previous = drafts.filter(draft => draft.status !== 'pending')
  return <section className="alternatives-section" aria-label="比较行程调整方案" data-testid="decision-dock">
    {pending.length > 0 && <>
      <h3>可以比较的调整方案</h3>
      <div className="adjustment-options">{pending.map((draft, index) => {
        const rule = recommendationChecks.find(candidate => JSON.stringify(candidate.plan) === JSON.stringify(draft.plan))
        const confirmable = draft.validation.overall === 'PASS' && (!requireRecommendation || rule?.validation.overall === 'PASS')
        const selected = draft.draft_id === selectedDraftId
        return <article key={draft.draft_id} data-testid="draft-card" className={selected ? 'selected-adjustment' : ''}>
          <h4>{rule?.label ?? `调整方案 ${index + 1}`}{draft.plan.journey?.source === 'agentarts' && ' · AgentArts 推荐 · 后端已复核'}</h4>
          <PlanChanges base={trip.current_plan.plan} proposal={draft.plan} />
          {confirmable ? <p className="activity-note">确认后保存为新版本，其余调整方案失效。</p>
            : <p className="guide-warning">这份调整还有条件待核实，暂不能确认。</p>}
          <details className="travel-details"><summary>查看核验依据</summary><CheckList checks={draft.validation.checks} /></details>
          <div className="adjustment-actions">
            <a className="tour-button subtle-button" href="#saved-plan" aria-current={selected ? 'true' : undefined} onClick={() => {
              onSelect(draft.draft_id)
              const record = document.getElementById('saved-plan')
              if (record instanceof HTMLDetailsElement) record.open = true
            }}>对照已保存行程</a>
            <button type="button" className="tour-button" disabled={!confirmable || busy} data-testid="confirm-draft" onClick={() => onConfirm(draft)}>确认此调整 <Icon name="arrow" size={17} /></button>
          </div>
        </article>
      })}</div>
    </>}
    {previous.length > 0 && <details className="travel-details">
      <summary>以往的调整方案（{previous.length}）</summary>
      <ul>{previous.map(draft => <li key={draft.draft_id}>
        根据 V{draft.base_version} 提出的调整 · {draft.committed_version ? `已保存为 V${draft.committed_version}` : <DraftStateBadge status={draft.status} />}
      </li>)}</ul>
    </details>}
  </section>
}
