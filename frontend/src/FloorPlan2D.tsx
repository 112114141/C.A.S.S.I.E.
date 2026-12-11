import type { PlanResult, VFloor } from './api'
import type { RouteLine } from './geometry'

interface Props {
  floor: VFloor | undefined
  lines: RouteLine[]
  plan: PlanResult | null | undefined
  hazard?: { floor?: number; x: number; y: number } | null
}

/** pastel 图纸配色（浅色底 + 深字） */
const FILL: Record<string, string> = {
  classroom: '#dbeafe', lecture: '#bfdbfe', hall: '#ede9fe', lobby: '#f5f3ff',
  meeting: '#fae8ff', lab: '#ffedd5', office: '#d1fae5', restroom: '#f1f5f9',
  elevator: '#e2e8f0', corridor: '#f8fafc', door_area: '#fce7f3',
}
const STROKE: Record<string, string> = {
  classroom: '#3b82f6', lecture: '#2563eb', hall: '#8b5cf6', lobby: '#a78bfa',
  meeting: '#c026d3', lab: '#ea580c', office: '#059669', restroom: '#94a3b8',
  elevator: '#64748b', corridor: '#cbd5e1', door_area: '#ec4899',
}
const fillOf = (t: string) => FILL[t] || '#ecfdf5'
const strokeOf = (t: string) => STROKE[t] || '#10b981'

const utilColor = (u?: number) =>
  u === undefined ? '#15803d' : u > 0.9 ? '#dc2626' : u > 0.7 ? '#b45309' : '#15803d'

const EXIT_CN: Record<string, string> = {
  exit_north: '北门', exit_main_south: '大厅正门', exit_east: '东门', exit_south: '南门',
}

function wrapName(name: string, max = 7): string[] {
  if (name.length <= max) return [name]
  const mid = Math.ceil(name.length / 2)
  return [name.slice(0, mid), name.slice(mid)]
}

