import { useMemo, useState } from "react";
import { Canvas } from "@react-three/fiber";
import { Html, OrbitControls, Text } from "@react-three/drei";
import * as THREE from "three";

function DepartmentBarPair({
  item,
  index,
  total,
  maxVal,
  selected,
  onSelect,
  onHover,
}) {
  const spacing = 1.45;
  const x = (index - (total - 1) / 2) * spacing;
  const regHeight = Math.max(0.08, (item.registered / maxVal) * 2.8);
  const attHeight = Math.max(0.08, (item.attended / maxVal) * 2.8);

  return (
    <group position={[x, 0, 0]}>
      {/* Registered bar */}
      <mesh
        position={[-0.22, regHeight / 2, 0]}
        onClick={(e) => {
          e.stopPropagation();
          onSelect(item);
        }}
        onPointerOver={(e) => {
          e.stopPropagation();
          onHover({
            x: x - 0.22,
            y: regHeight + 0.45,
            z: 0,
            title: item.label,
            detail: `Registered: ${item.registered} | Attended: ${item.attended} (${item.attendance_rate.toFixed(1)}%)`,
          });
        }}
        onPointerOut={() => onHover(null)}
      >
        <boxGeometry args={[0.36, regHeight, 0.36]} />
        <meshStandardMaterial
          color={selected ? "#1d4ed8" : "#3b82f6"}
          roughness={0.35}
          metalness={0.1}
        />
      </mesh>

      {/* Attended bar */}
      <mesh
        position={[0.22, attHeight / 2, 0]}
        onClick={(e) => {
          e.stopPropagation();
          onSelect(item);
        }}
        onPointerOver={(e) => {
          e.stopPropagation();
          onHover({
            x: x + 0.22,
            y: attHeight + 0.45,
            z: 0,
            title: item.label,
            detail: `Registered: ${item.registered} | Attended: ${item.attended} (${item.attendance_rate.toFixed(1)}%)`,
          });
        }}
        onPointerOut={() => onHover(null)}
      >
        <boxGeometry args={[0.36, attHeight, 0.36]} />
        <meshStandardMaterial
          color={selected ? "#047857" : "#10b981"}
          roughness={0.35}
          metalness={0.1}
        />
      </mesh>

      {/* Department label */}
      <Text
        position={[0, -0.25, 0.4]}
        fontSize={0.2}
        color="#1e293b"
        anchorX="center"
        anchorY="top"
      >
        {String(item.label).slice(0, 10)}
      </Text>
    </group>
  );
}

function PieSlice({ startAngle, endAngle, color, radius = 1.35, height = 0.42, onHover, label, count, pct }) {
  const geometry = useMemo(() => {
    const shape = new THREE.Shape();
    shape.moveTo(0, 0);
    shape.absarc(0, 0, radius, startAngle, endAngle, false);
    shape.lineTo(0, 0);
    const extrude = new THREE.ExtrudeGeometry(shape, {
      depth: height,
      bevelEnabled: false,
      curveSegments: 36,
    });
    extrude.rotateX(-Math.PI / 2);
    return extrude;
  }, [startAngle, endAngle, radius, height]);

  const midAngle = (startAngle + endAngle) / 2;
  const labelPos = [Math.cos(midAngle) * 0.7, height + 0.35, -Math.sin(midAngle) * 0.7];

  return (
    <mesh
      geometry={geometry}
      onPointerOver={(e) => {
        e.stopPropagation();
        onHover({
          x: labelPos[0],
          y: labelPos[1],
          z: labelPos[2],
          title: label,
          detail: `${count} participants (${pct.toFixed(1)}%)`,
        });
      }}
      onPointerOut={() => onHover(null)}
    >
      <meshStandardMaterial color={color} roughness={0.35} metalness={0.1} />
    </mesh>
  );
}

