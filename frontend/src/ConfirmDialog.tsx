import { useState } from 'react'
import type { EventDetail } from './api'

interface Props {
  open: boolean
  event: EventDetail
  onConfirm: (action: 'approve' | 'choose_alt' | 'reject', planId: string | undefined,
              operator: string, reason: string) => void
  busy: boolean
}

const PLAN_CN: Record<string, string> = { main: '主方案', alt1: '备选 1', alt2: '备选 2' }

export default function ConfirmDialog({ open, event, onConfirm, busy }: Props) {
  const [operator, setOperator] = useState('值班员-01')
  const [reason, setReason] = useState('')
  const [planId, setPlanId] = useState('main')
  const plans = event.plans
  const risk = event.risk

  const rows: { key: string; label: string; util: number; time: number }[] = []
  if (plans) {
    for (const key of ['main', 'alt1', 'alt2'] as const) {
      const p = plans[key]
      if (p) rows.push({ key, label: PLAN_CN[key], util: p.max_utilization, time: p.est_total_time_min })
    }
  }

  return (
    <div className={'dialog-mask' + (open ? '' : ' hidden')}>
      <div className="dialog">
        <h3>⚠ 高风险事件，需人工确认后下发</h3>
        <div className="dialog-sub">
          {event.input?.floor}F · {event.input?.hazard_room || '起火点'} · 严重度 {event.input?.severity}
          {risk && <> · 综合评分 <b>{risk.score}</b> · 置信度 <b>{risk.confidence_pct}%</b></>}
        </div>
        {risk?.rules?.length ? (
          <div className="dialog-rules">触发规则：{risk.rules.join('、')}</div>
        ) : null}

        <div className="plan-table">
          <div className="plan-row plan-head">
            <span>方案</span><span>最大出口利用率</span><span>预计疏散</span>
          </div>
          {rows.map((r) => (
            <label key={r.key} className={'plan-row' + (planId === r.key ? ' picked' : '')}>
              <span>
                <input type="radio" name="plan" value={r.key}
                       checked={planId === r.key} onChange={() => setPlanId(r.key)} />
                {' '}{r.label}
              </span>
              <span className={r.util > 0.9 ? 'warn' : 'ok'}>{r.util.toFixed(2)}</span>
              <span>{r.time.toFixed(1)} min</span>
            </label>
          ))}
        </div>

        <div className="dialog-field">
          <label>操作人</label>
          <input value={operator} onChange={(e) => setOperator(e.target.value)} />
        </div>
        <div className="dialog-field">
          <label>理由 / 备注</label>
          <input value={reason} onChange={(e) => setReason(e.target.value)}
                 placeholder="例：演练确认，北门人流过大，改走东门" />
        </div>

        <div className="dialog-actions">
          <button className="btn-reject" disabled={busy || !open}
                  onClick={() => onConfirm('reject', undefined, operator, reason || '误报驳回')}>
            驳回
          </button>
          <button className="btn-alt" disabled={busy || !open}
                  onClick={() => onConfirm('choose_alt', planId, operator, reason || '采用所列方案')}>
            采用所选方案（{PLAN_CN[planId]}）
          </button>
          <button className="btn-approve" disabled={busy || !open}
                  onClick={() => onConfirm('approve', planId, operator, reason || '确认下发')}>
            确认下发
          </button>
        </div>
        <div className="dialog-tip">决策权在人：确认/驳回都会写入审计（操作人、方案、理由、时间 +08:00）</div>
      </div>
    </div>
  )
}