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
            {s.component && <span className="eco">{s.component}</span>}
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