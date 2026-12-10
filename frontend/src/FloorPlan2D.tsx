import type { PlanResult, VFloor } from './api'
import { areaColor, type RouteLine } from './geometry'

interface Props {
  floor: VFloor | undefined
  lines: RouteLine[]
  plan: PlanResult | null | undefined
  hazard?: { floor?: number; x: number; y: number } | null
}

export default function FloorPlan2D({ floor, lines, plan, hazard }: Props) {
  if (!floor) {
    return <div className="plan2d-empty">选择楼层后显示平面图</div>
  }
  const w = floor.size_m?.w ?? 62.5
  const h = floor.size_m?.h ?? 34
  const exits = floor.nodes.filter((n) => n.type === 'exit')
  const stairs = floor.nodes.filter((n) => n.type === 'stair')
  const doors = floor.nodes.filter((n) => n.type === 'door')
  const util = plan?.exit_utilization ?? {}
  const floorLines = lines.filter((l) => l.points.some((p) => p.level === floor.level))
  const showHazard = hazard && (hazard.floor === undefined || hazard.floor === floor.level)

  return (
    <div className="plan2d-wrap">
      <svg className="plan2d" viewBox={`-3 -3 ${w + 6} ${h + 6}`} preserveAspectRatio="xMidYMid meet">
        <defs>
          <pattern id="grid" width="5" height="5" patternUnits="userSpaceOnUse">
            <path d="M 5 0 L 0 0 0 5" fill="none" stroke="#16243a" strokeWidth="0.12" />
          </pattern>
        </defs>

        {/* 楼板 */}
        <rect x={0} y={0} width={w} height={h} fill="#0d1728" stroke="#2b4a70" strokeWidth="0.28" />
        <rect x={0} y={0} width={w} height={h} fill="url(#grid)" />

        {/* 房间 */}
        {floor.areas.filter((a) => a.type !== 'void').map((a) => {
          const b = a.box
          if (!b) return null
          const bw = b.x1 - b.x0
          const bh = b.y1 - b.y0
          const label = bw > 7 && bh > 4.2
          return (
            <g key={a.id}>
              <rect
                x={b.x0} y={b.y0} width={bw} height={bh}
                fill={areaColor(a.type)} fillOpacity={a.type === 'corridor' ? 0.10 : 0.22}
                stroke={areaColor(a.type)} strokeOpacity={0.75} strokeWidth="0.2" rx="0.3"
              >
                <title>{`${a.name}（${a.type}）· ${a.people} 人`}</title>
              </rect>
              {label && (
                <text x={(b.x0 + b.x1) / 2} y={(b.y0 + b.y1) / 2}
                      fill="#cfdcef" fontSize="1.15" textAnchor="middle" opacity="0.9">
                  {a.name}
                </text>
              )}
              {label && bh > 6 && (
                <text x={(b.x0 + b.x1) / 2} y={(b.y0 + b.y1) / 2 + 1.7}
                      fill="#8aa4c8" fontSize="0.95" textAnchor="middle">
                  {a.people} 人
                </text>
              )}
            </g>
          )
        })}

        {/* 疏散路线：按出口着色，线宽随人数 */}
        {floorLines.map((l, i) => {
          const pts = l.points.filter((p) => p.level === floor.level)
          if (pts.length < 2) return null
          const d = pts.map((p, k) => `${k === 0 ? 'M' : 'L'} ${p.x} ${p.y}`).join(' ')
          return (
            <g key={`${l.area_id}-${l.exit_id}-${i}`}>
              <path d={d} fill="none" stroke={l.color} strokeOpacity="0.18"
                    strokeWidth={Math.max(1.6, Math.min(3.4, l.people / 22))} strokeLinecap="round" />
              <path d={d} fill="none" stroke={l.color} strokeWidth="0.28"
                    strokeDasharray="0.9 0.7" strokeLinecap="round" />
            </g>
          )
        })}

        {/* 门洞 */}
        {doors.map((n) => (
          <circle key={n.id} cx={n.x} cy={n.y} r="0.32" fill="#cbd5e1" opacity="0.7" />
        ))}

        {/* 楼梯 */}
        {stairs.map((n) => (
          <g key={n.id}>
            <rect x={n.x - 1.2} y={n.y - 1.2} width="2.4" height="2.4" rx="0.25"
                  fill="#0b1220" stroke="#eab308" strokeWidth="0.22" />
            <text x={n.x} y={n.y + 0.42} fill="#eab308" fontSize="1.1" textAnchor="middle">梯</text>
          </g>
        ))}

        {/* 出口 + 利用率 */}
        {exits.map((n) => {
          const u = util[n.id]
          const color = u === undefined ? '#34d399' : u > 0.9 ? '#fb7185' : u > 0.7 ? '#fbbf24' : '#34d399'
          return (
            <g key={n.id}>
              <circle cx={n.x} cy={n.y} r="1.5" fill={color} fillOpacity="0.22" stroke={color} strokeWidth="0.25" />
              <text x={n.x} y={n.y + 0.45} fill={color} fontSize="1.15" textAnchor="middle">出口</text>
              {u !== undefined && (
                <text x={n.x} y={n.y - 2.1} fill={color} fontSize="1.25" textAnchor="middle" fontWeight="600">
                  {(u * 100).toFixed(0)}%
                </text>
              )}
            </g>
          )
        })}

        {/* 起火点 */}
        {showHazard && (
          <g>
            <circle cx={hazard!.x} cy={hazard!.y} r="2.6" fill="#ef4444" fillOpacity="0.18" stroke="#ef4444" strokeWidth="0.25">
              <animate attributeName="stroke-opacity" values="0.9;0.2;0.9" dur="1.6s" repeatCount="indefinite" />
            </circle>
            <circle cx={hazard!.x} cy={hazard!.y} r="0.9" fill="#ef4444" />
            <text x={hazard!.x} y={hazard!.y - 3.4} fill="#fca5a5" fontSize="1.2" textAnchor="middle">起火点</text>
          </g>
        )}

        {/* 指北 */}
        <text x={w - 2} y={3.2} fill="#64748b" fontSize="1.3" textAnchor="end">N ↑</text>
      </svg>
    </div>
  )
}