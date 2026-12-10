import type { PlanResult, VFloor } from './api'
import { areaColor, type RouteLine } from './geometry'

interface Props {
  floor: VFloor | undefined
  lines: RouteLine[]
  plan: PlanResult | null | undefined
  hazard?: { floor?: number; x: number; y: number } | null
}

/** 浅色“蓝图”配色：不再深底叠深块，避免看起来一片黑 */
const PLAN_FILL: Record<string, string> = {
  classroom: '#cfe4fb',
  lecture: '#c2dcfa',
  hall: '#ddd0fb',
  lobby: '#e2d6fc',
  meeting: '#ead3fb',
  lab: '#fde3bd',
  office: '#c7f0e8',
  restroom: '#e3e9f2',
  elevator: '#d7dfea',
  corridor: '#eef3f9',
  door_area: '#fbd7e8',
}
const fillOf = (t: string) => PLAN_FILL[t] || '#dff3e6'
const strokeOf = (t: string) => areaColor(t)

const utilColor = (u?: number) =>
  u === undefined ? '#0f9d76' : u > 0.9 ? '#dc2f45' : u > 0.7 ? '#c47d00' : '#0f9d76'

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
  const rooms = floor.areas.filter((a) => a.type !== 'void' && a.box)

  const stairXs = [...new Set(stairs.map((n) => Math.round(n.x)))]

  return (
    <div className="plan2d-wrap plan2d-light">
      <div className="plan2d-head">
        <b>{floor.name}</b>
        <span className="plan2d-sub">
          {floor.level}F · {floor.size_m.w.toFixed(1)}m × {floor.size_m.h.toFixed(1)}m · {rooms.length} 个房间
        </span>
      </div>

      <svg className="plan2d" viewBox={`-4 -4 ${w + 8} ${h + 9}`} preserveAspectRatio="xMidYMid meet">
        <defs>
          <pattern id="grid2d" width="5" height="5" patternUnits="userSpaceOnUse">
            <path d="M 5 0 L 0 0 0 5" fill="none" stroke="#dbe4ef" strokeWidth="0.1" />
          </pattern>
          <pattern id="stairHatch" width="1.2" height="1.2" patternUnits="userSpaceOnUse"
                   patternTransform="rotate(45)">
            <line x1="0" y1="0" x2="0" y2="1.2" stroke="#b98a1a" strokeWidth="0.16" />
          </pattern>
          <marker id="arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6"
                  orient="auto-start-reverse">
            <path d="M 0 0 L 10 5 L 0 10 z" fill="#334155" />
          </marker>
        </defs>

        {/* 图纸底 */}
        <rect x={-4} y={-4} width={w + 8} height={h + 9} fill="#f7fafd" />
        <rect x={0} y={0} width={w} height={h} fill="#ffffff" stroke="#94a8c0" strokeWidth="0.18" />
        <rect x={0} y={0} width={w} height={h} fill="url(#grid2d)" />

        {/* 房间 */}
        {rooms.map((a) => {
          const b = a.box!
          const bw = b.x1 - b.x0
          const bh = b.y1 - b.y0
          const big = bw > 7 && bh > 4.2
          const corridor = a.type === 'corridor'
          return (
            <g key={a.id}>
              <rect
                x={b.x0} y={b.y0} width={bw} height={bh} rx="0.25"
                fill={fillOf(a.type)}
                stroke={strokeOf(a.type)}
                strokeOpacity={corridor ? 0.35 : 0.7}
                strokeWidth="0.16"
              >
                <title>{`${a.name}（${a.type}）· ${a.people} 人`}</title>
              </rect>
              {big && (
                <>
                  <text x={(b.x0 + b.x1) / 2} y={(b.y0 + b.y1) / 2 - 0.4}
                        fill="#1f2d3d" fontSize="1.25" textAnchor="middle" fontWeight="600">
                    {a.name}
                  </text>
                  <text x={(b.x0 + b.x1) / 2} y={(b.y0 + b.y1) / 2 + 1.35}
                        fill="#64748b" fontSize="0.95" textAnchor="middle">
                    {a.people} 人
                  </text>
                </>
              )}
            </g>
          )
        })}

        {/* 疏散路径：白色描边 + 流动虚线 */}
        {floorLines.map((l, i) => {
          const pts = l.points.filter((p) => p.level === floor.level)
          if (pts.length < 2) return null
          const d = pts.map((p, k) => `${k === 0 ? 'M' : 'L'} ${p.x} ${p.y}`).join(' ')
          const width = Math.max(0.55, Math.min(1.35, l.people / 90))
          return (
            <g key={`${l.area_id}-${l.exit_id}-${i}`}>
              <path d={d} fill="none" stroke="#ffffff" strokeOpacity="0.9" strokeWidth={width + 0.35}
                    strokeLinecap="round" strokeLinejoin="round" />
              <path d={d} fill="none" stroke={l.color} strokeOpacity="0.8" strokeWidth={width}
                    strokeLinecap="round" strokeLinejoin="round" />
              <path className="flow" d={d} fill="none" stroke={l.color} strokeWidth={Math.max(0.22, width * 0.2)}
                    strokeDasharray="0.7 0.55" strokeLinecap="round" />
            </g>
          )
        })}

        {/* 门洞 */}
        {doors.map((n) => (
          <circle key={n.id} cx={n.x} cy={n.y} r="0.3" fill="#7b8ca0" opacity="0.8" />
        ))}

        {/* 楼梯（斜线填充） */}
        {stairXs.map((sx) => {
          const sy = stairs.find((n) => Math.round(n.x) === sx)?.y ?? h / 2
          return (
            <g key={`stair-${sx}`}>
              <rect x={sx - 1.2} y={sy - 1.2} width="2.4" height="2.4" rx="0.2"
                    fill="url(#stairHatch)" stroke="#b98a1a" strokeWidth="0.16" />
              <text x={sx} y={sy + 2.1} fill="#8a6a12" fontSize="0.95" textAnchor="middle">楼梯</text>
            </g>
          )
        })}

        {/* 出口 + 利用率 */}
        {exits.map((n) => {
          const u = util[n.id]
          const color = utilColor(u)
          return (
            <g key={n.id}>
              <circle cx={n.x} cy={n.y} r="1.7" fill="#ffffff" stroke={color} strokeWidth="0.3" />
              <circle cx={n.x} cy={n.y} r="0.9" fill={color} fillOpacity="0.85" />
              <text x={n.x} y={n.y + 3.1} fill={color} fontSize="1.05" textAnchor="middle" fontWeight="700">
                {(n.id || '').replace('exit_', '').replace('main_', '')}
                {u !== undefined ? ` ${Math.round(u * 100)}%` : ''}
              </text>
            </g>
          )
        })}

        {/* 起火点（脉动） */}
        {showHazard && (
          <g>
            <circle className="hazard-pulse" cx={hazard!.x} cy={hazard!.y} r="2.4"
                    fill="#ff5a5f" fillOpacity="0.16" stroke="#dc2f45" strokeWidth="0.24" />
            <circle cx={hazard!.x} cy={hazard!.y} r="0.85" fill="#dc2f45" />
            <text x={hazard!.x} y={hazard!.y - 3.2} fill="#b91c1c" fontSize="1.1"
                  textAnchor="middle" fontWeight="700">起火点</text>
          </g>
        )}

        {/* 比例尺 + 指北 */}
        <g stroke="#334155" strokeWidth="0.18" fill="#334155">
          <line x1={2} y1={h + 4} x2={12} y2={h + 4} />
          <line x1={2} y1={h + 3.4} x2={2} y2={h + 4.6} />
          <line x1={12} y1={h + 3.4} x2={12} y2={h + 4.6} />
          <text x={7} y={h + 3.2} fontSize="0.95" textAnchor="middle" stroke="none">10 m</text>
        </g>
        <text x={w - 1.5} y={4} fill="#334155" fontSize="1.4" textAnchor="end">N ↑</text>
      </svg>
    </div>
  )
}