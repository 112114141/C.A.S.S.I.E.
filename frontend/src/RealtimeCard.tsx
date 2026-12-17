import { useEffect, useState } from 'react'
import { runRealtime } from './api'

interface Props {
  hazard?: {
    floor: number; x: number; y: number; type?: string; severity?: number; development_speed?: number
  } | null
  crowdScale?: number
  floors?: number[]
  onFrame?: (f: any, plan: any) => void
}

export default function RealtimeCard({ hazard, crowdScale = 1, floors, onFrame }: Props) {
  const [data, setData] = useState<any>(null)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')
  const [playing, setPlaying] = useState(false)
  const [idx, setIdx] = useState(0)

  const run = async () => {
    setBusy(true); setErr('')
    try {
      setData(await runRealtime({ hazard, crowd_scale: crowdScale, floors, step_s: 30 }))
    } catch (e) { setErr(String(e)) } finally { setBusy(false) }
  }

  const allFrames = data?.frames ?? []
  const frames = data ? data.frames.filter((_: any, i: number) => i % 2 === 0) : []
  useEffect(() => {
    if (!playing || !data) return
    const t = setInterval(() => setIdx((i) => (i + 1) % data.frames.length), 350)
    return () => clearInterval(t)
  }, [playing, data])
  useEffect(() => {
    const f = allFrames[idx] ?? null
    onFrame?.(f, data ? { routes: data.routes ?? [], exit_utilization: f?.exit_utilization ?? {} } : null)
  }, [idx, data])
  return (
    <div className="card rt">
      <div className="rt-head">
        <b>实时分流（时间推进 + 拥堵反馈）</b>
        <span>
          <button className="btn" disabled={busy} onClick={run}>{busy ? '仿真中…' : '运行实时仿真'}</button>
          {data && (
            <button className="btn" style={{ marginLeft: 6 }} onClick={() => setPlaying((v) => !v)}>
              {playing ? '暂停' : '播放'}
            </button>
          )}
        </span>
      </div>
      {err && <div className="err">{err}</div>}
      {data && (
        <div>
          <div className="rt-sum">
            总人数 {data.summary.total_people} · 已疏散 {data.summary.evacuated} · 剩余 {data.summary.remaining} ·
            峰值利用率 <b>{data.summary.peak_utilization}</b> · 再分配 {data.summary.reassign_count} 次
            （静态方案 {data.summary.static_max_utilization}）
          </div>
          {allFrames.length > 1 && (
            <input type="range" min={0} max={allFrames.length - 1} value={idx}
                   onChange={(e) => { setIdx(+e.target.value); setPlaying(false) }}
                   style={{ width: '100%' }} />
          )}
          <div className="rt-chart">
            {frames.map((f: any) => (
              <div key={f.t_min} className="rt-col" title={`t=${f.t_min}min remaining=${f.remaining}`}>
                <div className="rt-bars">
                  {Object.entries(f.exit_utilization).map(([k, v]: any) => (
                    <div key={k} className={'rt-bar' + (v > 0.9 ? ' hot' : '')}
                         style={{ height: Math.min(44, Math.max(2, v * 44)) }} title={`${k} ${v}`} />
                  ))}
                </div>
                <span className="rt-t">{Math.round(f.t_min)}m</span>
              </div>
            ))}
          </div>
          {data.reassignments.length > 0 && (
            <ul className="rt-list">
              {data.reassignments.slice(0, 6).map((r: any, i: number) => (
                <li key={i}>{r.t_min}m：{r.area_id} 由 {r.from} → {r.to}（原利用率 {r.from_util}）</li>
              ))}
            </ul>
          )}
          <div className="rt-note muted small">
            {allFrames[idx] && (
              <span style={{ marginRight: 8 }}>
                当前帧 t={allFrames[idx].t_min}m · 剩余 {allFrames[idx].remaining} 人 · 已疏散 {allFrames[idx].evacuated}
              </span>
            )}
            每 30s 推进：区域按 剩余/预计时间 释放，出口按容量/分钟限流，利用率大于 0.9 时把最慢的大区域转给最空出口。
          </div>
        </div>
      )}
    </div>
  )
}
