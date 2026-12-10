import type { PlanResult, VenueDetail } from './api'

export interface NodePos {
  id: string
  level: number
  x: number
  y: number
  type: string
}

export const EXIT_PALETTE = ['#34d399', '#60a5fa', '#fbbf24', '#f472b6', '#a78bfa', '#22d3ee']

/** 全楼节点索引：id -> 楼层/坐标（跨层路线按节点自然分段） */
export function buildNodeIndex(venue: VenueDetail | null): Map<string, NodePos> {
  const idx = new Map<string, NodePos>()
  if (!venue) return idx
  for (const f of venue.floors) {
    for (const n of f.nodes) {
      idx.set(n.id, { id: n.id, level: f.level, x: n.x, y: n.y, type: n.type })
    }
  }
  return idx
}

export interface RouteLine {
  area_id: string
  exit_id: string
  people: number
  time_min: number
  color: string
  points: NodePos[]
}

export function exitColorMap(plan: PlanResult | null | undefined): Map<string, string> {
  const map = new Map<string, string>()
  const ids = new Set<string>()
  for (const r of plan?.routes ?? []) ids.add(r.exit_id)
  ;[...ids].sort().forEach((id, i) => map.set(id, EXIT_PALETTE[i % EXIT_PALETTE.length]))
  return map
}

/** 方案 -> 折线集合；路径里的节点按坐标展开，缺节点跳过 */
export function planLines(plan: PlanResult | null | undefined,
                          index: Map<string, NodePos>): RouteLine[] {
  if (!plan) return []
  const colors = exitColorMap(plan)
  const lines: RouteLine[] = []
  for (const r of plan.routes ?? []) {
    const points = (r.path ?? [])
      .map((id) => index.get(id))
      .filter((p): p is NodePos => Boolean(p))
    if (points.length < 2) continue
    lines.push({
      area_id: r.area_id,
      exit_id: r.exit_id,
      people: r.people,
      time_min: r.time_min,
      color: colors.get(r.exit_id) || '#94a3b8',
      points,
    })
  }
  return lines
}

export const AREA_COLORS: Record<string, string> = {
  classroom: '#3b82f6',
  lecture: '#2563eb',
  hall: '#8b5cf6',
  lobby: '#a78bfa',
  meeting: '#c084fc',
  lab: '#f59e0b',
  office: '#14b8a6',
  restroom: '#94a3b8',
  elevator: '#64748b',
  corridor: '#5b7fa6',
  void: '#1e293b',
}
export const areaColor = (t: string) => AREA_COLORS[t] || '#10b981'

export const AREA_LABELS: Record<string, string> = {
  classroom: '教室', lecture: '阶梯教室', hall: '报告厅', lobby: '大厅',
  meeting: '会议室', lab: '实验室', office: '办公室', restroom: '卫生间',
  elevator: '电梯', corridor: '走廊', void: '挑空',
}