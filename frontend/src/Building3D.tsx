import { useEffect, useMemo, useRef } from 'react'
import * as THREE from 'three'
import { Canvas, useFrame, useThree } from '@react-three/fiber'
import { OrbitControls } from '@react-three/drei'
import type { PlanResult, VFloor, VenueDetail } from './api'
import { buildNodeIndex, planLines, type RouteLine } from './geometry'

type ViewMode = 'focus' | 'stack' | '2d'

interface Props {
  venue: VenueDetail | null
  selectedLevel: number
  mode: ViewMode
  plan?: PlanResult | null
  hazard?: { floor?: number; x: number; y: number } | null
  paused?: boolean
  resetToken?: number
  frame?: { exit_utilization?: Record<string, number>; remaining?: number } | null
  /** 在当前层视图点击选择事故点（回调返回场地坐标，米） */
  onPick?: (x: number, y: number) => void
}

/** 浅色沙盘：不再是深色霓虹，默认像建筑模型一样可读 */
const BG = '#e9eff6'
const CAM = { position: [0, 150, 12] as [number, number, number], zoom: 6, near: -1000, far: 2000 }
const CANVAS_STYLE = { width: '100%', height: '100%', display: 'block', background: BG }
const GL_OPTS = { antialias: true }
const DPR: [number, number] = [1, 1.8]

const ROOM_FILL: Record<string, string> = {
  classroom: '#93c5fd', lecture: '#60a5fa', hall: '#c4b5fd', lobby: '#ddd6fe',
  meeting: '#f0abfc', lab: '#fdba74', office: '#6ee7b7', restroom: '#e2e8f0',
  elevator: '#cbd5e1', corridor: '#f1f5f9', door_area: '#f9a8d4',
}
const fillOf = (t: string) => ROOM_FILL[t] || '#a7f3d0'
const utilColor = (u?: number) =>
  u === undefined ? '#16a34a' : u > 0.9 ? '#dc2626' : u > 0.7 ? '#d97706' : '#16a34a'
const EXIT_CN: Record<string, string> = {
  exit_north: '北门', exit_main_south: '大厅正门', exit_east: '东门', exit_south: '南门',
}

/** 文字标签：canvas 纹理 + sprite（不用 drei Html，避免 DOM 卸载问题） */
function makeLabelTexture(text: string, color: string, bg: string) {
  const fontPx = 52
  const pad = 14
  const font = `600 ${fontPx}px "Microsoft YaHei", "PingFang SC", sans-serif`
  const probe = document.createElement('canvas').getContext('2d')
  let textW = fontPx * 4
  if (probe) { probe.font = font; textW = probe.measureText(text).width }
  const w = Math.ceil(textW) + pad * 2
  const h = fontPx + pad * 2
  const cv = document.createElement('canvas')
  cv.width = w; cv.height = h
  const g = cv.getContext('2d')
  if (g) {
    const r = 14
    g.fillStyle = bg
    g.beginPath()
    g.moveTo(r, 0); g.lineTo(w - r, 0); g.quadraticCurveTo(w, 0, w, r)
    g.lineTo(w, h - r); g.quadraticCurveTo(w, h, w - r, h)
    g.lineTo(r, h); g.quadraticCurveTo(0, h, 0, h - r)
    g.lineTo(0, r); g.quadraticCurveTo(0, 0, r, 0)
    g.closePath(); g.fill()
    g.font = font; g.fillStyle = color
    g.textAlign = 'center'; g.textBaseline = 'middle'
    g.fillText(text, w / 2, h / 2 + 2)
  }
  const tex = new THREE.CanvasTexture(cv)
  tex.anisotropy = 4
  return { tex, aspect: w / h }
}

function Label({ text, color = '#0f172a', bg = 'rgba(255,255,255,.92)', height = 2.0, y = 0 }: {
  text: string; color?: string; bg?: string; height?: number; y?: number
}) {
  const { tex, aspect } = useMemo(() => makeLabelTexture(text, color, bg), [text, color, bg])
  useEffect(() => () => tex.dispose(), [tex])
  return (
    <sprite position={[0, y, 0]} scale={[height * aspect, height, 1]}>
      <spriteMaterial map={tex} transparent depthWrite={false} toneMapped={false} />
    </sprite>
  )
}

