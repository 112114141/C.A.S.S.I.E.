import { useRef } from 'react'
import { Canvas, useFrame } from '@react-three/fiber'
import { OrbitControls } from '@react-three/drei'
import type { Mesh } from 'three'

/** Day1 冒烟：一个旋转线框体，确认 R3F + drei 可用。真正的整栋立体建模在 Day4 实现。 */
function SpinBox() {
  const ref = useRef<Mesh>(null!)
  useFrame((_, dt) => {
    if (ref.current) ref.current.rotation.y += dt * 0.4
  })
  return (
    <mesh ref={ref} position={[0, 1.5, 0]}>
      <boxGeometry args={[8, 3, 6]} />
      <meshStandardMaterial color="#2b6cb0" wireframe />
    </mesh>
  )
}

export default function Scene3D() {
  return (
    <Canvas camera={{ position: [14, 14, 18], fov: 50 }} style={{ background: '#0b1220' }}>
      <ambientLight intensity={0.6} />
      <directionalLight position={[10, 20, 10]} intensity={0.8} />
      <SpinBox />
      <gridHelper args={[60, 60, '#1f3a5f', '#12233c']} />
      <OrbitControls enableDamping />
    </Canvas>
  )
}
