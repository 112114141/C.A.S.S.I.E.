import { useEffect, useMemo, useRef } from 'react'
import * as THREE from 'three'
import { Canvas, useFrame } from '@react-three/fiber'
import { OrbitControls } from '@react-three/drei'
import type { PlanResult, VFloor, VenueDetail } from './api'
import { areaColor, buildNodeIndex, planLines, type RouteLine } from './geometry'

type ViewMode = 'focus' | 'stack' | '2d'

interface Props {
  venue: VenueDetail | null
  selectedLevel: number
  mode: ViewMode
  plan?: PlanResult | null
  hazard?: { floor?: number; x: number; y: number } | null
  paused?: boolean
}

const BG =
  'radial-gradient(120% 90% at 50% 15%, #1d4468 0%, #143050 45%, #0c1c30 100%)'

const utilColor = (u?: number) =>
  u === undefined ? '#34d399' : u > 0.9 ? '#fb7185' : u > 0.7 ? '#fbbf24' : '#34d399'

/** 用 canvas 画一张带圆角底的中文标签纹理（不依赖 DOM 叠加层，避免 drei Html 卸载报错） */
function makeLabelTexture(text: string, color: string, bg: string) {
  const fontPx = 56
  const pad = 16
  const probe = document.createElement('canvas').getContext('2d')
  const font = `600 ${fontPx}px "Microsoft YaHei", "PingFang SC", sans-serif`
  let textW = fontPx * 4
  if (probe) {
    probe.font = font
    textW = probe.measureText(text).width
  }
  const w = Math.ceil(textW) + pad * 2
  const h = fontPx + pad * 2
  const cv = document.createElement('canvas')
  cv.width = w
  cv.height = h
  const g = cv.getContext('2d')
  if (g) {
    const r = Math.min(18, h / 2)
    g.fillStyle = bg
    g.beginPath()
    g.moveTo(r, 0)
    g.lineTo(w - r, 0)
    g.quadraticCurveTo(w, 0, w, r)
    g.lineTo(w, h - r)
    g.quadraticCurveTo(w, h, w - r, h)
    g.lineTo(r, h)
    g.quadraticCurveTo(0, h, 0, h - r)
    g.lineTo(0, r)
    g.quadraticCurveTo(0, 0, r, 0)
    g.closePath()
    g.fill()
    g.font = font
    g.fillStyle = color
    g.textAlign = 'center'
    g.textBaseline = 'middle'
    g.fillText(text, w / 2, h / 2 + 2)
  }
  const tex = new THREE.CanvasTexture(cv)
  tex.anisotropy = 4
  return { tex, aspect: w / h }
}

/** 场景内精灵标签（始终朝向相机） */
function Label({ text, color = '#e6f0ff', bg = 'rgba(9,18,32,.72)', height = 1.4, y = 0 }: {
  text: string
  color?: string
  bg?: string
  height?: number
  y?: number
}) {
  const { tex, aspect } = useMemo(() => makeLabelTexture(text, color, bg), [text, color, bg])
  useEffect(() => () => tex.dispose(), [tex])
  return (
    <sprite position={[0, y, 0]} scale={[height * aspect, height, 1]}>
      <spriteMaterial map={tex} transparent depthWrite={false} toneMapped={false} />
    </sprite>
  )
}

/** 房间填充稍微提亮，避免整屏偏黑 */
const ROOM_FILL: Record<string, string> = {
  classroom: '#3f8fe0',
  lecture: '#4a9bf0',
  hall: '#9b6ef3',
  lobby: '#b18ef7',
  meeting: '#c98df0',
  lab: '#f0a63c',
  office: '#28b8a8',
  restroom: '#9fb0c6',
  elevator: '#7c8ba3',
  corridor: '#6f93b8',
  door_area: '#f472b6',
}
const fillOf = (t: string) => ROOM_FILL[t] || areaColor(t)

/** 楼板轮廓线（比实体面更轻，不会糊住下层） */
function SlabOutline({ w, h, color, opacity }: { w: number; h: number; color: string; opacity: number }) {
  const geo = useMemo(() => new THREE.EdgesGeometry(new THREE.BoxGeometry(w, 0.16, h)), [w, h])
  return (
    <lineSegments geometry={geo}>
      <lineBasicMaterial color={color} transparent opacity={opacity} />
    </lineSegments>
  )
}