/** 显示名：去掉括号里的方位后缀（方位已由图上位置表达），标签保留主体名称 */
function dispName(name: string): string {
  const cut = name.replace(/[（(][^）)]*[）)]/g, '').trim()
  return cut || name
}

const TYPE_CN: Record<string, string> = {
  classroom: '教室', lecture: '阶梯教室', hall: '报告厅', lobby: '门厅', meeting: '会议室',
  lab: '实验室', office: '办公', restroom: '卫生间', elevator: '电梯',
  corridor: '走廊', door_area: '门厅', void: '空区',
}

/** 房间文字直接铺在地面：每个房间都写全名 + 人数 + 类型，俯视即可读，不互相遮挡 */
function makeFloorTextTexture(name: string, people: number, typeCn: string, aspect: number, compact = false) {
  const w = 512
  const h = Math.max(96, Math.min(900, Math.round(w * aspect)))
  const cv = document.createElement('canvas')
  cv.width = w
  cv.height = h
  const g = cv.getContext('2d')
  if (g) {
    g.clearRect(0, 0, w, h)
    g.textAlign = 'center'
    g.textBaseline = 'middle'
    g.lineJoin = 'round'
    const isNum = /^[0-9]+$/.test(name)              // 房间号不拆行（20508 保持一行）
    const per = isNum ? name.length : (name.length <= 4 ? name.length : Math.ceil(name.length / (name.length <= 8 ? 2 : 3)))
    const lines: string[] = []
    for (let i = 0; i < name.length; i += per) lines.push(name.slice(i, i + per))
    const maxLen = Math.max(...lines.map((s) => s.length))
    const rowsW = compact ? lines.length : lines.length + 0.8   // 窄房间省掉人数行，避免文字溢出
    let fs = Math.min((h * (compact ? 0.82 : 0.9)) / (rowsW * 1.3), (w * (compact ? 0.86 : 0.9)) / maxLen, compact ? 104 : 132)
    fs = Math.max(12, fs)
    const lineH = fs * 1.3
    const totalH = lines.length * lineH + (compact ? 0 : lineH * 0.8)
    const top = h / 2 - totalH / 2 + lineH / 2
    lines.forEach((s, i) => {
      g.font = `700 ${Math.round(fs)}px "Microsoft YaHei", "PingFang SC", sans-serif`
      g.strokeStyle = 'rgba(255,255,255,.92)'
      g.lineWidth = fs * 0.2
      g.strokeText(s, w / 2, top + i * lineH)
      g.fillStyle = '#0f172a'
      g.fillText(s, w / 2, top + i * lineH)
    })
    if (!compact) {
      const sub = people > 0 ? `${people} 人 · ${typeCn}` : typeCn
      const fs2 = Math.max(18, fs * 0.6)
      g.font = `600 ${Math.round(fs2)}px "Microsoft YaHei", "PingFang SC", sans-serif`
      g.strokeStyle = 'rgba(255,255,255,.92)'
      g.lineWidth = fs2 * 0.24
      const subY = top + lines.length * lineH
      g.strokeText(sub, w / 2, subY)
      g.fillStyle = '#334155'
      g.fillText(sub, w / 2, subY)
    }
  }
  const tex = new THREE.CanvasTexture(cv)
  tex.anisotropy = 8
  return tex
}

function FloorText({ name, people, typeCn, bw, bh, compact }: {
  name: string; people: number; typeCn: string; bw: number; bh: number; compact?: boolean
}) {
  const tex = useMemo(() => makeFloorTextTexture(name, people, typeCn, bh / bw, !!compact),
    [name, people, typeCn, bw, bh, compact])
  useEffect(() => () => tex.dispose(), [tex])
  return (
    <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.155, 0]}>
      <planeGeometry args={[bw * 0.95, bh * 0.95]} />
      <meshBasicMaterial map={tex} transparent depthWrite={false} toneMapped={false} />
    </mesh>
  )
}

