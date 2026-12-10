import { useMemo } from 'react'
import { Canvas } from '@react-three/fiber'
import { OrbitControls } from '@react-three/drei'
import type { VFloor, VenueDetail } from './api'

const AREA_COLORS: Record<string, string> = {
  classroom: '#3b82f6',
  lecture: '#2563eb',
  hall: '#7c3aed',
  lobby: '#8b5cf6',
  meeting: '#a855f7',
  lab: '#f59e0b',
  office: '#14b8a6',
  restroom: '#94a3b8',
  elevator: '#64748b',
  corridor: '#475569',
}
const areaColor = (t: string) => AREA_COLORS[t] || '#10b981'

function FloorGroup({
  floor,
  baseY,
  cx,
  cz,
  selected,
}: {
  floor: VFloor
  baseY: number
  cx: number
  cz: number
  selected: boolean
}) {
  const w = floor.size_m?.w ?? 62
  const h = floor.size_m?.h ?? 34
  const wallH = floor.wall_height_m ?? 3
  const opacity = selected ? 1 : 0.16

  return (
    <group>
      {/* 楼板 */}
      <mesh position={[0, baseY - 0.08, 0]}>
        <boxGeometry args={[w, 0.15, h]} />
        <meshStandardMaterial
          color={selected ? '#1f3a5f' : '#132033'}
          transparent
          opacity={selected ? 1 : 0.5}
        />
      </mesh>
      {/* 墙体轮廓（线框） */}
      <mesh position={[0, baseY + wallH / 2, 0]}>
        <boxGeometry args={[w, wallH, h]} />
        <meshStandardMaterial color="#2b6cb0" wireframe transparent opacity={opacity} />
      </mesh>
      {/* 房间块：按图纸矩形（box）渲染，无 box 时退回锚点方块 */}
      {floor.areas
        .filter((a) => a.type !== 'void')
        .map((a) => {
          const b = a.box
          const px = b ? (b.x0 + b.x1) / 2 : a.anchor.x
          const pz = b ? (b.y0 + b.y1) / 2 : a.anchor.y
          const sx = b ? Math.max(0.8, b.x1 - b.x0) : 6
          const sz = b ? Math.max(0.8, b.y1 - b.y0) : 6
          const hh = a.type === 'elevator' ? wallH * 0.5 : wallH * 0.72
          return (
            <mesh key={a.id} position={[px - cx, baseY + hh / 2, pz - cz]}>
              <boxGeometry args={[sx, hh, sz]} />
              <meshStandardMaterial color={areaColor(a.type)} transparent opacity={opacity * 0.92} />
            </mesh>
          )
        })}
      {/* 节点：出口=绿色块，楼梯=黄色球，其余=灰色球 */}
      {floor.nodes
        .filter((n) => n.type !== 'door')
        .map((n) => {
          const isExit = n.type === 'exit'
          const isStair = n.type === 'stair'
          return (
            <mesh key={n.id} position={[n.x - cx, baseY + 0.35, n.y - cz]}>
              {isExit ? <boxGeometry args={[2, wallH, 2]} /> : <sphereGeometry args={[0.6, 12, 12]} />}
              <meshStandardMaterial
                color={isExit ? '#22c55e' : isStair ? '#eab308' : '#94a3b8'}
                transparent
                opacity={opacity}
                emissive={isExit ? '#22c55e' : '#000000'}
                emissiveIntensity={selected ? 0.6 : 0.1}
              />
            </mesh>
          )
        })}
    </group>
  )
}

export default function Building3D({
  venue,
  selectedLevel,
}: {
  venue: VenueDetail | null
  selectedLevel: number
}) {
  const layout = useMemo(() => {
    if (!venue) return { groups: [] as { f: VFloor; baseY: number }[], totalH: 0, cx: 31, cz: 17 }
    const floors = [...venue.floors].sort((a, b) => a.level - b.level)
    const totalH = floors.reduce((s, f) => s + (f.height_m || 3.75), 0)
    let acc = 0
    const groups = floors.map((f) => {
      const baseY = acc - totalH / 2
      acc += f.height_m || 3.75
      return { f, baseY }
    })
    return {
      groups,
      totalH,
      cx: (venue.size_m?.w ?? 62) / 2,
      cz: (venue.size_m?.h ?? 34) / 2,
    }
  }, [venue])

  if (!venue) {
    return (
      <Canvas camera={{ position: [10, 10, 14], fov: 50 }} style={{ background: '#0b1220' }}>
        <ambientLight intensity={0.6} />
        <directionalLight position={[10, 20, 10]} intensity={0.8} />
        <mesh position={[0, 1.5, 0]}>
          <boxGeometry args={[8, 3, 6]} />
          <meshStandardMaterial color="#2b6cb0" wireframe />
        </mesh>
        <gridHelper args={[40, 40, '#1f3a5f', '#12233c']} />
        <OrbitControls enableDamping />
      </Canvas>
    )
  }

  return (
    <Canvas camera={{ position: [95, 65, 115], fov: 45 }} style={{ background: '#0b1220' }}>
      <ambientLight intensity={0.7} />
      <directionalLight position={[60, 120, 40]} intensity={0.9} />
      <hemisphereLight args={['#88aaff', '#0b1220', 0.4]} />
      {layout.groups.map(({ f, baseY }) => (
        <FloorGroup
          key={f.level}
          floor={f}
          baseY={baseY}
          cx={layout.cx}
          cz={layout.cz}
          selected={f.level === selectedLevel}
        />
      ))}
      <gridHelper
        args={[Math.max(layout.cx, layout.cz) * 2 + 40, 40, '#1f3a5f', '#12233c']}
        position={[0, -layout.totalH / 2 - 0.2, 0]}
      />
      <OrbitControls target={[0, 0, 0]} enableDamping />
    </Canvas>
  )
}