/** 疏散路径：发光管 + 外层光晕，并按呼吸节奏闪动 */
function RoutePipes({ points, color, radius, animate = true }: {
  points: [number, number, number][]
  color: string
  radius: number
  animate?: boolean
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
      const quat = new THREE.Quaternion().setFromUnitVectors(up, dir.normalize())
      out.push({ pos: [mid.x, mid.y, mid.z], len, quat })
    }
    return out
  }, [points])

  const mat = useRef<THREE.MeshStandardMaterial>(null)
  useFrame(({ clock }) => {
    if (!animate || !mat.current) return
    mat.current.emissiveIntensity = 0.9 + Math.sin(clock.elapsedTime * 3) * 0.45
  })

  return (
    <group>
      {segs.map((s, i) => (
        <group key={i} position={s.pos} quaternion={s.quat}>
          {/* 光晕：加法混合的半透明外套，让路径在暗底上“亮”起来 */}
          <mesh>
            <cylinderGeometry args={[radius * 1.9, radius * 1.9, s.len, 8, 1, true]} />
            <meshBasicMaterial color={color} transparent opacity={0.2}
                               blending={THREE.AdditiveBlending} depthWrite={false} />
          </mesh>
          <mesh>
            <cylinderGeometry args={[radius, radius, s.len, 8]} />
            <meshStandardMaterial ref={i === 0 ? mat : undefined} color={color}
                                  emissive={color} emissiveIntensity={1.7} toneMapped={false} />
          </mesh>
        </group>
      ))}
    </group>
  )
}

/** 起火点：核心 + 向外扩散的波纹环（对应大屏常见的扩散波特效） */
function HazardMarker({ x, y, color = '#ff5a5f' }: { x: number; y: number; color?: string }) {
  const ring1 = useRef<THREE.Mesh>(null)
  const ring2 = useRef<THREE.Mesh>(null)
  useFrame(({ clock }) => {
    const t = clock.elapsedTime
    const wave = (mesh: THREE.Mesh | null, offset: number) => {
      if (!mesh) return
      const p = ((t * 0.55 + offset) % 1)
      const s = 1 + p * 4.2
      mesh.scale.set(s, 1, s)
      const m = mesh.material as THREE.MeshBasicMaterial
      m.opacity = 0.55 * (1 - p)
    }
    wave(ring1.current, 0)
    wave(ring2.current, 0.5)
  })

  return (
    <group position={[x, 0.9, y]}>
      <mesh position={[0, -0.55, 0]}>
        <sphereGeometry args={[1.05, 20, 20]} />
        <meshStandardMaterial color={color} emissive={color} emissiveIntensity={2.4} toneMapped={false} />
      </mesh>
      {[ring1, ring2].map((r, i) => (
        <mesh key={i} ref={r} rotation={[-Math.PI / 2, 0, 0]}>
          <ringGeometry args={[1.5, 1.9, 48]} />
          <meshBasicMaterial color={color} transparent opacity={0.5}
                             blending={THREE.AdditiveBlending} depthWrite={false} side={THREE.DoubleSide} />
        </mesh>
      ))}
      <Label text="起火点" color="#fee2e2" bg="rgba(127,29,29,.95)" height={3.2} y={3.6} />
    </group>
  )
}

/** 出口：发光方柱 + 利用率标签 */
function ExitPylon({ x, y, util, name }: { x: number; y: number; util?: number; name: string }) {
  const c = utilColor(util)
  return (
    <group position={[x, 0, y]}>
      <mesh position={[0, 0.9, 0]}>
        <cylinderGeometry args={[0.42, 0.62, 1.8, 10]} />
        <meshStandardMaterial color={c} emissive={c} emissiveIntensity={1.6} toneMapped={false} />
      </mesh>
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.06, 0]}>
        <ringGeometry args={[0.9, 1.5, 32]} />
        <meshBasicMaterial color={c} transparent opacity={0.3}
                           blending={THREE.AdditiveBlending} depthWrite={false} side={THREE.DoubleSide} />
      </mesh>
      <Label text={`${name}${util !== undefined ? ` ${Math.round(util * 100)}%` : ''}`}
             color={c} bg="rgba(6,20,34,.94)" height={3.2} y={3.9} />
    </group>
  )
}

/** 楼梯：竖向井道 + 梯段示意 */
function StairShaft({ x, y, h, withLabels }: { x: number; y: number; h: number; withLabels: boolean }) {
  return (
    <group position={[x, 0, y]}>
      <mesh position={[0, h / 2, 0]}>
        <boxGeometry args={[2.0, h, 2.0]} />
        <meshStandardMaterial color="#c9962e" transparent opacity={0.2}
                              emissive="#e0a72e" emissiveIntensity={0.5} />
      </mesh>
      {withLabels && (
        <Label text="楼梯" color="#fde68a" bg="rgba(120,84,8,.9)" height={2.1} y={2.4} />
      )}
    </group>
  )
}