/** 房间墙段去重：相邻房间共墙只画一次，避免 z-fighting */
function useWalls(rooms: VFloor['areas'], w: number, h: number) {
  return useMemo(() => {
    const map = new Map<string, { x: number; z: number; len: number; rot: number }>()
    const add = (x0: number, z0: number, x1: number, z1: number) => {
      const k = [x0, z0, x1, z1].map((v) => v.toFixed(2)).join(',')
      const kr = [x1, z1, x0, z0].map((v) => v.toFixed(2)).join(',')
      if (map.has(k) || map.has(kr)) return
      const len = Math.hypot(x1 - x0, z1 - z0)
      if (len < 0.05) return
      map.set(k, { x: (x0 + x1) / 2, z: (z0 + z1) / 2, len, rot: Math.atan2(z1 - z0, x1 - x0) })
    }
    for (const a of rooms) {
      const b = a.box!
      add(b.x0, b.y0, b.x1, b.y0)
      add(b.x0, b.y1, b.x1, b.y1)
      add(b.x0, b.y0, b.x0, b.y1)
      add(b.x1, b.y0, b.x1, b.y1)
    }
    add(0, 0, w, 0); add(0, h, w, h); add(0, 0, 0, h); add(w, 0, w, h)
    return [...map.values()]
  }, [rooms, w, h])
}

function RoutePipes({ points, color, radius }: {
  points: [number, number, number][]; color: string; radius: number
}) {
  const segs = useMemo(() => {
    const up = new THREE.Vector3(0, 1, 0)
    const out: { pos: [number, number, number]; len: number; quat: THREE.Quaternion }[] = []
    for (let i = 0; i < points.length - 1; i++) {
      const a = new THREE.Vector3(...points[i])
      const b = new THREE.Vector3(...points[i + 1])
      const dir = b.clone().sub(a)
      const len = dir.length()
      if (len < 1e-4) continue
      const mid = a.clone().add(b).multiplyScalar(0.5)
      out.push({ pos: [mid.x, mid.y, mid.z], len, quat: new THREE.Quaternion().setFromUnitVectors(up, dir.normalize()) })
    }
    return out
  }, [points])
  return (
    <group>
      {segs.map((s, i) => (
        <mesh key={i} position={s.pos} quaternion={s.quat}>
          <cylinderGeometry args={[radius, radius, s.len, 8]} />
          <meshStandardMaterial color={color} emissive={color} emissiveIntensity={0.45} roughness={0.4} />
        </mesh>
      ))}
    </group>
  )
}

function HazardMarker({ x, z }: { x: number; z: number }) {
  const ring = useRef<THREE.Mesh>(null)
  useFrame(({ clock }) => {
    const m = ring.current
    if (!m) return
    const p = (clock.elapsedTime * 0.6) % 1
    const s = 1 + p * 3.4
    m.scale.set(s, 1, s)
    ;(m.material as THREE.MeshBasicMaterial).opacity = 0.6 * (1 - p)
  })
  return (
    <group position={[x, 0.4, z]}>
      <mesh position={[0, 0.7, 0]}>
        <sphereGeometry args={[0.8, 16, 16]} />
        <meshStandardMaterial color="#dc2626" emissive="#dc2626" emissiveIntensity={0.9} />
      </mesh>
      <mesh ref={ring} rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.05, 0]}>
        <ringGeometry args={[1.0, 1.25, 40]} />
        <meshBasicMaterial color="#dc2626" transparent opacity={0.6} side={THREE.DoubleSide} depthWrite={false} />
      </mesh>
      <Label text="起火点" color="#b91c1c" height={2.9} y={3.9} />
    </group>
  )
}

