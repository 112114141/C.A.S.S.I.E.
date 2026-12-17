// 默认走同源相对路径（后端单端口托管 dist，容器/任意 host:port 都可用，不产生跨源）。
// dev 模式由 vite proxy 转发 /api → 127.0.0.1:8000；需要指向外部后端时设 VITE_API_BASE。
const BASE: string = ((import.meta as any).env?.VITE_API_BASE || '').replace(/\/+$/, '')

export interface Health {
  status: string
  version: string
  openjiuwen: string
  openjiuwen_ok: boolean
  llm_ok: boolean
  no_llm: boolean
  engine?: {
    setting?: string
    last?: string | null
    mode?: string | null
    degraded?: boolean
    tool_calls?: number
    model_calls?: number
    error?: string | null
  }
  agents?: number
  tools?: number
}

export interface Venue {
  id: string
  name: string
  floors: number
  levels: number[]
}

export interface VNode {
  id: string
  x: number
  y: number
  type: string
  to_level?: number | null
  capacity_per_min?: number | null
}
export interface VEdge {
  from: string
  to: string
  length_m: number
  width_m?: number
  capacity?: number
  cross_floor?: boolean
}
export interface VArea {
  id: string
  name: string
  type: string
  people: number
  anchor: { x: number; y: number }
  box?: { x0: number; y0: number; x1: number; y1: number }
}
export interface VFloor {
  level: number
  name: string
  height_m: number
  size_m: { w: number; h: number }
  wall_height_m: number
  detail_level?: 'detailed' | 'same_as_4f' | 'simplified' | string
  detail_note?: string
  fire_load_kg?: number
  simplified?: boolean
  nodes: VNode[]
  edges: VEdge[]
  areas: VArea[]
}
export interface VenueDetail {
  id: string
  name: string
  size_m: { w: number; h: number }
  floors: VFloor[]
}

export interface ThreatRes {
  radius: number
  affected_nodes: string[]
  exposed_people: number
  severity_level: string
}

export async function getConfig() {
  const r = await fetch(`${BASE}/api/config`)
  if (!r.ok) throw new Error(`config ${r.status}`)
  return r.json()
}

export async function saveConfig(req: {
  api_base?: string; api_key?: string; model_name?: string; no_llm?: boolean; engine?: string
}) {
  const r = await fetch(`${BASE}/api/config`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(req),
  })
  if (!r.ok) throw new Error(`config save ${r.status}`)
  return r.json()
}

export async function runRealtime(req: {
  hazard?: { floor: number; x: number; y: number; type?: string; severity?: number; development_speed?: number } | null
  crowd_scale?: number
  floors?: number[]
  duration_min?: number
  step_s?: number
}) {
  const r = await fetch(`${BASE}/api/algo/realtime`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(req),
  })
  if (!r.ok) throw new Error(`realtime ${r.status}`)
  return r.json()
}

export async function getHealth(): Promise<Health> {
  const r = await fetch(`${BASE}/api/health`)
  if (!r.ok) throw new Error(`health ${r.status}`)
  return r.json()
}

export async function getVenues(): Promise<Venue[]> {
  const r = await fetch(`${BASE}/api/demo/venues`)
  if (!r.ok) throw new Error(`venues ${r.status}`)
  return r.json()
}

export async function getVenueDetail(id = 'venue_school'): Promise<VenueDetail> {
  const r = await fetch(`${BASE}/api/demo/venue/${id}`)
  if (!r.ok) throw new Error(`venue ${r.status}`)
  return r.json()
}

export async function computeThreat(req: {
  floor: number
  x: number
  y: number
  severity: number
  development_speed: number
  type?: string
}): Promise<ThreatRes> {
  const r = await fetch(`${BASE}/api/algo/threat`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(req),
  })
  if (!r.ok) throw new Error(`threat ${r.status}`)
  return r.json()
}

// ---------- Day4/5 事件链路 ----------

export interface TraceStep {
  step: number
  agent: string
  action: string
  tool?: string | null
  thought?: string
  observation?: any
  ts: string
  component?: string
  state?: string
}

export interface PlanRoute {
  area_id: string
  exit_id: string
  path: string[]
  time_min: number
  cost?: number
  people: number
}

export interface PlanResult {
  routes: PlanRoute[]
  exit_utilization: Record<string, number>
  est_total_time_min: number
  max_utilization: number
  assigned_people?: Record<string, number>
}

export interface EventRisk {
  level: 'low' | 'medium' | 'high' | string
  score: number
  confidence_pct: number
  nearest_exit_m?: number
  rules: string[]
}

export interface EventDetail {
  event_id: string
  state: string
  created_at: string
  input: {
    venue_id?: string
    type?: string
    floor?: number
    location?: { x: number; y: number }
    severity?: number
    crowd_scale?: number
    development_speed?: number
    floors?: number[]
    hazard_room?: string
  }
  steps?: number
  threat?: { radius: number; affected: number; exposed: number }
  plans?: { main: PlanResult; alt1: PlanResult; alt2: PlanResult; initial_max_utilization: number }
  risk?: EventRisk
  broadcast?: { text: string; channels: string[]; ts: string }
  decision?: { explain: string; plan_id: string }
  agent_messages?: { ts?: string; from: string; to: string; topic?: string; content: string }[]
  realtime?: { summary?: any; frames?: any[]; reassignments?: any[] }
  engine?: {
    engine?: string
    mode?: string
    tool_calls?: number
    model_calls?: number
    filled_steps?: number
    degraded?: boolean
    error?: string | null
  }
  audit?: { ts: string; action: string; operator: string; plan_id?: string; reason?: string }[]
}