export default function StatsCharts3D({ stats, selectedDepartment, onSelectDepartment }) {
  const [barHover, setBarHover] = useState(null);
  const [pieHover, setPieHover] = useState(null);

  const departments = (stats?.breakdown_by_department || []).slice(0, 8);
  const maxVal = Math.max(
    1,
    ...departments.map((d) => Math.max(d.registered || 0, d.attended || 0))
  );

  const registered = stats?.registered_count || 0;
  const attended = stats?.attended_count || 0;
  const absent = Math.max(0, registered - attended);
  const totalBase = Math.max(1, registered);
  const attFraction = Math.min(1, attended / totalBase);
  const attAngle = attFraction * Math.PI * 2;

  return (
    <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(360px, 1fr))", gap: "1rem", marginBottom: "1rem" }}>
      {/* 3D Department Bar Chart */}
      <div className="card" style={{ padding: "1.1rem" }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.5rem", flexWrap: "wrap", marginBottom: "0.5rem" }}>
          <h3 style={{ margin: 0 }}>3D Attendance by Department</h3>
          <span style={{ fontSize: "var(--text-sm)", color: "var(--text-muted)" }}>
            Drag to rotate • Click a bar
          </span>
        </div>
        <div className="scene-canvas-box" style={{ height: "310px", marginBottom: "0.5rem" }}>
          <Canvas camera={{ position: [0, 2.8, 6.2], fov: 42 }} dpr={[1, 1.5]}>
            <ambientLight intensity={0.8} />
            <directionalLight position={[4, 7, 5]} intensity={0.95} />
            <gridHelper args={[10, 10, "#cbd5e1", "#e2e8f0"]} position={[0, 0, 0]} />
            {departments.map((item, idx) => (
              <DepartmentBarPair
                key={item.label}
                item={item}
                index={idx}
                total={departments.length}
                maxVal={maxVal}
                selected={selectedDepartment?.label === item.label}
                onSelect={onSelectDepartment}
                onHover={setBarHover}
              />
            ))}
            {barHover ? (
              <Html position={[barHover.x, barHover.y, barHover.z]} center>
                <div className="scene-tooltip">
                  <strong>{barHover.title}</strong>
                  <div>{barHover.detail}</div>
                </div>
              </Html>
            ) : null}
            <OrbitControls enablePan={false} minDistance={3.5} maxDistance={11} maxPolarAngle={Math.PI / 2.05} />
          </Canvas>
        </div>
        <div style={{ display: "flex", gap: "1rem", fontSize: "var(--text-sm)", color: "var(--text-muted)" }}>
          <span>■ Blue: Registered</span>
          <span style={{ color: "#047857" }}>■ Green: Attended</span>
        </div>
      </div>

      {/* 3D Overall Attendance Pie Chart */}
      <div className="card" style={{ padding: "1.1rem" }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.5rem", flexWrap: "wrap", marginBottom: "0.5rem" }}>
          <h3 style={{ margin: 0 }}>3D Attendance Ratio</h3>
          <span style={{ fontSize: "var(--text-sm)", color: "var(--text-muted)" }}>
            Drag to rotate • Hover slice
          </span>
        </div>
        <div className="scene-canvas-box" style={{ height: "310px", marginBottom: "0.5rem" }}>
          <Canvas camera={{ position: [0, 3.1, 3.8], fov: 42 }} dpr={[1, 1.5]}>
            <ambientLight intensity={0.85} />
            <directionalLight position={[4, 6, 4]} intensity={0.9} />
            <group position={[0, -0.15, 0]}>
              {attended > 0 ? (
                <PieSlice
                  startAngle={0}
                  endAngle={attAngle > 6.27 ? 6.283 : attAngle}
                  color="#10b981"
                  label="Attended"
                  count={attended}
                  pct={stats?.attendance_rate || 0}
                  onHover={setPieHover}
                />
              ) : null}
              {absent > 0 ? (
                <PieSlice
                  startAngle={attAngle}
                  endAngle={Math.PI * 2}
                  color="#94a3b8"
                  label="Absent / No-Show"
                  count={absent}
                  pct={Math.max(0, 100 - (stats?.attendance_rate || 0))}
                  onHover={setPieHover}
                />
              ) : null}
            </group>
            {pieHover ? (
              <Html position={[pieHover.x, pieHover.y, pieHover.z]} center>
                <div className="scene-tooltip">
                  <strong>{pieHover.title}</strong>
                  <div>{pieHover.detail}</div>
                </div>
              </Html>
            ) : null}
            <OrbitControls enablePan={false} minDistance={2.8} maxDistance={7} />
          </Canvas>
        </div>
        <div style={{ display: "flex", gap: "1rem", fontSize: "var(--text-sm)", color: "var(--text-muted)" }}>
          <span style={{ color: "#047857" }}>■ Attended: {attended}</span>
          <span>■ Not Attended: {absent}</span>
        </div>
      </div>
    </div>
  );
}