function FloorModel({ floor, y, x = 0, cx, cz, active, lines, exitUtil, hazard, frame, onPick }: {
  floor: VFloor
  y: number
  x?: number
  cx: number
  cz: number
  active: boolean
  lines: RouteLine[]
  exitUtil: Record<string, number>
  hazard?: { floor?: number; x: number; y: number } | null
  frame?: { exit_utilization?: Record<string, number>; remaining?: number } | null
  onPick?: (x: number, y: number) => void
}) {
  const w = floor.size_m?.w ?? 62.5
  const h = floor.size_m?.h ?? 34
  const grpRef = useRef<THREE.Group>(null)
  const downRef = useRef<{ x: number; y: number } | null>(null)
  const rooms = floor.areas.filter((a) => a.type !== 'void' && a.box)
  const elevs = rooms.filter((a) => a.type === 'elevator')
  const walls = useWalls(rooms, w, h)
  const onFloor = lines.filter((l) => l.points.some((p) => p.level === floor.level))
  const stairs = floor.nodes.filter((n) => n.type === 'stair')
  const eu = (frame?.exit_utilization ?? exitUtil) as Record<string, number>
  const exits = floor.nodes.filter((n) => n.type === 'exit')
  const stairXs = [...new Set(stairs.map((n) => Math.round(n.x)))]
  const stairY = stairs.length ? stairs[0].y : h / 2
  /** z 取负：北（y 大）在远处，与 2D 的“上北下南”一致 */
  const Z = (v: number) => -(v - cz)

  return (
    <group ref={grpRef} position={[x, y, 0]}>
      {/* 楼板 */}
      <mesh position={[0, -0.15, 0]}>
        <boxGeometry args={[w, 0.3, h]} />
        <meshStandardMaterial color={active ? '#dbe4ee' : '#e8eef6'} roughness={0.9}
                              transparent opacity={active ? 1 : 0.92} />
      </mesh>
      {/* 当前层：四条亮蓝实体边框，整栋缩小视图里也一眼可辨 */}
      {active && (
        <group>
          {([
            [0, -h / 2, w + 0.6, 0.55],
            [0, h / 2, w + 0.6, 0.55],
            [-w / 2, 0, 0.55, h + 0.6],
            [w / 2, 0, 0.55, h + 0.6],
          ] as const).map(([px, pz, lw, lh], i) => (
            <mesh key={i} position={[px, 0.12, pz]}>
              <boxGeometry args={[lw, 0.55, lh]} />
              <meshStandardMaterial color="#2563eb" emissive="#2563eb" emissiveIntensity={0.5} />
            </mesh>
          ))}
        </group>
      )}

      {/* 房间地面色块 + 地面文字（全名 / 人数 / 类型） */}
      {rooms.map((a) => {
        const b = a.box!
        const bw = Math.max(0.6, b.x1 - b.x0)
        const bh = Math.max(0.6, b.y1 - b.y0)
        return (
          <group key={a.id}>
            <mesh position={[(b.x0 + b.x1) / 2 - cx, 0.06, Z((b.y0 + b.y1) / 2)]}>
              <boxGeometry args={[bw, 0.12, bh]} />
              <meshStandardMaterial color={fillOf(a.type)} roughness={0.7}
                                    transparent opacity={active ? 1 : 0.78} />
            </mesh>
            {active && floor.detail_level === 'detailed' && (
              <group position={[(b.x0 + b.x1) / 2 - cx, 0, Z((b.y0 + b.y1) / 2)]}>
                <FloorText name={dispName(a.name)} people={a.people} typeCn={TYPE_CN[a.type] || a.type}
                           bw={bw} bh={bh} compact={bw < 3.4 || bh < 3.4} />
              </group>
            )}
          </group>
        )
      })}

      {/* 电梯封锁：红色覆盖 + 地面叉号 + 标签（禁止乘梯，改走安全楼梯） */}
      {elevs.map((a) => {
        const b = a.box!
        const bw = Math.max(0.6, b.x1 - b.x0)
        const bh = Math.max(0.6, b.y1 - b.y0)
        const px = (b.x0 + b.x1) / 2 - cx
        const pz = Z((b.y0 + b.y1) / 2)
        const diag = Math.hypot(bw, bh) * 0.86
        return (
          <group key={`elev-${a.id}`}>
            <mesh position={[px, 0.17, pz]}>
              <boxGeometry args={[bw, 0.04, bh]} />
              <meshStandardMaterial color="#ef4444" transparent opacity={0.5} />
            </mesh>
            <mesh position={[px, 0.24, pz]} rotation={[0, Math.PI / 4, 0]}>
              <boxGeometry args={[diag, 0.08, 0.16]} />
              <meshStandardMaterial color="#b91c1c" emissive="#b91c1c" emissiveIntensity={0.5} />
            </mesh>
            <mesh position={[px, 0.24, pz]} rotation={[0, -Math.PI / 4, 0]}>
              <boxGeometry args={[diag, 0.08, 0.16]} />
              <meshStandardMaterial color="#b91c1c" emissive="#b91c1c" emissiveIntensity={0.5} />
            </mesh>
            {active && (
              <group position={[px, 0, pz]}>
                <Label text="电梯封锁" color="#b91c1c" bg="rgba(254,226,226,.96)" height={1.7} y={2.4} />
              </group>
            )}
          </group>
        )
      })}

      {/* 墙体：当前层半透明高墙（不挡地面文字），其余层超浅矮墙（叠层降噪） */}
      {walls.map((wl, i) => (
        <mesh key={i} position={[wl.x - cx, active ? 1.0 : 0.25, Z(wl.z)]} rotation={[0, -wl.rot, 0]}>
          <boxGeometry args={[wl.len, active ? 2.4 : 0.5, active ? 0.18 : 0.12]} />
          <meshStandardMaterial color={active ? '#7d92ad' : '#c3cedd'} roughness={0.8}
                                transparent opacity={active ? 0.6 : 0.3} />
        </mesh>
      ))}

      {/* 楼层号标牌：挂在楼板南侧外沿（楼外），叠层时不被上层楼板遮挡，每层都能对上 */}
      <group position={[-w / 2 + 5.2, 0, h / 2 + 1.2]}>
        <Label text={`${floor.level}F${floor.simplified ? ' *' : ''}`} color="#1e3a8a"
               bg="rgba(255,255,255,.96)" height={active ? 2.4 : 4.6} y={active ? 2.9 : 3.4} />
      </group>

      {/* 楼梯 */}
      {stairXs.map((sx) => (
        <group key={`st-${sx}`} position={[sx - cx, 0, Z(stairY)]}>
          <mesh position={[0, 1.0, 0]}>
            <boxGeometry args={[2.4, 2.0, 2.4]} />
            <meshStandardMaterial color="#f59e0b" transparent opacity={active ? 0.75 : 0.3} roughness={0.6} />
          </mesh>
          {active && <Label text="楼梯" color="#92400e" height={1.9} y={3.0} />}
        </group>
      ))}

      {/* 出口：柱在边界，标签向楼外偏移，避开房间标签 */}
      {exits.map((n) => {
        const u = eu[n.id]
        const c = utilColor(u)
        const outX = n.x >= w - 0.01 ? 3.0 : 0
        const outZ = n.y >= h - 0.01 ? -3.4 : n.y <= 0.01 ? 3.4 : 0
        return (
          <group key={n.id}>
            <group position={[n.x - cx, 0, Z(n.y)]}>
              <mesh position={[0, 1.1, 0]}>
                <boxGeometry args={[1.0, 2.2, 1.0]} />
                <meshStandardMaterial color={c} emissive={c} emissiveIntensity={0.35} />
              </mesh>
            </group>
            <group position={[n.x - cx + outX, 0, Z(n.y) + outZ]}>
              <Label text={`${EXIT_CN[n.id] || n.id}${u !== undefined ? ` ${Math.round(u * 100)}%` : ''}`}
                     color={c} height={2.7} y={3.9} />
            </group>
          </group>
        )
      })}

      {/* 疏散路径 */}
      {active && onFloor.map((l, i) => {
        const pts = l.points.filter((p) => p.level === floor.level)
        if (pts.length < 2) return null
        const radius = Math.max(0.18, Math.min(0.42, l.people / 200))
        return (
          <group key={`${l.area_id}-${l.exit_id}-${i}`}>
            <RoutePipes points={pts.map((p) => [p.x - cx, 0.5, Z(p.y)] as [number, number, number])}
                        color={l.color} radius={radius} />
            <FlowDots points={pts.map((p) => [p.x - cx, 0.52, Z(p.y)] as [number, number, number])}
                      color={l.color} people={l.people} />
          </group>
        )
      })}

      {active && hazard && hazard.floor === floor.level && (
        <HazardMarker x={hazard.x - cx} z={Z(hazard.y)} />
      )}

      {/* 点击拾取层：当前层顶部一块不可见平面，点一下=选事故点（拖动旋转不误触，用位移阈值区分） */}
      {active && onPick && (
        <mesh
          position={[0, 0.2, 0]}
          rotation={[-Math.PI / 2, 0, 0]}
          onPointerDown={(e) => {
            downRef.current = { x: e.nativeEvent.clientX, y: e.nativeEvent.clientY }
          }}
          onPointerUp={(e) => {
            const d = downRef.current
            downRef.current = null
            if (!d) return
            if (Math.hypot(e.nativeEvent.clientX - d.x, e.nativeEvent.clientY - d.y) > 6) return
            const g = grpRef.current
            if (!g || !e.point) return
            const local = g.worldToLocal((e.point as THREE.Vector3).clone())
            const vx = local.x + cx
            const vy = cz - local.z
            if (vx < 0 || vx > w || vy < 0 || vy > h) return
            onPick(Math.round(vx * 10) / 10, Math.round(vy * 10) / 10)
          }}
        >
          <planeGeometry args={[w, h]} />
          <meshBasicMaterial transparent opacity={0} depthWrite={false} />
        </mesh>
      )}
    </group>
  )
}

