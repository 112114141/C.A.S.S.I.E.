import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import './App.css'
import Building3D from './Building3D'
import FloorPlan2D from './FloorPlan2D'
import SceneBoundary, { webglAvailable } from './SceneBoundary'
import AgentTrace from './AgentTrace'
import ConfirmDialog from './ConfirmDialog'
import DrillPanel from './DrillPanel'
import RealtimeCard from './RealtimeCard'
import EventEditor from './EventEditor'
import SettingsModal from './SettingsModal'
import AgentChat from './AgentChat'

const HAZARD_CN: Record<string, string> = {
  fire: '火灾', panic: '拥挤踩踏', gas: '有毒气体泄漏', explosion: '爆炸', chemical: '化学品泄漏',
}
import { buildNodeIndex, exitColorMap, planLines } from './geometry'
import {
  confirmEvent,
  createEvent,
  getEvent,
  getExamples,
  getHealth,
  getHistory,
  getStatus,
  getVenueDetail,
  openEventStream,
  type EventDetail,
  type Example,
  type Health,
  type SmhStatus,
  type TraceStep,
  type VenueDetail,
} from './api'

const STATUS_CN: Record<string, string> = {
  standby: '待机 STANDBY',
  awake: '唤醒 AWAKE',
  emergency: '应急 EMERGENCY',
  recovering: '恢复 RECOVERING',
}

const LEVEL_CN: Record<string, string> = { low: '低风险', medium: '中风险', high: '高风险' }

/** 弹窗常挂载占位事件：无事件时只渲染空内容（隐藏状态） */
const emptyEvent: EventDetail = {
  event_id: '—', state: 'idle', created_at: '', input: {}, audit: [],
}