/** 房间块：几何体与轮廓线都做 memo，避免来回切楼层时反复创建 GPU 资源 */
function RoomBlock({ area, active, cx, cz, showLabel }: {
  area: VFloor['areas'][number]
  active: boolean
  cx: number
  cz: number
  showLabel: boolean
}) {
  const b = area.box!
  const bw = Math.max(0.8, b.x1 - b.x0)
  const bh = Math.max(0.8, b.y1 - b.y0)
  const isCorridor = area.type === 'corridor'
  const lift = isCorridor ? 0.05 : 0.5
  const color = fillOf(area.type)
  const edge = useMemo(
    () => new THREE.EdgesGeometry(new THREE.BoxGeometry(bw, 0.02, bh)),
    [bw, bh],
  )

  return (
    <group position={[(b.x0 + b.x1) / 2 - cx, 0, (b.y0 + b.y1) / 2 - cz]}>
      <mesh position={[0, lift / 2, 0]}>
        <boxGeometry args={[bw, lift, bh]} />
        <meshStandardMaterial
          color={color}
          emissive={color}
          emissiveIntensity={active ? (isCorridor ? 0.4 : 0.9) : 0.12}
          metalness={0.1}
          roughness={0.42}
          transparent
          opacity={active ? 1 : 0.32}
          toneMapped={false}
        />
      </mesh>
      {active && (
        <lineSegments geometry={edge} position={[0, lift + 0.002, 0]}>
          <lineBasicMaterial color="#dbeafe" transparent opacity={0.45} />
        </lineSegments>
      )}
      {active && showLabel && bw > 8 && bh > 5.5 && (
        <Label text={area.name} color="#eef6ff" bg="rgba(9,18,32,.78)" height={2.6} y={lift + 1.7} />
      )}
    </group>
  )
}

function FloorModel({
  floor, y, cx, cz, variant, lines, exitUtil, hazard, showLabels,
}: {
  floor: VFloor
  y: number
  cx: number
  cz: number
  variant: 'active' | 'ghost'
  lines: RouteLine[]
  exitUtil: Record<string, number>
  hazard?: { floor?: number; x: number; y: number } | null
  showLabels: boolean
}) {
  const w = floor.size_m?.w ?? 62.5
  const h = floor.size_m?.h ?? 34
  const active = variant === 'active'
  const rooms = floor.areas.filter((a) => a.type !== 'void' && a.box)
  const onFloor = lines.filter((l) => l.points.some((p) => p.level === floor.level))
  const showHazard = hazard && hazard.floor === floor.level
  const stairs = floor.nodes.filter((n) => n.type === 'stair')
  const exits = floor.nodes.filter((n) => n.type === 'exit')
  // 同层两条走廊各有一组楼梯节点，按 x 去重后画井道
  const stairXs = [...new Set(stairs.map((n) => Math.round(n.x)))]
  const stairYs = stairs.length ? stairs[0].y : h / 2

  return (
    <group position={[0, y, 0]}>
      {/* 楼板：深色玻璃 + 亮轮廓 */}
      <mesh position={[0, -0.09, 0]}>
        <boxGeometry args={[w, 0.18, h]} />
        <meshStandardMaterial color={active ? '#1e4368' : '#16304e'} metalness={0.3} roughness={0.5}
                              transparent opacity={active ? 1 : 0.55} />
      </mesh>
      <SlabOutline w={w} h={h} color={active ? '#7fb4ef' : '#39597c'} opacity={active ? 0.95 : 0.35} />

      {/* 房间块 */}
      {rooms.map((a) => (
        <RoomBlock key={a.id} area={a} active={active} cx={cx} cz={cz} showLabel={showLabels} />
      ))}

      {/* 楼梯井 */}
      {stairXs.map((sx) => (
        <StairShaft key={`${floor.level}-${sx}`} x={sx - cx} y={stairYs - cz}
                    h={active ? 3.2 : 2.4} withLabels={active} />
      ))}

      {/* 出口 */}
      {exits.map((n) => (
        <ExitPylon key={n.id} x={n.x - cx} y={n.y - cz} util={exitUtil[n.id]}
                   name={(n.id || '').replace('exit_', '').replace('main_', '')} />
      ))}

      {/* 疏散路径（本层分段） */}
      {active && onFloor.map((l, i) => {
        const pts = l.points.filter((p) => p.level === floor.level)
        if (pts.length < 2) return null
        const radius = Math.max(0.34, Math.min(0.95, l.people / 110))
        return (
          <RoutePipes
            key={`${l.area_id}-${l.exit_id}-${i}`}
            points={pts.map((p) => [p.x - cx, 0.78, p.y - cz] as [number, number, number])}
            color={l.color}
            radius={radius}
          />
        )
      })}

      {showHazard && hazard && <HazardMarker x={hazard.x - cx} y={hazard.y - cz} />}
    </group>
  )
}

