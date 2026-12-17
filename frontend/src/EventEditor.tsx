import { useEffect, useState } from 'react'

interface Props {
  onRun: (payload: {
    name: string; floor: number; type: string; location: { x: number; y: number }
    severity: number; crowd_scale: number; development_speed: number; floors: number[]
  }) => void
  busy?: boolean
  /** 在 2D 图上点选的事故点，选定后自动回填楼层与坐标 */
  pick?: { floor: number; x: number; y: number } | null
}

const HAZARDS: [string, string][] = [
  ['fire', '火灾'], ['panic', '拥挤踩踏'], ['gas', '有毒气体泄漏'], ['explosion', '爆炸'], ['chemical', '化学品泄漏'],
]

export default function EventEditor({ onRun, busy, pick }: Props) {
  const [type, setType] = useState('fire')
  const [floor, setFloor] = useState(1)
  const [x, setX] = useState(8.75)
  const [y, setY] = useState(9.5)
  const [severity, setSeverity] = useState(0.35)
  const [crowd, setCrowd] = useState(1.0)
  const [speed, setSpeed] = useState(0.2)
  const [floors, setFloors] = useState('1,2')

  // 在 2D/3D 图上点选事故点后：回填楼层与坐标，并立即按当前灾种/参数触发一次决策
  useEffect(() => {
    if (!pick) return
    setFloor(pick.floor)
    setX(pick.x)
    setY(pick.y)
    if (busy) return
    const fs = floors.split(/[,\s]+/).map((v) => parseInt(v, 10)).filter((v) => v >= 1 && v <= 12)
    onRun({
      name: `自定义 ${HAZARDS.find((h) => h[0] === type)?.[1] ?? type}`,
      floor: pick.floor, type, location: { x: pick.x, y: pick.y },
      severity, crowd_scale: crowd, development_speed: speed,
      floors: fs.length ? fs : [pick.floor],
    })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pick])

  const run = () => {
    const fs = floors.split(/[,\s]+/).map((v) => parseInt(v, 10)).filter((v) => v >= 1 && v <= 12)
    onRun({
      name: `自定义 ${HAZARDS.find((h) => h[0] === type)?.[1] ?? type}`,
      floor, type, location: { x, y }, severity, crowd_scale: crowd,
      development_speed: speed, floors: fs.length ? fs : [floor],
    })
  }

  return (
    <div className="card ev">
      <div className="row-between"><b>自定义事件（Agent 判风险/路线/广播）</b>
        <span className="muted small">人数=人流放大系数</span></div>
      <div className="ev-grid">
        <label>灾种
          <select value={type} onChange={(e) => setType(e.target.value)}>
            {HAZARDS.map(([v, n]) => <option key={v} value={v}>{n}</option>)}
          </select>
        </label>
        <label>楼层
          <input type="number" min={1} max={12} value={floor} onChange={(e) => setFloor(+e.target.value)} />
        </label>
        <label>着火点 X
          <input type="number" step={0.1} value={x} onChange={(e) => setX(+e.target.value)} />
        </label>
        <label>着火点 Y
          <input type="number" step={0.1} value={y} onChange={(e) => setY(+e.target.value)} />
        </label>
        <label>严重度 {severity.toFixed(2)}
          <input type="range" min={0} max={1} step={0.05} value={severity} onChange={(e) => setSeverity(+e.target.value)} />
        </label>
        <label>人流 {crowd.toFixed(2)}×
          <input type="range" min={0.2} max={3} step={0.1} value={crowd} onChange={(e) => setCrowd(+e.target.value)} />
        </label>
        <label>发展速度 {speed.toFixed(2)}
          <input type="range" min={0} max={1} step={0.05} value={speed} onChange={(e) => setSpeed(+e.target.value)} />
        </label>
        <label>影响楼层
          <input type="text" value={floors} onChange={(e) => setFloors(e.target.value)} placeholder="如 1,2" />
        </label>
      </div>
      <div className="row-between" style={{ marginTop: 6 }}>
        <span className="muted small">
          {pick
            ? `已选点：${pick.floor}F · X=${pick.x} · Y=${pick.y} → 自动决策中…（也可改参数后点运行）`
            : '在 2D/3D 图上点击即可选择事故点并自动决策；也可改参数后点运行'}
        </span>
        <button className="btn" disabled={busy} onClick={run}>{busy ? '运行中…' : '运行自定义事件'}</button>
      </div>
    </div>
  )
}