export default function App() {
  const [health, setHealth] = useState<Health | null>(null)
  const [venue, setVenue] = useState<VenueDetail | null>(null)
  const [examples, setExamples] = useState<{ low_risk: Example; high_risk: Example } | null>(null)
  const [selectedLevel, setSelectedLevel] = useState<number>(1)
  const [status, setStatus] = useState<SmhStatus | null>(null)
  const [steps, setSteps] = useState<TraceStep[]>([])
  const [detail, setDetail] = useState<EventDetail | null>(null)
  const [running, setRunning] = useState<boolean>(false)
  const [confirmBusy, setConfirmBusy] = useState(false)
  const [history, setHistory] = useState<any[]>([])
  const [voiceOn, setVoiceOn] = useState(true)
  const [cfgOpen, setCfgOpen] = useState(false)
  const [rtFrame, setRtFrame] = useState<any>(null)
  const [rtPlan, setRtPlan] = useState<any>(null)
  const [pick, setPick] = useState<{ floor: number; x: number; y: number } | null>(null)
  // 点选节流：同一时刻只允许一个事件在跑，且两次点选至少间隔 1.5s，避免连点刷出一串事件
  const lastPickAt = useRef(0)
  const runningRef = useRef(false)
  runningRef.current = running
  const throttled = useRef(false)
  const handlePick = useCallback((floor: number, x: number, y: number) => {
    if (runningRef.current || throttled.current) return
    const now = Date.now()
    if (now - lastPickAt.current < 1500) return
    lastPickAt.current = now
    throttled.current = true
    window.setTimeout(() => { throttled.current = false }, 1500)
    setPick({ floor, x, y })
  }, [])
  const [hazardType, setHazardType] = useState<'fire' | 'panic' | 'gas' | 'explosion' | 'chemical'>('fire')
  const [viewMode, setViewMode] = useState<'focus' | 'stack' | '2d'>('focus')
  const [resetToken, setResetToken] = useState(0)
  const [planKey, setPlanKey] = useState<'main' | 'alt1' | 'alt2'>('main')
  const [error, setError] = useState<string>('')
  const closeStream = useRef<null | (() => void)>(null)

  useEffect(() => {
    getHealth().then(setHealth).catch((e) => setError(String(e)))
    getVenueDetail()
      .then((v) => {
        setVenue(v)
        if (v.floors.length) setSelectedLevel(v.floors[0].level)
      })
      .catch((e) => setError(String(e)))
    getExamples().then(setExamples).catch((e) => setError(String(e)))
    getHistory(5).then(setHistory).catch(() => undefined)
    getStatus().then(setStatus).catch(() => undefined)
    const t = setInterval(() => getStatus().then(setStatus).catch(() => undefined), 3000)
    return () => clearInterval(t)
  }, [])

  const speak = (text: string) => {
    if (!voiceOn || !text || typeof window === 'undefined' || !window.speechSynthesis) return
    const synth = window.speechSynthesis
    const utter = () => {
      const u = new SpeechSynthesisUtterance(text)
      u.lang = 'zh-CN'
      u.rate = 0.95
      // 必须显式绑定中文 voice：Chrome 默认 voice 常是 en-US，用它读中文会静音
      const zh = synth.getVoices().find((v) => /^zh/i.test(v.lang))
      if (zh) u.voice = zh
      synth.cancel()
      synth.speak(u)
    }
    // Chrome 首次 getVoices() 为空，等 voiceschanged（或 600ms 兜底）后再发声
    if (!synth.getVoices().length) {
      let fired = false
      const once = () => {
        if (fired) return
        fired = true
        synth.removeEventListener('voiceschanged', once)
        utter()
      }
      synth.addEventListener('voiceschanged', once)
      window.setTimeout(once, 600)
    } else {
      utter()
    }
  }

  const runScenario = useCallback(async (kind: 'low_risk' | 'high_risk') => {
    if (!examples) return
    setError('')
    setSteps([])
    setDetail(null)
    setRunning(true)
    // 触发场景立即切到事发楼层：评委点「场景 B」时 3D/2D 马上跳到 2F，不用等事件跑完
    if (examples[kind].floor) setSelectedLevel(examples[kind].floor)
    try {
      const created = await createEvent({ ...examples[kind], type: hazardType })
      closeStream.current?.()
      closeStream.current = openEventStream(
        created.event_id,
        (s) => setSteps((prev) => [...prev, s]),
        async (finalState) => {
          setRunning(false)
          const d = await getEvent(created.event_id)
          setDetail(d)
          if (d.input?.floor) setSelectedLevel(d.input.floor)
          if (finalState === 'dispatched' && d.broadcast?.text) speak(d.broadcast.text)
        },
        (e) => setError('SSE 连接异常：' + String(e)),
      )
      const d = await getEvent(created.event_id)
      setDetail(d)
    } catch (e) {
      setRunning(false)
      setError(String(e))
    }
  }, [examples, voiceOn, hazardType])

  const runCustomEvent = useCallback(async (payload: any) => {
    setError(''); setSteps([]); setDetail(null); setRunning(true)
    if (payload.floor) setSelectedLevel(payload.floor)
    try {
      const created = await createEvent(payload as any)
      closeStream.current?.()
      closeStream.current = openEventStream(
        created.event_id,
        (s) => setSteps((prev) => [...prev, s]),
        async (finalState) => {
          setRunning(false)
          const d = await getEvent(created.event_id)
          setDetail(d)
          if (d.input?.floor) setSelectedLevel(d.input.floor)
          if (finalState === 'dispatched' && d.broadcast?.text) speak(d.broadcast.text)
        },
        (e) => setError('SSE 连接异常：' + String(e)),
      )
      const d = await getEvent(created.event_id)
      setDetail(d)
      setPick(null)  // 已生成事件，清掉蓝色待选标记（改用红色起火点显示）
    } catch (e) { setRunning(false); setError(String(e)) }
  }, [voiceOn])

  const onConfirm = async (
    action: 'approve' | 'choose_alt' | 'reject',
    planId: string | undefined,
    operator: string,
    reason: string,
  ) => {
    if (!detail) return
    setConfirmBusy(true)
    const send = () => confirmEvent(detail.event_id, { action, operator, plan_id: planId, reason })
    try {
      try {
        await send()
      } catch (e) {
        // 后端可能仍在 running（点击早于状态切换）：等 700ms 重试一次，避免演示时手快失败
        if (String(e).includes('409')) {
          await new Promise((r) => setTimeout(r, 700))
          await send()
        } else {
          throw e
        }
      }
    } catch (e) {
      setError(String(e))
    } finally {
      setConfirmBusy(false)
      // 确认/驳回后事件已离开 running，显式释放，避免后续点选被"运行中"挡住
      setRunning(false)
    }
  }

  // 事件进行中/待确认期间持续同步详情（否则确认弹窗永远等不到 awaiting_confirm）
  useEffect(() => {
    const id = detail?.event_id
    if (!id) return
    const st = detail?.state
    if (!(running || st === 'awaiting_confirm')) return
    const t = setInterval(() => getEvent(id).then(setDetail).catch(() => undefined),
                          running ? 1200 : 1500)
    return () => clearInterval(t)
  }, [detail?.event_id, detail?.state, running])

  useEffect(() => {
    if (detail?.state && ['dispatched', 'rejected', 'expired'].includes(detail.state)) {
      getHistory(5).then(setHistory).catch(() => undefined)
    }
    // 高风险事件停在 awaiting_confirm 时 SSE 不会结束 → running 会一直为 true，导致点选被节流挡住；
    // 只要后端状态不再是 running，就释放"运行中"（确认/驳回后同理）。
    if (detail?.state && detail.state !== 'running') {
      setRunning(false)
    }
  }, [detail?.state])

  // 无 WebGL（评委机 / 远程桌面常见）时自动降到 2D，避免整块黑屏
  useEffect(() => {
    if (!webglAvailable()) setViewMode('2d')
  }, [])

  const curFloor = venue?.floors.find((f) => f.level === selectedLevel)
  const exitCount = curFloor?.nodes.filter((n) => n.type === 'exit').length ?? 0
  const stairCount = new Set(
    (curFloor?.nodes ?? []).filter((n) => n.type === 'stair').map((n) => Math.round(n.x)),
  ).size   // 同层两条走廊各有一组楼梯节点，按 x 去重 = 实际楼梯部数
  const detailTag =
    curFloor?.detail_level === 'detailed'
      ? '精建（按图纸）'
      : curFloor?.detail_level === 'same_as_4f'
        ? '与 4 层同构'
        : '简化层'
  const risk = detail?.risk
  const plans = detail?.plans
  const state = status?.state || 'standby'

  const nodeIndex = useMemo(() => buildNodeIndex(venue), [venue])
  const activePlan = (plans ? plans[planKey] : null) ?? rtPlan
  const activeLines = useMemo(() => planLines(activePlan, nodeIndex), [activePlan, nodeIndex])
  const exitColors = useMemo(() => exitColorMap(activePlan), [activePlan])
  const hazard = detail?.input
    ? { floor: detail.input.floor, x: detail.input.location?.x ?? 0, y: detail.input.location?.y ?? 0 }
    : null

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
        <div className="status">
          <button className="link" onClick={() => setCfgOpen(true)}>⚙ 模型</button>
          <span className={'badge ' + state}>{STATUS_CN[state] || state}</span>
        </div>
      </header>

      <main className="main">
        <section className="left">
          <div className="scene-toolbar">
            <div className="seg">
              <button className={'seg-btn' + (viewMode === 'focus' ? ' on' : '')}
                      onClick={() => setViewMode('focus')}>3D 单层聚焦</button>
              <button className={'seg-btn' + (viewMode === 'stack' ? ' on' : '')}
                      onClick={() => setViewMode('stack')}>3D 分层展开</button>
              <button className={'seg-btn' + (viewMode === '2d' ? ' on' : '')}
                      onClick={() => setViewMode('2d')}>2D 平面</button>
            </div>
            {viewMode !== '2d' && (
              <button className="seg-btn" onClick={() => setResetToken((n) => n + 1)}
                      title="重置 3D 相机到俯视">俯视复位</button>
            )}
            {plans && (
              <div className="seg">
                {(['main', 'alt1', 'alt2'] as const).map((k) => (
                  <button key={k} className={'seg-btn' + (planKey === k ? ' on' : '')}
                          onClick={() => setPlanKey(k)}>
                    {k === 'main' ? '主方案' : k === 'alt1' ? '备选 1' : '备选 2'}
                    {plans[k] && <span className="seg-val">{plans[k]!.max_utilization.toFixed(2)}</span>}
                  </button>
                ))}
              </div>
            )}
          </div>

          <div className="scene">
            <SceneBoundary onFallback={() => setViewMode('2d')}>
              {/* 两个视图都保持挂载，用显隐切换：避免卸载 WebGL 场景时 drei Html 触发 removeChild 报错 */}
              <div className={'view-layer' + (viewMode === '2d' ? ' off' : '')}>
                <Building3D venue={venue} selectedLevel={selectedLevel} frame={rtFrame}
                            mode={viewMode === '2d' ? 'focus' : viewMode}
                            plan={activePlan} hazard={hazard}
                            paused={viewMode === '2d'} resetToken={resetToken}
                            onPick={(x, y) => handlePick(selectedLevel, x, y)} />
              </div>
              <div className={'view-layer' + (viewMode === '2d' ? '' : ' off')}>
                <FloorPlan2D frame={rtFrame} floor={curFloor} lines={activeLines} plan={activePlan} hazard={hazard}
                  pick={pick && pick.floor === (curFloor?.level ?? selectedLevel) ? pick : null}
                  onPick={(x, y) => handlePick(curFloor?.level ?? selectedLevel, x, y)} />
              </div>
            </SceneBoundary>
            <div className="safety-banner" title="应急状态下电梯停用，请一律走安全楼梯">
              🚫 本楼电梯已封锁 · 禁止乘坐电梯，请走安全楼梯
            </div>
            {viewMode !== '2d' && (
              <div className="scene-hint">
                当前 {selectedLevel}F（{detailTag}，* 为简化层）· 房间 {curFloor?.areas.length ?? '—'} · 楼梯 {stairCount} · 出口 {exitCount}
                {' · 拖拽旋转 / 滚轮缩放'}
              </div>
            )}
            {activePlan && (
              <div className={'plan2d-legend' + (viewMode === '2d' ? ' light' : '')}>
                {[...exitColors.entries()].map(([id, color]) => (
                  <span key={id} className="legend-row">
                    <span className="dot" style={{ background: color }} />
                    {id.replace('exit_', '')}
                    <b style={{ color: (activePlan.exit_utilization?.[id] ?? 0) > 0.9 ? '#fb7185' : '#34d399' }}>
                      {((activePlan.exit_utilization?.[id] ?? 0) * 100).toFixed(0)}%
                    </b>
                  </span>
                ))}
                <span className="legend-row muted">
                  {viewMode === '2d' ? '虚线=疏散路径 · 线宽=人数' : '管道=疏散路径 · 粗细=人数'}
                </span>
              </div>
            )}
          </div>
          <div className="trace-wrap">
            <div className="trace-title">
              Agent 执行轨迹 <span className="muted">（SSE 实时推送 · 生态组件已标注）</span>
            </div>
            <AgentTrace steps={steps} />
          </div>
        </section>

        <aside className="panel">
          <h3>决策面板</h3>

          <div className="card">
            <div className="row-between">
              <span>场景：<b>{venue?.name ?? '—'}</b></span>
              <span className="muted">{venue?.floors.length ?? '—'} 层</span>
            </div>
            <div className="muted small">
              openjiuwen {health?.openjiuwen ?? '—'} · LLM{' '}
              {health?.llm_ok ? '已配置' : health?.no_llm ? '降级模式' : '未配置'} ·
              本层可燃物 {curFloor?.fire_load_kg ?? '—'} kg
            </div>
          </div>

          <EventEditor onRun={runCustomEvent} busy={running} pick={pick} />

          <div className="scenes">
            <label className="muted small" style={{ alignSelf: 'center', marginRight: 6 }}>
              灾种：
              <select value={hazardType} onChange={(e) => setHazardType(e.target.value as typeof hazardType)}
                      style={{ marginLeft: 4, padding: "2px 6px", borderRadius: 6 }}>
                <option value="fire">火灾</option>
                <option value="panic">拥挤踩踏</option>
                <option value="gas">有毒气体泄漏</option>
                <option value="explosion">爆炸</option>
                <option value="chemical">化学品泄漏</option>
              </select>
            </label>
            <button className="btn btn-a" disabled={!examples || running}
                    onClick={() => runScenario('low_risk')}>
              场景 A · 1F 合教二{HAZARD_CN[hazardType] ?? '火灾'}（低风险 → 自动下发）
            </button>
            <button className="btn btn-b" disabled={!examples || running}
                    onClick={() => runScenario('high_risk')}>
              场景 B · 2F 机房{HAZARD_CN[hazardType] ?? '火灾'}（高风险 → 人工确认）
            </button>
          </div>

          <DrillPanel
            floor={detail?.input?.floor ?? examples?.high_risk.floor ?? selectedLevel}
            point={detail?.input?.location ?? examples?.high_risk.location ?? { x: 0, y: 0 }}
            severity={detail?.input?.severity ?? examples?.high_risk.severity ?? 0.5}
            crowdScale={detail?.input?.crowd_scale ?? examples?.high_risk.crowd_scale ?? 1}
            developmentSpeed={detail?.input?.development_speed ?? examples?.high_risk.development_speed ?? 1}
            busy={running}
            onFloorChange={setSelectedLevel}
          />

          {detail && (
            <div className="card">
              <div className="row-between">
                <b>{detail.input?.floor}F · {detail.input?.hazard_room || '起火点'}</b>
                <span className="muted small">{detail.event_id}</span>
              </div>
              <div className="kv">
                危险半径 <b>{detail.threat?.radius ?? '—'} m</b> · 暴露 <b>{detail.threat?.exposed ?? '—'}</b> 人
              </div>
              {risk && (
                <div className="kv">
                  风险 <b className={'lvl ' + risk.level}>{LEVEL_CN[risk.level] || risk.level}</b>
                  （{risk.score} / 置信度 {risk.confidence_pct}%）
                  {risk.nearest_exit_m !== undefined && <> · 距最近出口 {risk.nearest_exit_m} m</>}
                </div>
              )}
              {risk?.rules?.length ? <div className="muted small">规则：{risk.rules.join('、')}</div> : null}
              {detail.engine?.engine && (
                <div className="kv engine-line">
                  引擎 <b className={'eng ' + (detail.engine.degraded ? 'eng-deg' : 'eng-ok')}>
                    {detail.engine.engine}
                  </b>
                  {' '}· 工具调用 {detail.engine.tool_calls ?? 0} · 模型调用 {detail.engine.model_calls ?? 0}
                  {detail.engine.filled_steps ? ` · 补算 ${detail.engine.filled_steps} 步` : ''}
                </div>
              )}
            </div>
          )}

          {plans && (
            <div className="card">
              <div className="row-between">
                <b>疏散方案</b>
                <span className="muted small">优化前 {plans.initial_max_utilization?.toFixed(2)}</span>
              </div>
              {(['main', 'alt1', 'alt2'] as const).map((k) => {
                const p = plans[k]
                if (!p) return null
                return (
                  <div className={'plan-line' + (detail?.decision?.plan_id === k ? ' chosen' : '')} key={k}>
                    <span>{k === 'main' ? '主方案' : k === 'alt1' ? '备选 1' : '备选 2'}</span>
                    <span className={p.max_utilization > 0.9 ? 'warn' : 'ok'}>{p.max_utilization.toFixed(2)}</span>
                    <span>{p.est_total_time_min.toFixed(1)} min</span>
                  </div>
                )
              })}
            </div>
          )}

          <RealtimeCard onFrame={(f, p) => { setRtFrame(f); if (p) setRtPlan(p) }}
            hazard={detail?.input ? {
              floor: detail.input.floor ?? 1,
              x: detail.input.location?.x ?? 0,
              y: detail.input.location?.y ?? 0,
              type: detail.input.type,
              severity: detail.input.severity ?? 0.5,
              development_speed: detail.input.development_speed ?? 0.2,
            } : { floor: 1, x: 8.75, y: 9.5, type: 'fire', severity: 0.35, development_speed: 0.2 }}
            crowdScale={detail?.input?.crowd_scale ?? 1}
            floors={detail?.input?.floors ?? [1, 2]}
          />

          <AgentChat messages={detail?.agent_messages} />

          {detail?.broadcast?.text && (
            <div className="card broadcast">
              <div className="row-between">
                <b>广播文案</b>
                <button className="link" onClick={() => speak(detail.broadcast!.text)}>🔊 重播</button>
              </div>
              <div className="broadcast-text">{detail.broadcast.text}</div>
              <div className="muted small">通道：{detail.broadcast.channels.join(' / ')}</div>
            </div>
          )}

          {detail?.decision?.explain && (
            <div className="card">
              <b>决策解释</b>
              <div className="explain">{detail.decision.explain}</div>
            </div>
          )}

          {history.length > 0 && (
            <div className="card">
              <div className="row-between"><b>历史参照</b><span className="muted small">/api/history</span></div>
              {history.slice(0, 3).map((h) => (
                <div className="hist-line" key={h.event_id}>
                  {h.floor}F · {HAZARD_CN[h.type] ?? h.type} · 最大利用率 {Number(h.max_util).toFixed(2)} · {Number(h.est_time).toFixed(1)}min
                </div>
              ))}
            </div>
          )}

          <div className="card">
            <div className="row-between">
              <span>语音播报</span>
              <button className={'switch' + (voiceOn ? ' on' : '')} onClick={() => setVoiceOn(!voiceOn)}>
                {voiceOn ? '开' : '关'}
              </button>
            </div>
          </div>

          {error && <div className="card err">后端未连接：{error}</div>}
        </aside>
      </main>

      <SettingsModal open={cfgOpen} onClose={() => setCfgOpen(false)} />

      <footer className="bottombar">
        <span>openjiuwen 生态：ReActAgent · WorkflowAgent · ToolCard ×9 ｜ 记忆 L0–L3（本地 SQLite）</span>
        <span className="muted">｜感知 → 威胁评估 → 路线规划 → 分流 → 分级 → 确认 → 广播</span>
      </footer>

      {/* 常挂载 + 显隐：避免确认瞬间卸载弹窗 DOM 触发浏览器 removeChild 冲突 */}
      <ConfirmDialog open={detail?.state === 'awaiting_confirm'} event={detail ?? emptyEvent}
                     onConfirm={onConfirm} busy={confirmBusy} />
    </div>
  )
}