import { useState } from 'react'
import type { Check } from '../types.ts'
import { CheckList } from './ui.tsx'

type Scenario = 'plan' | 'replan'

interface DemoResult {
  source: 'fixture' | 'cloud'
  workflow: string
  status: 'PASS' | 'UNKNOWN' | 'FAIL'
  total_cost_cny?: string
  remaining_cny?: string
  arrival_at_return_station?: string
  return_deadline?: string
  backend_checks?: Check[]
  base_version?: string
  event_ids?: string[]
  candidate_count?: number
  warnings?: string[]
}

const statusText = { PASS: '核验通过', UNKNOWN: '待补资料', FAIL: '核验未通过' }

export function AgentArtsIntegration() {
  const [running, setRunning] = useState(false)
  const [result, setResult] = useState<DemoResult | null>(null)
  const [error, setError] = useState<string | null>(null)

  async function run(scenario: Scenario) {
    setRunning(true)
    setError(null)
    setResult(null)
    try {
      const response = await fetch(`/api/agentarts/integration/${scenario}`, { method: 'POST' })
      const body = await response.json()
      if (!response.ok) {
        throw new Error(typeof body.detail === 'string' ? body.detail : `后端返回 HTTP ${response.status}`)
      }
      setResult(body as DemoResult)
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : '无法取得联调结果')
    } finally {
      setRunning(false)
    }
  }

  return (
    <section className="spine recommendation-panel" aria-labelledby="agentarts-integration-title">
      <h2 id="agentarts-integration-title">AgentArts 联调 · 武汉模拟</h2>
      <div className="form-actions">
        <button type="button" className="btn btn-primary" disabled={running} onClick={() => void run('plan')}>
          跑初始行程
        </button>
        <button type="button" className="btn btn-ghost" disabled={running} onClick={() => void run('replan')}>
          跑双异常重规划
        </button>
      </div>
      {running && <p role="status">正在等待后端返回结果…</p>}
      {error && <p role="alert">联调失败。{error}</p>}
      {result && <div aria-live="polite">
        <p>{result.source === 'cloud' ? 'AgentArts 云端调用 · 模拟输入' : '本地样例回放 · 模拟输入'}</p>
        <p><strong>{statusText[result.status]}</strong> · {result.workflow}</p>
        {result.total_cost_cny && <p>
          支出 {result.total_cost_cny} 元 · 余额 {result.remaining_cny} 元{result.status === 'PASS' && ' · 待人工确认'}
        </p>}
        {result.arrival_at_return_station && <p>
          预计 {result.arrival_at_return_station.slice(11, 16)} 到站 · 截止 {result.return_deadline?.slice(11, 16)}
        </p>}
        {result.event_ids && <p>原行程 {result.base_version} · 异常 {result.event_ids.join('、')} · 候选 {result.candidate_count} 个</p>}
        {Boolean(result.warnings?.length) && <ul>{result.warnings?.map((warning) => <li key={warning}>{warning}</li>)}</ul>}
        {result.backend_checks && <details>
          <summary>查看 B 后端核验</summary>
          <CheckList checks={result.backend_checks} />
        </details>}
      </div>}
    </section>
  )
}