export default function FloorPlan2D({ floor, lines, plan, hazard }: Props) {
  if (!floor) return <div className="plan2d-empty">选择楼层后显示平面图</div>

  const w = floor.size_m?.w ?? 62.5
  const h = floor.size_m?.h ?? 34
  /** 关键：数据 y 向北增大，SVG y 向下增大 → 翻转，保证“上北下南”，与原始疏散图同向 */
  const Y = (v: number) => h - v

  const rooms = floor.areas.filter((a) => a.type !== 'void' && a.box)
  const exits = floor.nodes.filter((n) => n.type === 'exit')
  const stairs = floor.nodes.filter((n) => n.type === 'stair')
  const stairXs = [...new Set(stairs.map((n) => Math.round(n.x)))]
  const util = plan?.exit_utilization ?? {}
  const floorLines = lines.filter((l) => l.points.some((p) => p.level === floor.level))
  const showHazard = hazard && (hazard.floor === undefined || hazard.floor === floor.level)
  const people = rooms.reduce((s, a) => s + (a.people || 0), 0)

  const M = 9
  const vb = `${-M} ${-M} ${w + M * 2} ${h + M * 2}`

  return (
    <div className="plan2d-wrap plan2d-light">
      <div className="plan2d-head">
        <b>{floor.name} 疏散平面图</b>
        <span className="plan2d-sub">
          {w.toFixed(1)}m × {h.toFixed(1)}m · {rooms.length} 个房间 · 约 {people} 人 · 上北下南（与原始疏散图同向）
        </span>
      </div>

      <svg className="plan2d" viewBox={vb} preserveAspectRatio="xMidYMid meet">
        <defs>
          <pattern id="stairHatch" width="1.1" height="1.1" patternUnits="userSpaceOnUse"
                   patternTransform="rotate(45)">
            <line x1="0" y1="0" x2="0" y2="1.1" stroke="#b45309" strokeWidth="0.18" />
          </pattern>
          {floorLines.map((l, i) => (
            <marker key={i} id={`arr-${i}`} viewBox="0 0 10 10" refX="7" refY="5"
                    markerWidth="5" markerHeight="5" orient="auto-start-reverse">
              <path d="M 0 0 L 10 5 L 0 10 z" fill={l.color} />
            </marker>
          ))}
        </defs>

        <rect x={-M} y={-M} width={w + M * 2} height={h + M * 2} fill="#fbfdff" />
        <rect x={0} y={0} width={w} height={h} fill="#ffffff" stroke="#334155" strokeWidth="0.35" />

        {rooms.map((a) => {
          const b = a.box!
          const bw = b.x1 - b.x0
          const bh = b.y1 - b.y0
          const x = b.x0
          const y = Y(b.y1)
          const cx = (b.x0 + b.x1) / 2
          const cy = Y((b.y0 + b.y1) / 2)
          const big = bw >= 7 && bh >= 4.2
          const tiny = bw < 4.6 || bh < 3.4
          const shortName = a.type === 'restroom' ? '卫' : a.type === 'elevator' ? '梯' : a.name
          const parts = big ? wrapName(a.name) : []
          return (
            <g key={a.id}>
              <rect x={x} y={y} width={bw} height={bh}
                    fill={fillOf(a.type)} stroke={strokeOf(a.type)} strokeWidth="0.22">
                <title>{`${a.name} · ${a.people} 人`}</title>
              </rect>
              {big && (
                <text x={cx} y={cy - (parts.length > 1 ? 0.9 : 0.2)}
                      fill="#0f172a" fontSize="1.55" fontWeight="600" textAnchor="middle">
                  {parts.map((s, k) => (<tspan key={k} x={cx} dy={k === 0 ? 0 : 1.9}>{s}</tspan>))}
                </text>
              )}
              {big && (
                <text x={cx} y={cy + (parts.length > 1 ? 3.4 : 1.9)}
                      fill="#475569" fontSize="1.2" textAnchor="middle">{a.people} 人</text>
              )}
              {!big && !tiny && (
                <text x={cx} y={cy + 0.5} fill="#334155" fontSize="1.15" textAnchor="middle">
                  {a.name.length > 8 ? a.name.slice(0, 8) : a.name}
                </text>
              )}
              {tiny && (
                <text x={cx} y={cy + 0.55} fill="#475569" fontSize="1.5" textAnchor="middle">{shortName}</text>
              )}
            </g>
          )
        })}

        {floorLines.map((l, i) => {
          const pts = l.points.filter((p) => p.level === floor.level)
          if (pts.length < 2) return null
          const d = pts.map((p, k) => `${k === 0 ? 'M' : 'L'} ${p.x} ${Y(p.y)}`).join(' ')
          const width = Math.max(0.4, Math.min(1.0, l.people / 110))
          return (
            <g key={`${l.area_id}-${l.exit_id}-${i}`}>
              <path d={d} fill="none" stroke="#ffffff" strokeOpacity="0.9"
                    strokeWidth={width + 0.35} strokeLinecap="round" strokeLinejoin="round" />
              <path d={d} fill="none" stroke={l.color} strokeOpacity="0.9" strokeWidth={width}
                    strokeDasharray="1.4 0.9" strokeLinecap="round" markerEnd={`url(#arr-${i})`} />
            </g>
          )
        })}

        {stairXs.map((sx) => {
          const sy = stairs.find((n) => Math.round(n.x) === sx)?.y ?? h / 2
          return (
            <g key={`stair-${sx}`}>
              <rect x={sx - 1.4} y={Y(sy) - 1.4} width="2.8" height="2.8"
                    fill="url(#stairHatch)" stroke="#b45309" strokeWidth="0.25" />
              <text x={sx} y={Y(sy) + 3.2} fill="#92400e" fontSize="1.25" textAnchor="middle">楼梯</text>
            </g>
          )
        })}

        {exits.map((n) => {
          const u = util[n.id]
          const color = utilColor(u)
          const name = EXIT_CN[n.id] || n.id
          const onNorth = n.y >= h - 0.01
          const onSouth = n.y <= 0.01
          const onEast = n.x >= w - 0.01
          const lx = onEast ? n.x + 1.2 : n.x
          const ly = onNorth ? Y(n.y) - 3.2 : onSouth ? Y(n.y) + 4.6 : Y(n.y) + 0.5
          return (
            <g key={n.id}>
              <rect x={n.x - 1.6} y={Y(n.y) - 0.7} width="3.2" height="1.4"
                    fill="#ffffff" stroke={color} strokeWidth="0.35" rx="0.3" />
              <circle cx={n.x} cy={Y(n.y)} r="0.65" fill={color} />
              <text x={lx} y={ly} fill={color} fontSize="1.6" fontWeight="700"
                    textAnchor={onEast ? 'start' : 'middle'}>
                {name}{u !== undefined ? ` ${Math.round(u * 100)}%` : ''}
              </text>
            </g>
          )
        })}

        {showHazard && (
          <g>
            <circle cx={hazard!.x} cy={Y(hazard!.y)} r="2.6" fill="#ef4444" fillOpacity="0.14"
                    stroke="#dc2626" strokeWidth="0.3" className="hazard-pulse" />
            <circle cx={hazard!.x} cy={Y(hazard!.y)} r="0.85" fill="#dc2626" />
            <text x={hazard!.x} y={Y(hazard!.y) - 3.6} fill="#b91c1c" fontSize="1.5"
                  fontWeight="700" textAnchor="middle">起火点</text>
          </g>
        )}

        <g transform={`translate(${w + 3.4} 4)`}>
          <path d="M0 3 L0 -1.6 M-1.2 0.2 L0 -1.6 L1.2 0.2" stroke="#0f172a" strokeWidth="0.3" fill="none" />
          <text x="0" y="5.6" fill="#0f172a" fontSize="1.7" textAnchor="middle" fontWeight="700">北</text>
        </g>
        <g stroke="#334155" strokeWidth="0.25">
          <line x1={2} y1={h + 5} x2={12} y2={h + 5} />
          <line x1={2} y1={h + 4.2} x2={2} y2={h + 5.8} />
          <line x1={12} y1={h + 4.2} x2={12} y2={h + 5.8} />
        </g>
        <text x={7} y={h + 3.6} fill="#334155" fontSize="1.3" textAnchor="middle">10 m</text>
      </svg>
    </div>
  )
}