/** 正交相机自动取景：楼体始终占满视口，不用手调 */
/** 沿疏散路线流动的人流点：速度随人数，颜色随路线；用 useFrame 驱动 */
function FlowDots({ points, color, people }: {
  points: [number, number, number][]
  color: string
  people: number
}) {
  const refs = useRef<(THREE.Mesh | null)[]>([])
  const seg = useMemo(() => {
    const lens: number[] = []
    let total = 0
    for (let i = 0; i < points.length - 1; i++) {
      const a = points[i], b = points[i + 1]
      const d = Math.hypot(b[0] - a[0], b[2] - a[2])
      lens.push(d); total += d
    }
    return { lens, total }
  }, [points])
  const speed = 0.25 + Math.min(0.9, people / 300)
  useFrame(({ clock }) => {
    if (!seg.total) return
    const t = clock.getElapsedTime() * speed
    refs.current.forEach((m, k) => {
      if (!m) return
      let dist = ((t + k * 0.33) % 1) * seg.total
      let i = 0
      while (i < seg.lens.length - 1 && dist > seg.lens[i]) { dist -= seg.lens[i]; i++ }
      const a = points[i], b = points[i + 1] ?? a
      const local = seg.lens[i] ? dist / seg.lens[i] : 0
      m.position.set(a[0] + (b[0] - a[0]) * local, a[1], a[2] + (b[2] - a[2]) * local)
    })
  })
  return (
    <>
      {[0, 1, 2].map((k) => (
        <mesh key={k} ref={(el) => { refs.current[k] = el as THREE.Mesh | null }} position={points[0]}>
          <sphereGeometry args={[0.13, 8, 8]} />
          <meshStandardMaterial color={color} emissive={color} emissiveIntensity={0.7} />
        </mesh>
      ))}
    </>
  )
}

