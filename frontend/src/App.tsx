import { useEffect, useState } from 'react'
import './App.css'
import Building3D from './Building3D'
import {
  computeThreat,
  getHealth,
  getVenueDetail,
  type Health,
  type ThreatRes,
  type VenueDetail,
} from './api'

export default function App() {
  const [health, setHealth] = useState<Health | null>(null)
  const [venue, setVenue] = useState<VenueDetail | null>(null)
  const [selectedLevel, setSelectedLevel] = useState<number>(1)
  const [threat, setThreat] = useState<ThreatRes | null>(null)
  const [error, setError] = useState<string>('')

  useEffect(() => {
    getHealth().then(setHealth).catch((e) => setError(String(e)))
    getVenueDetail()
      .then((v) => {
        setVenue(v)
        if (v.floors.length) setSelectedLevel(v.floors[0].level)
      })
      .catch((e) => setError(String(e)))
  }, [])

  const curFloor = venue?.floors.find((f) => f.level === selectedLevel)
  const exitCount = curFloor?.nodes.filter((n) => n.type === 'exit').length ?? 0

  async function runThreatDemo() {
    if (!venue) return
    try {
      const res = await computeThreat({
        floor: selectedLevel,
        x: (venue.size_m?.w ?? 60) / 2,
        y: (venue.size_m?.h ?? 40) / 2,
        severity: 0.5,
        development_speed: 0.2,
      })
      setThreat(res)
    } catch (e) {
      setError(String(e))
    }
  }

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          C.A.S.S.I.E. <span className="sub">应急疏散中央自主决策</span>
        </div>
        <div className="floors">
          {venue?.floors.map((f) => (
            <button
              key={f.level}
              className={'floor-btn' + (f.level === selectedLevel ? ' active' : '')}
              onClick={() => setSelectedLevel(f.level)}
            >
              {f.level}F{f.simplified ? '*' : ''}
            </button>
          ))}
        </div>
        <div className="status"><span className="badge standby">待机 STANDBY</span></div>
      </header>

      <main className="main">
        <section className="scene">
          <Building3D venue={venue} selectedLevel={selectedLevel} />
          <div className="scene-hint">
            整栋多层立体 · 当前 {selectedLevel}F（半透明=其他层，* 为简化层）
          </div>
        </section>

        <aside className="panel">
          <h3>决策面板</h3>
          <div className="card">场景：<b>{venue?.name ?? '—'}</b></div>
          <div className="card">总楼层：<b>{venue?.floors.length ?? '—'}</b> · 本层教室：<b>{curFloor?.areas.length ?? '—'}</b> · 出口：<b>{exitCount}</b></div>
          <div className="card">openjiuwen：<b>{health?.openjiuwen ?? '—'}</b></div>
          <div className="card">LLM：<b>{health?.llm_ok ? '已配置' : health?.no_llm ? '降级模式' : '未配置'}</b></div>
          <button className="btn" onClick={runThreatDemo} disabled={!venue}>示例威胁评估（本层中心）</button>
          {threat && (
            <div className="card">
              威胁评估：R=<b>{threat.radius.toFixed(2)}m</b> · 暴露≈<b>{threat.exposed_people.toFixed(0)}</b>人 ·
              等级 <b>{threat.severity_level}</b>
            </div>
          )}
          <div className="card muted">路由 / 分流 / 分级 / Agent 轨迹（Day3–5 补充）</div>
          {error && <div className="card err">后端未连接：{error}</div>}
        </aside>
      </main>

      <footer className="bottombar">
        <div>广播文案 / 语音播报 / 手机推送模拟（Day5）</div>
      </footer>
    </div>
  )
}
