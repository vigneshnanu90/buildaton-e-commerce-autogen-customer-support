"use client";

import { useMemo, useRef } from "react";
import { Canvas, useFrame } from "@react-three/fiber";
import { Float, RoundedBox, Sparkles } from "@react-three/drei";
import * as THREE from "three";

function starShape(outer = 0.42, inner = 0.12, points = 4) {
  const s = new THREE.Shape();
  for (let i = 0; i < points * 2; i++) {
    const r = i % 2 === 0 ? outer : inner;
    const a = (i / (points * 2)) * Math.PI * 2 + Math.PI / 2;
    const x = Math.cos(a) * r, y = Math.sin(a) * r;
    if (i === 0) s.moveTo(x, y); else s.lineTo(x, y);
  }
  s.closePath();
  return s;
}

function Bag() {
  const group = useRef<THREE.Group>(null);
  const star = useMemo(() => starShape(), []);
  useFrame(({ clock, pointer }) => {
    if (!group.current) return;
    const t = clock.getElapsedTime();
    group.current.rotation.y = Math.sin(t * 0.4) * 0.35 + pointer.x * 0.35;
    group.current.rotation.x = -pointer.y * 0.15;
  });

  return (
    <group ref={group}>
      <RoundedBox args={[1.7, 1.9, 0.75]} radius={0.16} smoothness={6}>
        <meshPhysicalMaterial color="#7b5cff" roughness={0.25} metalness={0.1} clearcoat={1} clearcoatRoughness={0.15} emissive="#3b1fb8" emissiveIntensity={0.35} />
      </RoundedBox>
      {[-0.38, 0.38].map((x) => (
        <mesh key={x} position={[x, 0.95, 0]} rotation={[0, 0, 0]}>
          <torusGeometry args={[0.32, 0.055, 16, 48, Math.PI]} />
          <meshPhysicalMaterial color="#a48cff" roughness={0.3} clearcoat={1} />
        </mesh>
      ))}
      <mesh position={[0, -0.05, 0.39]}>
        <extrudeGeometry args={[star, { depth: 0.06, bevelEnabled: true, bevelSize: 0.02, bevelThickness: 0.02, bevelSegments: 3 }]} />
        <meshStandardMaterial color="#ffffff" emissive="#d9ceff" emissiveIntensity={0.9} />
      </mesh>
    </group>
  );
}

function Ring() {
  const ref = useRef<THREE.Mesh>(null);
  useFrame((_, d) => { if (ref.current) ref.current.rotation.z += d * 0.25; });
  return (
    <mesh ref={ref} position={[0, -1.35, 0]} rotation={[-Math.PI / 2.25, 0, 0]}>
      <torusGeometry args={[1.75, 0.025, 16, 128]} />
      <meshBasicMaterial color="#8b6cff" toneMapped={false} />
    </mesh>
  );
}

export default function HeroBag() {
  return (
    <Canvas camera={{ position: [0, 0.2, 5.6], fov: 42 }} dpr={[1, 2]} gl={{ antialias: true, alpha: true }} aria-hidden>
      <ambientLight intensity={0.5} />
      <directionalLight position={[3, 4, 5]} intensity={2.2} />
      <pointLight position={[-3, -1, 2]} intensity={25} color="#8b6cff" />
      <pointLight position={[2, -2, -2]} intensity={15} color="#38bdf8" />
      <Float speed={1.6} rotationIntensity={0.2} floatIntensity={0.6}>
        <Bag />
      </Float>
      <Ring />
      <Sparkles count={40} scale={[5, 3.5, 2]} size={2.2} speed={0.35} color="#c4b5fd" />
    </Canvas>
  );
}
