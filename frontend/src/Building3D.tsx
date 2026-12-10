import { useMemo } from 'react'
import * as THREE from 'three'
import { Canvas } from '@react-three/fiber'
import { OrbitControls } from '@react-three/drei'
import type { PlanResult, VFloor, VenueDetail } from './api'
import { areaColor, buildNodeIndex, planLines, type RouteLine } from './geometry'

type ViewMode = 'focus' | 'stack'

interface Props {
  venue: VenueDetail | null
  selectedLevel: number
  mode: ViewMode
  plan?: PlanResult | null
  hazard?: { floor?: number; x: number; y: number } | null
}

const utilColor = (u?: number) =>
  u === undefined ? '#34d399' : u > 0.9 ? '#fb7185' : u > 0.7 ? '#fbbf24' : '#34d399'

/** 墙体只用线条轮廓，不做大块半透明面，避免上层“糊住”下层 */
function Walls({ w, h, wallH, color, opacity }: {
  w: number; h: number; wallH: number; color: string; opacity: number
}) {
  const geo = useMemo(() => new THREE.EdgesGeometry(new THREE.BoxGeometry(w, wallH, h)), [w, h, wallH])
  return (
    <lineSegments geometry={geo} position={[0, wallH / 2, 0]}>
      <lineBasicMaterial color={color} transparent opacity={opacity} />
    </lineSegments>
  )
}

