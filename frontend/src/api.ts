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
