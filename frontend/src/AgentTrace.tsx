import { useEffect, useRef } from 'react'
import type { TraceStep } from './api'

const AGENT_COLOR: Record<string, string> = {
  'CDM·感知': '#2dd4bf',
  'CDM·评估': '#f59e0b',
  'CDM·规划': '#60a5fa',
  'CDM·分级': '#a78bfa',
  'CDM·编排': '#fb7185',
  'CDM·广播': '#34d399',
  CDM: '#94a3b8',
}

function short(v: any, n = 220): string {
  if (v === null || v === undefined) return '—'
  const s = typeof v === 'string' ? v : JSON.stringify(v)
  return s.length > n ? s.slice(0, n) + '…' : s
}

/** 生态组件徽章：区分 ReActAgent / WorkflowAgent / 补算 / 编排分支 */
function ecoClass(c: string): string {
  if (c.includes('补算')) return 'eco eco-fill'
  if (c.includes('ReAct')) return 'eco eco-react'
  if (c.includes('Workflow')) return 'eco eco-flow'
  if (c.includes('orchestrator')) return 'eco eco-orch'
  return 'eco'
}

/** 徽章短名：把长组件名压成 3–6 字，避免轨迹行拥挤 */
function ecoShort(c: string): string {
  if (c.includes('补算')) return '补算'
  if (c.includes('ReAct')) return 'ReActAgent'
  if (c.includes('Workflow')) return 'WorkflowAgent'
  if (c.includes('分支判定')) return 'HITL·分支'
  if (c.includes('HITL')) return 'HITL'
  if (c.includes('下发')) return '下发'
  return c
}

export default function AgentTrace({ steps }: { steps: TraceStep[] }) {
  const boxRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    boxRef.current?.scrollTo({ top: boxRef.current.scrollHeight, behavior: 'smooth' })
  }, [steps.length])

  return (
    <div className="trace" ref={boxRef}>
      {steps.length === 0 && (
        <div className="trace-empty">点击「场景 A / 场景 B」触发事件，这里会实时滚动每一步</div>
      )}
      {steps.map((s) => (
        <div className="trace-item" key={`${s.step}-${s.ts}`}>
          <div className="trace-head">
            <span className="step-no">#{s.step}</span>
            <span className="agent" style={{ color: AGENT_COLOR[s.agent] || '#cbd5e1' }}>{s.agent}</span>
            <span className="action">{s.action}</span>
            {s.component && (
              <span className={ecoClass(s.component)} title={s.component}>{ecoShort(s.component)}</span>
            )}
          </div>
          <div className="trace-line"><b>思考</b> {s.thought || '—'}</div>
          {s.tool && <div className="trace-line"><b>工具</b> <code>{s.tool}</code></div>}
          <div className="trace-obs"><b>观察</b> {short(s.observation)}</div>
          <div className="trace-ts">{s.ts?.replace('T', ' ').slice(0, 19)}</div>
        </div>
      ))}
    </div>
  )
}