/** 疏散路线用圆柱段绘制：宽度可控，且不依赖 Line2 扩展 */
function RoutePipes({ points, color, radius }: {
  points: [number, number, number][]
  color: string
  radius: number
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

  return (
    <group>
      {segs.map((s, i) => (
        <mesh key={i} position={s.pos} quaternion={s.quat}>
          <cylinderGeometry args={[radius, radius, s.len, 6]} />
          <meshStandardMaterial color={color} emissive={color} emissiveIntensity={0.55} />
        </mesh>
      ))}
    </group>
  )
}

function FloorModel({
  floor, y, cx, cz, active, lines, exitUtil, hazard,
}: {
  floor: VFloor
  y: number
  cx: number
  cz: number
  active: boolean
  lines: RouteLine[]
  exitUtil: Record<string, number>
  hazard?: { floor?: number; x: number; y: number } | null
}) {
  const w = floor.size_m?.w ?? 62.5
  const h = floor.size_m?.h ?? 34
  const wallH = Math.min(floor.wall_height_m ?? 3.75, 4)
  const rooms = floor.areas.filter((a) => a.type !== 'void' && a.box)
  const onFloor = lines.filter((l) => l.points.some((p) => p.level === floor.level))
  const showHazard = hazard && hazard.floor === floor.level

  return (
    <group position={[0, y, 0]}>
      {/* 楼板 */}
      <mesh position={[0, -0.06, 0]}>
        <boxGeometry args={[w, 0.12, h]} />
        <meshStandardMaterial color={active ? '#1b3554' : '#122033'} transparent opacity={active ? 1 : 0.4} />
      </mesh>
      <Walls w={w} h={h} wallH={wallH} color={active ? '#4c7fb8' : '#2b4a70'} opacity={active ? 0.5 : 0.1} />

      {/* 房间低矮楼块：俯视即可看清平面布置 */}
      {active && rooms.map((a) => {
        const b = a.box!
        const bw = Math.max(0.8, b.x1 - b.x0)
        const bh = Math.max(0.8, b.y1 - b.y0)
        const isCorridor = a.type === 'corridor'
        const lift = isCorridor ? 0.06 : 0.34
        return (
          <mesh key={a.id} position={[(b.x0 + b.x1) / 2 - cx, lift / 2, (b.y0 + b.y1) / 2 - cz]}>
            <boxGeometry args={[bw, lift, bh]} />
            <meshStandardMaterial
              color={areaColor(a.type)}
              transparent
              opacity={isCorridor ? 0.22 : 0.9}
              roughness={0.65}
            />
          </mesh>
        )
      })}

      {/* 楼梯 / 出口 */}
      {floor.nodes.filter((n) => n.type === 'stair').map((n) => (
        <mesh key={n.id} position={[n.x - cx, 0.45, n.y - cz]}>
          <boxGeometry args={[1.8, 0.9, 1.8]} />
          <meshStandardMaterial color="#eab308" transparent opacity={0.85} />
        </mesh>
      ))}
      {floor.nodes.filter((n) => n.type === 'exit').map((n) => {
        const u = exitUtil[n.id]
        return (
          <mesh key={n.id} position={[n.x - cx, 1.0, n.y - cz]}>
            <cylinderGeometry args={[0.9, 0.9, 2.0, 14]} />
            <meshStandardMaterial color={utilColor(u)} emissive={utilColor(u)} emissiveIntensity={0.5} />
          </mesh>
        )
      })}

      {/* 路线（本层分段，圆柱半径随人数） */}
      {active && onFloor.map((l, i) => {
        const pts = l.points.filter((p) => p.level === floor.level)
        if (pts.length < 2) return null
        const radius = Math.max(0.14, Math.min(0.5, l.people / 260))
        return (
          <RoutePipes
            key={`${l.area_id}-${l.exit_id}-${i}`}
            points={pts.map((p) => [p.x - cx, 0.62, p.y - cz] as [number, number, number])}
            color={l.color}
            radius={radius}
          />
        )
      })}

      {showHazard && hazard && (
        <mesh position={[hazard.x - cx, 0.5, hazard.y - cz]}>
          <cylinderGeometry args={[0.9, 0.9, 1.0, 18, 1, true]} />
          <meshStandardMaterial color="#ef4444" transparent opacity={0.4} side={THREE.DoubleSide} />
        </mesh>
      )}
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
      <Canvas camera={{ position: [70, 55, 90], fov: 45 }} style={{ background: '#0b1220' }}>
        <ambientLight intensity={0.7} />
        <gridHelper args={[120, 40, '#1f3a5f', '#12233c']} />
        <OrbitControls enableDamping />
      </Canvas>
    )
  }

  return (
    <Canvas
      key={`${mode}-${strict ? selectedLevel : 'all'}`}
      camera={{ position: strict ? [46, 52, 62] : [118, 96, 138], fov: 45 }}
      style={{ background: '#0b1220' }}
    >
      <ambientLight intensity={0.8} />
      <directionalLight position={[60, 120, 40]} intensity={0.85} />
      <hemisphereLight args={['#88aaff', '#0b1220', 0.35]} />

      {strict ? (
        <>
          <FloorModel floor={activeFloor} y={0} cx={cx} cz={cz} active
                      lines={lines} exitUtil={exitUtil} hazard={hazard} />
          {/* 其余楼层只留极淡轮廓，提供整栋空间感但不遮挡本层 */}
          {above.map((f, i) => (
            <FloorModel key={f.level} floor={f} y={6 + i * 5.4} cx={cx} cz={cz}
                        active={false} lines={lines} exitUtil={exitUtil} />
          ))}
          {below.map((f, i) => (
            <FloorModel key={f.level} floor={f} y={-6 - i * 5.4} cx={cx} cz={cz}
                        active={false} lines={lines} exitUtil={exitUtil} />
          ))}
          <gridHelper args={[Math.max(cx, cz) * 2 + 30, 30, '#1f3a5f', '#12233c']} position={[0, -0.2, 0]} />
        </>
      ) : (
        <>
          {floors.map((f, i) => (
            <FloorModel key={f.level} floor={f} y={i * 5.6} cx={cx} cz={cz}
                        active={f.level === selectedLevel} lines={lines}
                        exitUtil={exitUtil} hazard={hazard} />
          ))}
          <gridHelper args={[Math.max(cx, cz) * 2 + 30, 30, '#1f3a5f', '#12233c']} position={[0, -0.3, 0]} />
        </>
      )}

      <OrbitControls
        enableDamping
        target={strict ? [0, 0, 0] : [0, (floors.length - 1) * 2.4, 0]}
        maxPolarAngle={Math.PI / 2.05}
        minDistance={strict ? 18 : 40}
        maxDistance={strict ? 150 : 340}
      />
    </Canvas>
  )
}