function FitView({ mode, floors, w, h, resetToken }: { mode: ViewMode; floors: number; w: number; h: number; resetToken: number }) {
  const camera = useThree((s) => s.camera) as THREE.OrthographicCamera
  const size = useThree((s) => s.size)
  const controls = useThree((s) => s.controls) as any

  useEffect(() => {
    const stack = mode === 'stack'
    const rows = Math.min(floors, 6)                 // 双列后每列最多 6 层
    const targetY = stack ? (rows - 1) * 3.5 : 0
    // focus：收紧到楼体实际投影范围；stack：按双列总宽 + 6 层高度取景，不裁切
    const contentW = stack ? w * 3.0 : w * 1.12
    const contentH = stack ? rows * 7 + h * 1.6 : h * 1.25
    const zoom = Math.max(2, Math.min(size.width / contentW, size.height / contentH))
    // 单层聚焦：近垂直俯视（z=12，遮挡≈0.19m 可忽略），文字横平竖直、内部一览无余；
    // 叠层展开：斜俯视以看清层间分离
    if (stack) camera.position.set(64, targetY + 152, 64)
    else camera.position.set(0, 150, 12)
    camera.zoom = zoom
    camera.near = -1000
    camera.far = 2000
    camera.updateProjectionMatrix()
    if (controls) {
      controls.target.set(0, targetY, 0)
      controls.update()
    }
  }, [camera, size.width, size.height, mode, floors, w, h, controls, resetToken])

  return null
}