export interface Example {
  name: string
  floor: number
  type: string
  location: { x: number; y: number }
  severity: number
  crowd_scale: number
  development_speed: number
  floors: number[]
}

export interface SmhStatus {
  state: 'standby' | 'awake' | 'emergency' | 'recovering' | string
  since: string
  active_events: number
  awaiting_confirm: number
}

export async function getExamples(): Promise<{ low_risk: Example; high_risk: Example }> {
  const r = await fetch(`${BASE}/api/demo/examples`)
  if (!r.ok) throw new Error(`examples ${r.status}`)
  return r.json()
}

export async function createEvent(ex: Example, venueId = 'venue_school'):
  Promise<{ event_id: string; state: string; sse: string }> {
  const body = {
    venue_id: venueId, type: ex.type, floor: ex.floor,
    x: ex.location.x, y: ex.location.y,
    severity: ex.severity, crowd_scale: ex.crowd_scale,
    development_speed: ex.development_speed, floors: ex.floors,
  }
  const r = await fetch(`${BASE}/api/events`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  if (!r.ok) throw new Error(`createEvent ${r.status}`)
  return r.json()
}

export async function getEvent(id: string): Promise<EventDetail> {
  const r = await fetch(`${BASE}/api/events/${id}`)
  if (!r.ok) throw new Error(`event ${r.status}`)
  return r.json()
}

export async function confirmEvent(id: string, req: {
  action: 'approve' | 'choose_alt' | 'reject'
  operator: string
  plan_id?: string
  reason?: string
}): Promise<{ accepted: boolean; action: string; operator: string }> {
  const r = await fetch(`${BASE}/api/events/${id}/confirm`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(req),
  })
  if (!r.ok) {
    const detail = await r.text()
    throw new Error(`confirm ${r.status}: ${detail}`)
  }
  return r.json()
}

export async function getStatus(): Promise<SmhStatus> {
  const r = await fetch(`${BASE}/api/status`)
  if (!r.ok) throw new Error(`status ${r.status}`)
  return r.json()
}

export async function getHistory(limit = 5): Promise<any[]> {
  const r = await fetch(`${BASE}/api/history?limit=${limit}`)
  if (!r.ok) throw new Error(`history ${r.status}`)
  return r.json()
}

/** 打开 SSE；返回关闭函数。done 事件会带上终态 state。 */
export function openEventStream(
  id: string,
  onStep: (s: TraceStep) => void,
  onDone: (finalState: string) => void,
  onError?: (e: any) => void,
): () => void {
  const es = new EventSource(`${BASE}/api/events/${id}/stream`)
  es.onmessage = (ev) => {
    try {
      const data = JSON.parse(ev.data) as TraceStep
      if (data.action === 'done') {
        es.close()
        onDone(data.state || 'done')
      } else {
        onStep(data)
      }
    } catch (e) {
      onError?.(e)
    }
  }
  es.onerror = (e) => onError?.(e)
  return () => es.close()
}

// ---------- Day6 演练自演进 ----------

export interface DrillRoundRow {
  round: number
  crowd_scale: number
  max_utilization: number
  top_exit?: string | null
  top_exit_name: string
  top_utilization: number
  est_total_time_min: number
  over_warn: boolean
  over_red: boolean
}

export interface DrillEvolution {
  round: number
  exit: string
  exit_name: string
  trigger: string
  action: string
  before: number
  trial_after: number
  kept: boolean
  reason: string
}

export interface DrillResult {
  venue_id: string
  hazard_room: string
  floor: number
  type: string
  threshold: { warn: number; red: number }
  rounds: DrillRoundRow[]
  evolution: DrillEvolution[]
  after: { round: number; crowd_scale: number; max_utilization: number; est_total_time_min: number; top_exit_name: string }[]
  params: { capacity_factor: Record<string, number>; split_weight: Record<string, number> }
  compare: {
    before_max: number
    after_max: number
    before_avg: number
    after_avg: number
    max_drop_pct: number
    avg_drop_pct: number
    improved: boolean
    evolved_exits: string[]
  }
  note: string
}

export async function runDrill(req: {
  rounds?: number
  floor: number
  x: number
  y: number
  type?: string
  severity?: number
  crowd_scale?: number
  development_speed?: number
  floors?: number[]
}): Promise<DrillResult> {
  const r = await fetch(`${BASE}/api/drills`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ venue_id: 'venue_school', rounds: 3, ...req }),
  })
  if (!r.ok) {
    const detail = await r.text()
    throw new Error(`drill ${r.status}: ${detail}`)
  }
  return r.json()
}
