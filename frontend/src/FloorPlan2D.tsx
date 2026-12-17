import { useRef } from 'react'
import type { PlanResult, VFloor } from './api'
import type { RouteLine } from './geometry'

interface Props {
  floor: VFloor | undefined
  lines: RouteLine[]
  plan: PlanResult | null | undefined
  hazard?: { floor?: number; x: number; y: number } | null
  frame?: { exit_utilization?: Record<string, number>; remaining?: number } | null
  /** 在 2D 图上点选事故点：回调返回场地坐标（米） */
  onPick?: (x: number, y: number) => void
  /** 已点选的事故点（仅当属于本层时由上层传入） */
  pick?: { x: number; y: number } | null
}

/** pastel 图纸配色（浅色底 + 深字），同族颜色拉开差距便于区分 */
const FILL: Record<string, string> = {
  classroom: '#dbeafe', lecture: '#bfdbfe', hall: '#ede9fe', lobby: '#ddd6fe',
  meeting: '#fae8ff', lab: '#ffedd5', office: '#d1fae5', restroom: '#ffe4e6',
  elevator: '#e0e7ff', corridor: '#e2e8f0', door_area: '#fce7f3', void: '#f1f5f9',
}
const STROKE: Record<string, string> = {
  classroom: '#3b82f6', lecture: '#2563eb', hall: '#8b5cf6', lobby: '#7c3aed',
  meeting: '#c026d3', lab: '#ea580c', office: '#059669', restroom: '#f43f5e',
  elevator: '#4f46e5', corridor: '#94a3b8', door_area: '#ec4899', void: '#cbd5e1',
}
const TYPE_CN: Record<string, string> = {
  classroom: '教室', lecture: '阶梯教室', hall: '报告厅', lobby: '门厅', meeting: '会议室',
  lab: '实验室', office: '办公', restroom: '卫生间', elevator: '电梯',
  corridor: '走廊', door_area: '门厅', void: '空区',
}
const fillOf = (t: string) => FILL[t] || '#ecfdf5'
const strokeOf = (t: string) => STROKE[t] || '#10b981'

const utilColor = (u?: number) =>
  u === undefined ? '#15803d' : u > 0.9 ? '#dc2626' : u > 0.7 ? '#b45309' : '#15803d'

const EXIT_CN: Record<string, string> = {
  exit_north: '北门', exit_main_south: '大厅正门', exit_east: '东门', exit_south: '南门',
}

/** 显示名：去掉括号里的方位后缀（方位已由图上位置表达），<title> 保留全名 */
function dispName(name: string): string {
  const cut = name.replace(/[（(][^）)]*[）)]/g, '').trim()
  return cut || name
}

function splitLines(name: string, per: number, maxLines: number): string[] {
  const out: string[] = []
  let s = name
  while (s.length > per && out.length < maxLines - 1) {
    out.push(s.slice(0, per))
    s = s.slice(per)
  }
  out.push(s)
  return out
}

/** 宽房间：横排 1–3 行全名 + 人数；返回每行文字与字号 */
function fitLabel(name: string, bw: number, bh: number) {
  const n = Math.max(1, name.length)
  let best = { lines: [name], fs: 0.8 }
  let bestScore = -1
  for (let L = 1; L <= 3; L++) {
    const per = Math.ceil(n / L)
    const lines = splitLines(name, per, L)
    const rows = lines.length + 1
    const fsW = (bw * 0.9) / Math.max(1, per)
    const fsH = (bh * 0.94) / (rows * 1.34)
    const fs = Math.min(fsW, fsH, 2.35)
    if (fs > bestScore) {
      bestScore = fs
      best = { lines, fs }
    }
  }
  const roomy = bw >= 6.2 && bestScore >= 1.5
  return { ...best, fs: Math.max(0.8, best.fs), roomy }
}