export default function Building3D({ venue, selectedLevel, mode, plan, hazard, paused = false }: Props) {
  const index = useMemo(() => buildNodeIndex(venue), [venue])
  const lines = useMemo(() => planLines(plan, index), [plan, index])
  const exitUtil = plan?.exit_utilization ?? {}
  const host = useRef<HTMLDivElement>(null)

  // 关键：Canvas 常挂载/切视图时 r3f 可能量到 0 尺寸，回落到 300x150 默认画布（表现为“黑屏”）。
  // 这里挂载后与容器尺寸变化时主动踢一次 resize，强制重新测量。
  useEffect(() => {
    const kick = () => window.dispatchEvent(new Event('resize'))
    const timers = [60, 240, 800].map((ms) => window.setTimeout(kick, ms))
    let ro: ResizeObserver | null = null
    if (typeof ResizeObserver !== 'undefined' && host.current) {
      ro = new ResizeObserver(() => kick())
      ro.observe(host.current)
    }
    return () => {
      timers.forEach((t) => window.clearTimeout(t))
      ro?.disconnect()
    }
  }, [mode, selectedLevel, venue, paused])

  const floors = useMemo(
    () => [...(venue?.floors ?? [])].sort((x, y) => x.level - y.level),
    [venue],
  )
  const cx = (venue?.size_m?.w ?? 62.5) / 2
  const cz = (venue?.size_m?.h ?? 34) / 2

  const activeFloor = floors.find((f) => f.level === selectedLevel)
  const above = floors.filter((f) => f.level > selectedLevel)
  const below = floors.filter((f) => f.level < selectedLevel)
  const strict = mode === 'focus'

  if (!venue || !activeFloor) {
    return (
      <div className="scene3d-host" ref={host}>
        <Canvas camera={{ position: [70, 55, 90], fov: 45 }}
                style={{ width: '100%', height: '100%', display: 'block', background: BG }}
                gl={{ alpha: true }}>
          <ambientLight intensity={1.1} />
          <gridHelper args={[120, 40, '#2b527e', '#16253c']} />
          <OrbitControls enableDamping />
        </Canvas>
      </div>
    )
  }

  return (
    <div className="scene3d-host" ref={host}>
    <Canvas
      key={`${mode}-${strict ? selectedLevel : 'all'}`}
      camera={{ position: strict ? [21, 25, 28] : [78, 68, 92], fov: 40 }}
      style={{ width: '100%', height: '100%', display: 'block', background: BG }}
      gl={{ alpha: true, antialias: true }}
      dpr={[1, 1.8]}
      frameloop={paused ? 'never' : 'always'}
      onCreated={() => {
        window.setTimeout(() => window.dispatchEvent(new Event('resize')), 50)
      }}
    >
      <ambientLight intensity={1.5} />
      <directionalLight position={[70, 130, 60]} intensity={1.5} color="#eaf3ff" />
      <directionalLight position={[-80, 60, -50]} intensity={0.65} color="#7fb4ef" />
      <hemisphereLight args={['#bcd6ff', '#12263c', 1.0]} />
      <pointLight position={[0, 42, 0]} intensity={0.8} color="#dbeafe" distance={180} />

      {strict ? (
        <>
          <FloorModel floor={activeFloor} y={0} cx={cx} cz={cz} variant="active"
                      lines={lines} exitUtil={exitUtil} hazard={hazard} showLabels />
          {/* 上下层只留极淡幽灵轮廓（最近 2 层），提供整栋空间感但不遮挡 */}
          {above.slice(0, 2).map((f, i) => (
            <FloorModel key={f.level} floor={f} y={6 + i * 5.2} cx={cx} cz={cz} variant="ghost"
                        lines={lines} exitUtil={exitUtil} showLabels={false} />
          ))}
          {below.slice(-2).map((f, i) => (
            <FloorModel key={f.level} floor={f} y={-6 - i * 5.2} cx={cx} cz={cz} variant="ghost"
                        lines={lines} exitUtil={exitUtil} showLabels={false} />
          ))}
          <gridHelper args={[Math.max(cx, cz) * 2 + 40, 34, '#2f5d8c', '#142438']} position={[0, -0.25, 0]} />
        </>
      ) : (
        <>
          {floors.map((f, i) => (
            <FloorModel key={f.level} floor={f} y={i * 5.4} cx={cx} cz={cz}
                        variant={f.level === selectedLevel ? 'active' : 'ghost'}
                        lines={lines} exitUtil={exitUtil} hazard={hazard}
                        showLabels={f.level === selectedLevel} />
          ))}
          <gridHelper args={[Math.max(cx, cz) * 2 + 40, 34, '#2f5d8c', '#142438']} position={[0, -0.3, 0]} />
        </>
      )}

      <OrbitControls
        enableDamping
        dampingFactor={0.08}
        target={strict ? [0, 0, 0] : [0, (floors.length - 1) * 2.7, 0]}
        maxPolarAngle={Math.PI / 2.02}
        minDistance={strict ? 22 : 60}
        maxDistance={strict ? 160 : 380}
      />
    </Canvas>
    </div>
  )
}