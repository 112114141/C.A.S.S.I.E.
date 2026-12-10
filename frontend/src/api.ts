const BASE: string = (import.meta as any).env?.VITE_API_BASE || 'http://localhost:8000'

export interface Health {
  status: string
  version: string
  openjiuwen: string
  openjiuwen_ok: boolean
  llm_ok: boolean
  no_llm: boolean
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
