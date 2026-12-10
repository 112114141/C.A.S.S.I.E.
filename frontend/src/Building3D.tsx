import { useMemo, useRef } from 'react'
import * as THREE from 'three'
import { Canvas, useFrame } from '@react-three/fiber'
import { Html, OrbitControls } from '@react-three/drei'
import type { PlanResult, VFloor, VenueDetail } from './api'
import { areaColor, buildNodeIndex, planLines, type RouteLine } from './geometry'

type ViewMode = 'focus' | 'stack' | '2d'

interface Props {
  venue: VenueDetail | null
  selectedLevel: number
  mode: ViewMode
  plan?: PlanResult | null
  hazard?: { floor?: number; x: number; y: number } | null
}

const BG =
  'radial-gradient(120% 90% at 50% 18%, #17324f 0%, #0e1d33 45%, #080f1b 100%)'

const utilColor = (u?: number) =>
  u === undefined ? '#34d399' : u > 0.9 ? '#fb7185' : u > 0.7 ? '#fbbf24' : '#34d399'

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
            <meshBasicMaterial color={color} transparent opacity={0.12}
                               blending={THREE.AdditiveBlending} depthWrite={false} />
          </mesh>
          <mesh>
            <cylinderGeometry args={[radius, radius, s.len, 8]} />
            <meshStandardMaterial ref={i === 0 ? mat : undefined} color={color}
                                  emissive={color} emissiveIntensity={1.1} toneMapped={false} />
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
        <sphereGeometry args={[0.75, 20, 20]} />
        <meshStandardMaterial color={color} emissive={color} emissiveIntensity={2.2} toneMapped={false} />
      </mesh>
      {[ring1, ring2].map((r, i) => (
        <mesh key={i} ref={r} rotation={[-Math.PI / 2, 0, 0]}>
          <ringGeometry args={[1.1, 1.35, 48]} />
          <meshBasicMaterial color={color} transparent opacity={0.5}
                             blending={THREE.AdditiveBlending} depthWrite={false} side={THREE.DoubleSide} />
        </mesh>
      ))}
      <Html center distanceFactor={34} style={{ pointerEvents: 'none' }}>
        <div className="tag3d tag3d-fire">起火点</div>
      </Html>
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
      <Html center position={[0, 2.4, 0]} distanceFactor={38} style={{ pointerEvents: 'none' }}>
        <div className="tag3d" style={{ borderColor: c, color: c }}>
          {name}{util !== undefined ? ` ${Math.round(util * 100)}%` : ''}
        </div>
      </Html>
    </group>
  )
}

/** 楼梯：竖向井道 + 梯段示意 */
function StairShaft({ x, y, h, withLabels }: { x: number; y: number; h: number; withLabels: boolean }) {
  return (
    <group position={[x, 0, y]}>
      <mesh position={[0, h / 2, 0]}>
        <boxGeometry args={[2.0, h, 2.0]} />
        <meshStandardMaterial color="#f2b53c" transparent opacity={0.16}
                              emissive="#f2b53c" emissiveIntensity={0.28} />
      </mesh>
      <mesh position={[0, h / 2, 0]}>
        <boxGeometry args={[2.02, h, 2.02]} />
        <meshBasicMaterial wireframe color="#f7c948" />
      </mesh>
      {withLabels && (
        <Html center position={[0, 0.6, 0]} distanceFactor={40} style={{ pointerEvents: 'none' }}>
          <div className="tag3d tag3d-stair">楼梯</div>
        </Html>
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
          emissiveIntensity={active ? (isCorridor ? 0.16 : 0.5) : 0.05}
          metalness={0.15}
          roughness={0.45}
          transparent
          opacity={active ? 0.96 : 0.28}
          toneMapped={false}
        />
      </mesh>
      {active && (
        <lineSegments geometry={edge} position={[0, lift + 0.002, 0]}>
          <lineBasicMaterial color="#dbeafe" transparent opacity={0.45} />
        </lineSegments>
      )}
      {active && showLabel && bw > 6.5 && bh > 4.2 && (
        <Html center position={[0, lift + 1.1, 0]} distanceFactor={46} style={{ pointerEvents: 'none' }}>
          <div className="tag3d tag3d-room">{area.name}</div>
        </Html>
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
        <meshStandardMaterial color={active ? '#16324f' : '#0f1e31'} metalness={0.35} roughness={0.55}
                              transparent opacity={active ? 1 : 0.5} />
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
        const radius = Math.max(0.16, Math.min(0.52, l.people / 250))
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

export default function Building3D({ venue, selectedLevel, mode, plan, hazard }: Props) {
  const index = useMemo(() => buildNodeIndex(venue), [venue])
  const lines = useMemo(() => planLines(plan, index), [plan, index])
  const exitUtil = plan?.exit_utilization ?? {}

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
      <Canvas camera={{ position: [70, 55, 90], fov: 45 }} style={{ background: BG }}
              gl={{ alpha: true }}>
        <ambientLight intensity={1.1} />
        <gridHelper args={[120, 40, '#2b527e', '#16253c']} />
        <OrbitControls enableDamping />
      </Canvas>
    )
  }

  return (
    <Canvas
      key={`${mode}-${strict ? selectedLevel : 'all'}`}
      camera={{ position: strict ? [44, 46, 58] : [124, 104, 146], fov: 45 }}
      style={{ background: BG }}
      gl={{ alpha: true, antialias: true }}
      dpr={[1, 1.8]}
    >
      <ambientLight intensity={1.15} />
      <directionalLight position={[70, 130, 60]} intensity={1.35} color="#eaf3ff" />
      <directionalLight position={[-80, 60, -50]} intensity={0.5} color="#7fb4ef" />
      <hemisphereLight args={['#a9c8ff', '#0a1524', 0.75]} />

      {strict ? (
        <>
          <FloorModel floor={activeFloor} y={0} cx={cx} cz={cz} variant="active"
                      lines={lines} exitUtil={exitUtil} hazard={hazard} showLabels />
          {/* 上下层只留极淡幽灵轮廓，提供整栋空间感但不遮挡 */}
          {above.map((f, i) => (
            <FloorModel key={f.level} floor={f} y={6 + i * 5.2} cx={cx} cz={cz} variant="ghost"
                        lines={lines} exitUtil={exitUtil} showLabels={false} />
          ))}
          {below.map((f, i) => (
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
  )
}