export default function Building3D({ venue, selectedLevel, mode, plan, hazard, paused = false, resetToken = 0, frame = null, onPick }: Props) {
  const index = useMemo(() => buildNodeIndex(venue), [venue])
  const lines = useMemo(() => planLines(plan, index), [plan, index])
  const exitUtil = plan?.exit_utilization ?? {}
  const host = useRef<HTMLDivElement>(null)

  // r3f 在隐藏图层里挂载可能量到 0 尺寸 → 画布退回 300x150；挂载/切换时主动重测
  useEffect(() => {
    const kick = () => window.dispatchEvent(new Event('resize'))
    const timers = [60, 240, 800].map((ms) => window.setTimeout(kick, ms))
    let ro: ResizeObserver | null = null
    if (typeof ResizeObserver !== 'undefined' && host.current) {
      ro = new ResizeObserver(kick)
      ro.observe(host.current)
    }
    return () => { timers.forEach((t) => window.clearTimeout(t)); ro?.disconnect() }
  }, [mode, selectedLevel, venue, paused])

  const floors = useMemo(() => [...(venue?.floors ?? [])].sort((a, b) => a.level - b.level), [venue])
  const w = venue?.size_m?.w ?? 62.5
  const h = venue?.size_m?.h ?? 34
  const cx = w / 2
  const cz = h / 2
  const activeFloor = floors.find((f) => f.level === selectedLevel)
  const strict = mode === 'focus'

  if (!venue || !activeFloor) {
    return <div className="scene3d-host" ref={host} style={{ background: BG }} />
  }

  return (
    <div className="scene3d-host" ref={host}>
      <Canvas
        orthographic
        camera={CAM}
        style={CANVAS_STYLE}
        gl={GL_OPTS}
        dpr={DPR}
        frameloop={paused ? 'never' : 'always'}
        onCreated={() => window.setTimeout(() => window.dispatchEvent(new Event('resize')), 50)}
      >
        <ambientLight intensity={0.85} />
        <hemisphereLight args={['#ffffff', '#cbd5e1', 0.6]} />
        <directionalLight position={[60, 120, 80]} intensity={1.1} color="#ffffff" />

        {strict ? (
          <FloorModel floor={activeFloor} y={0} cx={cx} cz={cz} active
                      lines={lines} exitUtil={exitUtil} hazard={hazard} frame={frame} onPick={onPick} />
        ) : (
          // 双列展开：1–6F 左列、7–12F 右列，避免整栋挤成中央窄柱
          floors.map((f, i) => {
            const col = i < 6 ? 0 : 1
            const row = i % 6
            return (
              <FloorModel key={f.level} floor={f} x={(col - 0.5) * w * 1.2} y={row * 7}
                          cx={cx} cz={cz} active={f.level === selectedLevel}
                          lines={lines} exitUtil={exitUtil} hazard={hazard} frame={frame} onPick={onPick} />
            )
          })
        )}

        <FitView mode={mode} floors={floors.length} w={w} h={h} resetToken={resetToken} />
        <OrbitControls makeDefault enableDamping dampingFactor={0.1}
                       minZoom={2} maxZoom={40} minPolarAngle={0.08} maxPolarAngle={Math.PI * 0.30} />
      </Canvas>
    </div>
  )
}