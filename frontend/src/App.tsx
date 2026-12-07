import { useEffect, useState } from 'react'
import './App.css'
import Scene3D from './Scene3D'
import { getHealth, getVenues, type Health, type Venue } from './api'

export default function App() {
  const [health, setHealth] = useState<Health | null>(null)
  const [venues, setVenues] = useState<Venue[]>([])
  const [error, setError] = useState<string>('')

  useEffect(() => {
    getHealth().then(setHealth).catch((e) => setError(String(e)))
    getVenues().then(setVenues).catch(() => {})
  }, [])

  const floorCount = venues[0]?.floors ?? 0
  const venueName = venues[0]?.name ?? '应急管理大学致远楼'

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          C.A.S.S.I.E. <span className="sub">应急疏散中央自主决策</span>
        </div>
        <div className="status"><span className="badge standby">待机 STANDBY</span></div>
        <button className="trigger" disabled>触发事件（Day4）</button>
      </header>

      <main className="main">
        <section className="scene">
          <Scene3D />
          <div className="scene-hint">3D 场景占位 · Day1 冒烟（整栋立体建模于 Day4 实现）</div>
        </section>

        <aside className="panel">
          <h3>决策面板</h3>
          <div className="card">场景：<b>{venueName}</b></div>
          <div className="card">楼层数：<b>{floorCount || '—'}</b></div>
          <div className="card">openjiuwen：<b>{health?.openjiuwen ?? '—'}</b></div>
          <div className="card">LLM：<b>{health?.llm_ok ? '已配置' : health?.no_llm ? '降级模式' : '未配置'}</b></div>
          <div className="card muted">Agent 轨迹 / 威胁评估 / 方案 / 分级（Day3–5 补充）</div>
          {error && <div className="card err">后端未连接：{error}</div>}
        </aside>
      </main>

      <footer className="bottombar">
        <div>广播文案 / 语音播报 / 手机推送模拟（Day5）</div>
      </footer>
    </div>
  )
}