export default function FloorPlan2D({ frame, floor, lines, plan, hazard, onPick, pick }: Props) {
  const svgRef = useRef<SVGSVGElement>(null)
  if (!floor) return <div className="plan2d-empty">选择楼层后显示平面图</div>

  const w = floor.size_m?.w ?? 62.5
  const h = floor.size_m?.h ?? 34
  /** 关键：数据 y 向北增大，SVG y 向下增大 → 翻转，保证“上北下南”，与原始疏散图同向 */
  const Y = (v: number) => h - v

  /** 屏幕坐标 → 场地坐标（米）：用 getScreenCTM 处理 viewBox/preserveAspectRatio 的 letterbox，稳健 */
  const handlePick = (e: React.MouseEvent) => {
    if (!onPick) return
    const svg = svgRef.current
    if (!svg) return
    const ctm = svg.getScreenCTM()
    if (!ctm) return
    const pt = svg.createSVGPoint()
    pt.x = e.clientX
    pt.y = e.clientY
    const p = pt.matrixTransform(ctm.inverse())
    const vx = p.x
    const vy = h - p.y
    if (vx < 0 || vx > w || vy < 0 || vy > h) return
    onPick(Math.round(vx * 10) / 10, Math.round(vy * 10) / 10)
  }

  const rooms = floor.areas.filter((a) => a.type !== 'void' && a.box)
  const voids = floor.areas.filter((a) => a.type === 'void' && a.box)
  const exits = floor.nodes.filter((n) => n.type === 'exit')
  const stairs = floor.nodes.filter((n) => n.type === 'stair')
  const doors = floor.nodes.filter((n) => n.type === 'door')
  const stairXs = [...new Set(stairs.map((n) => Math.round(n.x)))]
  const util = (frame?.exit_utilization ?? plan?.exit_utilization ?? {}) as Record<string, number>
  const floorLines = lines.filter((l) => l.points.some((p) => p.level === floor.level))
  const showHazard = hazard && (hazard.floor === undefined || hazard.floor === floor.level)
  const people = rooms.reduce((s, a) => s + (a.people || 0), 0)
  /** 5F 以上无图纸（同构/简化层）：不标注房间名，避免把推测内容当事实展示 */
  const detailed = floor.detail_level === 'detailed'

  // 宽房间在图内直接写名；窄房间（放不下）改成“编号 + 图注表”，保证名字完整不截断
  const laid = rooms.map((a) => {
    const b = a.box!
    const bw = Math.max(0.6, b.x1 - b.x0)
    const bh = Math.max(0.6, b.y1 - b.y0)
    const label = dispName(a.name)
    const fit = fitLabel(label, bw, bh)
    return { a, b, bw, bh, label, fit, keyed: !fit.roomy }
  })
  const keyRows = laid.filter((r) => r.keyed)
  const keyIndex = new Map(keyRows.map((r, i) => [r.a.id, i + 1]))
  /** 电梯：全部楼层统一渲染“封锁”标记（电梯已停用，禁行，改走安全楼梯） */
  const elevRooms = laid.filter((r) => r.a.type === 'elevator')

  const legend: { label: string; fill?: string; stroke?: string; kind: string }[] = [
    ...[...new Set(rooms.map((a) => a.type))]
      .filter((t) => TYPE_CN[t] && t !== 'elevator')
      .map((t) => ({ label: TYPE_CN[t], fill: fillOf(t), stroke: strokeOf(t), kind: 'room' })),
    { label: '楼梯', kind: 'stair' },
    { label: '安全出口', kind: 'exit' },
    { label: '玻璃门厅', kind: 'glass' },
    { label: '电梯（已封锁）', kind: 'elev' },
  ]

  const M = 15
  const BELOW = 15
  const vb = `${-M} ${-M} ${w + M * 2} ${h + M + BELOW}`
  const keyCols = keyRows.length > 4 ? 3 : 2
  const keyPerCol = Math.max(1, Math.ceil(keyRows.length / keyCols))

  return (
    <div className="plan2d-wrap plan2d-light">
      <div className="plan2d-head">
        <b>{floor.name} 疏散平面图</b>
        <span className="plan2d-sub">
          {w.toFixed(1)}m × {h.toFixed(1)}m · {rooms.length} 个房间 · 约 {people} 人 · {exits.length} 个出口 · 上北下南（与原始疏散图同向）
          {' · 电梯已封锁（禁行）'}
          {onPick && ' · 点击图中即选事故点并自动决策'}
          {!detailed && ' · 该层无图纸（按 4F 同构/房间清单推定），房间名不标注'}
        </span>
      </div>

      <svg ref={svgRef} className="plan2d" viewBox={vb} preserveAspectRatio="xMidYMid meet">
        <defs>
          <pattern id="stairHatch" width="1.1" height="1.1" patternUnits="userSpaceOnUse"
                   patternTransform="rotate(45)">
            <line x1="0" y1="0" x2="0" y2="1.1" stroke="#b45309" strokeWidth="0.18" />
          </pattern>
          <pattern id="elevHatch" width="0.9" height="0.9" patternUnits="userSpaceOnUse"
                   patternTransform="rotate(45)">
            <rect width="0.9" height="0.9" fill="#fee2e2" />
            <line x1="0" y1="0" x2="0" y2="0.9" stroke="#ef4444" strokeWidth="0.22" />
          </pattern>
          {floorLines.map((l, i) => (
            <marker key={i} id={`arr-${i}`} viewBox="0 0 10 10" refX="7" refY="5"
                    markerWidth="5" markerHeight="5" orient="auto-start-reverse">
              <path d="M 0 0 L 10 5 L 0 10 z" fill={l.color} />
            </marker>
          ))}
        </defs>

        <rect x={-M} y={-M} width={w + M * 2} height={h + M + BELOW} fill="#fbfdff" />
        <rect x={0} y={0} width={w} height={h} fill="#ffffff" stroke="#334155" strokeWidth="0.4" />

        {/* 空区（中庭 / 天井） */}
        {voids.map((a) => {
          const b = a.box!
          return (
            <rect key={a.id} x={b.x0} y={Y(b.y1)} width={b.x1 - b.x0} height={b.y1 - b.y0}
                  fill="#f1f5f9" stroke="#cbd5e1" strokeWidth="0.18" strokeDasharray="1.2 0.8">
              <title>空区（中庭/天井）</title>
            </rect>
          )
        })}

        {/* 房间底板 */}
        {laid.map((r) => (
          <rect key={`box-${r.a.id}`} x={r.b.x0} y={Y(r.b.y1)} width={r.bw} height={r.bh}
                fill={fillOf(r.a.type)} stroke={strokeOf(r.a.type)}
                strokeOpacity={r.a.type === 'corridor' ? 0.5 : 0.85}
                strokeWidth={r.a.type === 'corridor' ? 0.18 : 0.26}>
            <title>{`${r.a.name}（${TYPE_CN[r.a.type] || r.a.type}）· ${r.a.people} 人`}</title>
          </rect>
        ))}

        {/* 宽房间：完整名称 + 人数（仅 1–4F 精建层标注；5F+ 无图纸不标） */}
        {detailed && laid.filter((r) => !r.keyed).map((r) => {
          const cx = (r.b.x0 + r.b.x1) / 2
          const cy = Y((r.b.y0 + r.b.y1) / 2)
          const { lines: nameLines, fs } = r.fit
          const lineH = fs * 1.26
          const top = cy - ((nameLines.length) * lineH) / 2
          return (
            <g key={`lbl-${r.a.id}`}>
              {nameLines.map((s, k) => (
                <text key={k} x={cx} y={top + k * lineH} fill="#0f172a"
                      fontSize={fs} fontWeight={600} textAnchor="middle"
                      style={{ paintOrder: 'stroke', stroke: '#ffffff', strokeWidth: fs * 0.14, strokeOpacity: 0.8 }}>
                  {s}
                </text>
              ))}
              <text x={cx} y={top + nameLines.length * lineH} fill="#334155"
                    fontSize={Math.max(0.75, fs * 0.78)} textAnchor="middle"
                    style={{ paintOrder: 'stroke', stroke: '#ffffff', strokeWidth: Math.max(0.1, fs * 0.1), strokeOpacity: 0.8 }}>
                {r.a.people > 0 ? `${r.a.people} 人` : TYPE_CN[r.a.type] || ''}
              </text>
            </g>
          )
        })}

        {/* 窄房间：编号徽标（名字在左上图注表里完整列出；仅精建层） */}
        {detailed && keyRows.map((r) => {
          const cx = (r.b.x0 + r.b.x1) / 2
          const cy = Y((r.b.y0 + r.b.y1) / 2)
          const rad = Math.min(1.15, Math.min(r.bw, r.bh) * 0.22)
          const stroke = strokeOf(r.a.type)
          return (
            <g key={`key-${r.a.id}`}>
              <circle cx={cx} cy={cy - rad * 0.6} r={rad} fill="#ffffff" stroke={stroke} strokeWidth={rad * 0.22} />
              <text x={cx} y={cy - rad * 0.6 + rad * 0.42} fill={stroke} fontSize={rad * 1.15}
                    fontWeight="700" textAnchor="middle">{keyIndex.get(r.a.id)}</text>

            </g>
          )
        })}

        {/* 电梯封锁：红色斜纹 + 叉号 + “电梯封锁”，提示禁止乘梯、改走安全楼梯 */}
        {elevRooms.map((r) => {
          const b = r.b
          const x0 = b.x0
          const yTop = Y(b.y1)
          const ww = r.bw
          const hh = r.bh
          const cx = x0 + ww / 2
          const cy = yTop + hh / 2
          const s = Math.min(ww, hh) * 0.34
          return (
            <g key={`elev-${r.a.id}`}>
              <rect x={x0} y={yTop} width={ww} height={hh} fill="url(#elevHatch)"
                    stroke="#dc2626" strokeWidth="0.26" strokeDasharray="0.7 0.45" />
              <line x1={cx - s} y1={cy - s} x2={cx + s} y2={cy + s}
                    stroke="#b91c1c" strokeWidth="0.3" strokeLinecap="round" />
              <line x1={cx - s} y1={cy + s} x2={cx + s} y2={cy - s}
                    stroke="#b91c1c" strokeWidth="0.3" strokeLinecap="round" />
              <text x={cx} y={yTop - 0.5} fill="#b91c1c" fontSize="0.95" fontWeight="700"
                    textAnchor="middle"
                    style={{ paintOrder: 'stroke', stroke: '#ffffff', strokeWidth: 0.22 }}>电梯封锁</text>
              <title>{`${r.a.name} · 电梯已封锁，禁止乘坐，请走安全楼梯`}</title>
            </g>
          )
        })}

        {/* 疏散路线 */}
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
                    strokeDasharray="1.4 0.9" strokeLinecap="round" markerEnd={`url(#arr-${i})`}
                    className="flow-line" style={{ animationDelay: `${(i % 5) * -0.2}s` }} />
            </g>
          )
        })}

        {/* 门（连通口） */}
        {doors.map((n) => (
          <rect key={n.id} x={n.x - 0.75} y={Y(n.y) - 0.5} width="1.5" height="1.0"
                fill="#ffffff" stroke="#0ea5e9" strokeWidth="0.14" strokeOpacity="0.75" rx="0.12" />
        ))}

        {/* 楼梯：小徽标 + 方块内文字，不压房间名 */}
        {stairXs.map((sx) => {
          const sy = stairs.find((n) => Math.round(n.x) === sx)?.y ?? h / 2
          return (
            <g key={`stair-${sx}`}>
              <rect x={sx - 1.25} y={Y(sy) - 1.25} width="2.5" height="2.5"
                    fill="url(#stairHatch)" stroke="#b45309" strokeWidth="0.24" />
              <rect x={sx - 1.25} y={Y(sy) - 1.25} width="2.5" height="2.5"
                    fill="#fffbeb" fillOpacity="0.7" stroke="none" />
              <text x={sx} y={Y(sy) + 0.42} fill="#92400e" fontSize="1.05" fontWeight="700"
                    textAnchor="middle">楼梯</text>
            </g>
          )
        })}

        {/* 出口：名称 + 利用率 + 额定容量 */}
        {exits.map((n) => {
          const u = util[n.id]
          const color = utilColor(u)
          const name = EXIT_CN[n.id] || n.id
          const onNorth = n.y >= h - 0.01
          const onSouth = n.y <= 0.01
          const onEast = n.x >= w - 0.01
          const lx = onEast ? n.x + 1.8 : n.x
          const ly = onNorth ? Y(n.y) - 3.8 : onSouth ? Y(n.y) + 4.9 : Y(n.y) + 0.6
          return (
            <g key={n.id}>
              <rect x={n.x - 1.8} y={Y(n.y) - 0.8} width="3.6" height="1.6"
                    fill="#ffffff" stroke={color} strokeWidth="0.4" rx="0.35" />
              <circle cx={n.x} cy={Y(n.y)} r="0.7" fill={color} />
              <text x={lx} y={ly} fill={color} fontSize="1.75" fontWeight="700"
                    textAnchor={onEast ? 'start' : 'middle'}
                    style={{ paintOrder: 'stroke', stroke: '#ffffff', strokeWidth: 0.24 }}>
                {name}{u !== undefined ? ` ${Math.round(u * 100)}%` : ''}
              </text>
              <text x={lx} y={ly + 1.95} fill="#475569" fontSize="1.2"
                    textAnchor={onEast ? 'start' : 'middle'}
                    style={{ paintOrder: 'stroke', stroke: '#ffffff', strokeWidth: 0.2 }}>
                额定 {n.capacity_per_min ?? '—'} 人/分
              </text>
            </g>
          )
        })}

        {/* 起火点 */}
        {showHazard && (
          <g>
            <circle cx={hazard!.x} cy={Y(hazard!.y)} r="2.6" fill="#ef4444" fillOpacity="0.14"
                    stroke="#dc2626" strokeWidth="0.3" className="hazard-pulse" />
            <circle cx={hazard!.x} cy={Y(hazard!.y)} r="0.85" fill="#dc2626" />
            <text x={hazard!.x} y={Y(hazard!.y) - 3.7} fill="#b91c1c" fontSize="1.55"
                  fontWeight="700" textAnchor="middle"
                  style={{ paintOrder: 'stroke', stroke: '#ffffff', strokeWidth: 0.24 }}>起火点</text>
          </g>
        )}

        {/* 已点选的事故点（蓝色，等待运行前预览） */}
        {pick && (
          <g>
            <circle cx={pick.x} cy={Y(pick.y)} r="2.4" fill="#2563eb" fillOpacity="0.16"
                    stroke="#2563eb" strokeWidth="0.3" className="hazard-pulse" />
            <circle cx={pick.x} cy={Y(pick.y)} r="0.9" fill="#2563eb" />
            <text x={pick.x} y={Y(pick.y) - 3.4} fill="#1d4ed8" fontSize="1.55" fontWeight="700"
                  textAnchor="middle"
                  style={{ paintOrder: 'stroke', stroke: '#ffffff', strokeWidth: 0.24 }}>事故点</text>
          </g>
        )}

        {/* 指北针：右上角楼外 */}
        <g transform={`translate(${w + 5.6} 2.6)`}>
          <circle r="2.9" fill="#ffffff" stroke="#94a3b8" strokeWidth="0.22" />
          <path d="M0 3.6 L0 -2.4 M-1.4 0.1 L0 -2.4 L1.4 0.1" stroke="#0f172a" strokeWidth="0.32" fill="none" />
          <text x="0" y="6.4" fill="#0f172a" fontSize="1.8" textAnchor="middle" fontWeight="700">北</text>
        </g>

        {/* 房间图注表（窄房间编号 → 完整名称 / 人数 / 类型），两列排在楼层上方；仅精建层 */}
        {detailed && keyRows.length > 0 && (
          <g transform={`translate(${-M + 0.6} ${-M + 0.6})`}>
            <text x="0" y="1.2" fill="#0f172a" fontSize="1.45" fontWeight="700">
              房间编号对照（窄房间在图内以编号标注）
            </text>
            {keyRows.map((r, i) => {
              const col = Math.floor(i / keyPerCol)
              const row = i % keyPerCol
              const x = col * 25
              const y = 4.6 + row * 3.35
              const stroke = strokeOf(r.a.type)
              return (
                <g key={`row-${r.a.id}`} transform={`translate(${x} ${y})`}>
                  <circle cx="1.0" cy="1.0" r="1.0" fill="#ffffff" stroke={stroke} strokeWidth="0.22" />
                  <text x="1.0" y="1.45" fill={stroke} fontSize="1.15" fontWeight="700" textAnchor="middle">{i + 1}</text>
                  <text x="2.6" y="1.05" fill="#0f172a" fontSize="1.28">{dispName(r.a.name)}</text>
                  <text x="2.6" y="2.6" fill="#475569" fontSize="1.08">
                    {r.a.people} 人 · {TYPE_CN[r.a.type] || r.a.type}
                  </text>
                </g>
              )
            })}
          </g>
        )}

        {/* 图例（底部楼外两行） */}
        <g transform={`translate(21 ${h + 8.2})`}>
          {legend.map((it, i) => {
            const col = i % 5
            const row = Math.floor(i / 5)
            return (
              <g key={it.label} transform={`translate(${col * 6.2} ${row * 3.4})`}>
                {it.kind === 'room' && (
                  <rect x="0" y="0" width="1.8" height="1.35" rx="0.18"
                        fill={it.fill} stroke={it.stroke} strokeWidth="0.22" />
                )}
                {it.kind === 'stair' && (
                  <rect x="0" y="0" width="1.8" height="1.35" fill="url(#stairHatch)"
                        stroke="#b45309" strokeWidth="0.22" />
                )}
                {it.kind === 'exit' && (
                  <circle cx="0.9" cy="0.68" r="0.62" fill="#15803d" />
                )}
                {it.kind === 'glass' && (
                  <rect x="0" y="0" width="1.8" height="1.35" rx="0.18"
                        fill="#fce7f3" stroke="#ec4899" strokeWidth="0.22" strokeDasharray="0.5 0.35" />
                )}
                {it.kind === 'elev' && (
                  <rect x="0" y="0" width="1.8" height="1.35" rx="0.18"
                        fill="url(#elevHatch)" stroke="#dc2626" strokeWidth="0.22" strokeDasharray="0.5 0.35" />
                )}
                <text x="2.5" y="1.1" fill="#334155" fontSize="1.15">{it.label}</text>
              </g>
            )
          })}
        </g>

        {/* 比例尺 */}
        <g stroke="#334155" strokeWidth="0.25">
          <line x1={2} y1={h + 9.6} x2={12} y2={h + 9.6} />
          <line x1={2} y1={h + 8.8} x2={2} y2={h + 10.4} />
          <line x1={12} y1={h + 8.8} x2={12} y2={h + 10.4} />
        </g>
        <text x={7} y={h + 8.2} fill="#334155" fontSize="1.3" textAnchor="middle">10 m</text>

        {/* 点选层：透明覆盖，点击建筑内任意位置选择事故点（最上层，捕获点击） */}
        {onPick && (
          <rect x={0} y={0} width={w} height={h} fill="transparent"
                style={{ cursor: 'crosshair', pointerEvents: 'all' }} onClick={handlePick}>
            <title>点击此处选择事故点</title>
          </rect>
        )}
      </svg>
    </div>
  )
}
