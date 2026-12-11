import { useState } from 'react'
import { runDrill, type DrillResult } from './api'

interface Props {
  floor: number
  /** 默认用当前楼层的中部位置；有示例时用示例点位 */
  point: { x: number; y: number }
  severity: number
  crowdScale: number
  developmentSpeed: number
  busy?: boolean
  onFloorChange?: (level: number) => void
}

const pct = (v: number) => `${(v * 100).toFixed(1)}%`

export default function DrillPanel(props: Props) {
  const [busy, setBusy] = useState(false)
  const [data, setData] = useState<DrillResult | null>(null)
  const [err, setErr] = useState('')

  const run = async () => {
    setBusy(true)
    setErr('')
    try {
      const d = await runDrill({
        rounds: 3,
        floor: props.floor,
        x: props.point.x,
        y: props.point.y,
        type: 'fire',
        severity: props.severity,
        crowd_scale: props.crowdScale,
        development_speed: props.developmentSpeed,
        floors: [Math.max(1, props.floor - 1), props.floor, Math.min(12, props.floor + 1)],
      })
      setData(d)
      if (d.floor !== props.floor) props.onFloorChange?.(d.floor)
    } catch (e) {
      setErr(String(e))
    } finally {
      setBusy(false)
    }
  }

  const c = data?.compare

  return (
    <div className="card drill">
      <div className="row-between">
        <b>演练模式 · 自演进</b>
        <span className="muted small">POST /api/drills</span>
      </div>
      <div className="muted small">
        3 轮不同人流各跑一遍完整算法；某轮最大出口利用率超预警线就演进分流参数，
        第 4 遍复跑对比（参数无效则回滚）。
      </div>
      <button className="btn drill-btn" disabled={busy || props.busy} onClick={run}>
        {busy ? '演练中…' : `运行演练（${props.floor}F 高风险 · 3 轮）`}
      </button>

      {err && <div className="err small">{err}</div>}

      {c && data && (
        <>
          <div className="drill-cmp">
            <div className="muted small drill-th">
              预警线 {data.threshold.warn} · 红线 {data.threshold.red} · 数值 = 最大出口利用率
            </div>
            <div className="bar-row">
              <span>演进前</span>
              <div className="bar-track">
                <div className="bar before" style={{ width: `${Math.min(100, c.before_max * 100)}%` }} />
              </div>
              <b>{c.before_max.toFixed(3)}</b>
            </div>
            <div className="bar-row">
              <span>演进后</span>
              <div className="bar-track">
                <div className="bar after" style={{ width: `${Math.min(100, c.after_max * 100)}%` }} />
              </div>
              <b>{c.after_max.toFixed(3)}</b>
            </div>
            <div className={'drill-verdict' + (c.improved ? ' ok' : ' muted')}>
              {c.improved
                ? `最大利用率 ${c.before_max.toFixed(3)} → ${c.after_max.toFixed(3)}（下降 ${c.max_drop_pct}%，均值${c.avg_drop_pct >= 0 ? '下降 ' : '上升 '}${Math.abs(c.avg_drop_pct)}%）`
                : '本轮无改善：演进参数经复跑校验后回滚，保持原方案'}
            </div>
          </div>

          <div className="drill-rounds">
            {data.rounds.map((r, i) => (
              <div className="drill-round" key={r.round}>
                <span>R{r.round}</span>
                <span className="muted">人流 ×{r.crowd_scale}</span>
                <span className={r.over_red ? 'warn' : r.over_warn ? 'mid' : 'ok'}>
                  {pct(r.top_utilization)}
                </span>
                <span>{r.top_exit_name}</span>
                <span className="muted">
                  → 演进后 {data.after[i] ? pct(data.after[i].max_utilization) : '—'}
                </span>
              </div>
            ))}
          </div>

          {data.evolution.length === 0 ? (
            <div className="muted small">3 轮均未超过预警线 {data.threshold.warn}，无需演进。</div>
          ) : (
            <div className="drill-evo">
              {data.evolution.map((e, i) => (
                <div className="evo-line" key={i}>
                  <b>R{e.round}</b> {e.exit_name}：{e.action}
                  <div className="muted small">
                    {e.trigger} · {e.before.toFixed(3)} → {e.trial_after.toFixed(3)} ·
                    {e.kept ? ' 参数保留' : ' 参数回滚'}
                  </div>
                </div>
              ))}
            </div>
          )}
          <div className="muted small drill-note">{data.note}</div>
        </>
      )}
    </div>
  )
}