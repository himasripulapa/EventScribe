import { useState } from "react";
import { Canvas } from "@react-three/fiber";
import { Html, OrbitControls, Text } from "@react-three/drei";
import { formatDateTimeDisplay } from "../utils/dates";

const TYPE_COLORS = {
  keynote: "#1e3a8a",
  talk: "#2563eb",
  "hands-on": "#0f766e",
  panel: "#7c3aed",
  break: "#64748b",
  other: "#0284c7",
};

function SessionBlock({ session, index, total, selected, onSelect, onHover }) {
  const spacing = 2.4;
  const x = (index - (total - 1) / 2) * spacing;
  const color = TYPE_COLORS[session.session_type] || "#2563eb";
  const yPos = selected ? 0.52 : 0.35;

  return (
    <group position={[x, 0, 0]}>
      {/* Connector pin down to rail */}
      <mesh position={[0, 0.12, 0]}>
        <cylinderGeometry args={[0.04, 0.04, 0.28, 12]} />
        <meshStandardMaterial color="#64748b" />
      </mesh>

      {/* Session block */}
      <mesh
        position={[0, yPos, 0]}
        onClick={(e) => {
          e.stopPropagation();
          onSelect(session);
        }}
        onPointerOver={(e) => {
          e.stopPropagation();
          onHover({
            x,
            y: yPos + 0.72,
            z: 0,
            title: session.title,
            time: formatDateTimeDisplay(session.start_time),
            speaker: session.speaker_name || "Unassigned",
          });
        }}
        onPointerOut={() => onHover(null)}
      >
        <boxGeometry args={[1.85, 0.65, 0.75]} />
        <meshStandardMaterial
          color={selected ? "#f59e0b" : color}
          roughness={0.35}
          metalness={0.1}
        />
      </mesh>

      <Text
        position={[0, yPos, 0.4]}
        fontSize={0.14}
        maxWidth={1.65}
        color="#ffffff"
        anchorX="center"
        anchorY="middle"
      >
        {String(session.title).slice(0, 26)}
      </Text>

      <Text
        position={[0, -0.22, 0.35]}
        fontSize={0.13}
        color="#334155"
        anchorX="center"
        anchorY="top"
      >
        {`#${index + 1} ${session.session_type}`}
      </Text>
    </group>
  );
}

export default function ScheduleTimeline3D({ sessions, selectedSession, onSelectSession }) {
  const [hovered, setHovered] = useState(null);
  const railLength = Math.max(6, sessions.length * 2.5);

  return (
    <div className="card" style={{ padding: "1.1rem", marginBottom: "1rem" }}>
      <div className="section-toolbar" style={{ marginBottom: "0.5rem" }}>
        <h3 style={{ margin: 0 }}>3D Interactive Schedule Timeline</h3>
        <span style={{ fontSize: "var(--text-sm)", color: "var(--text-muted)" }}>
          Drag to pan/rotate • Scroll to zoom • Click a session block
        </span>
      </div>

      <div className="scene-canvas-box" style={{ height: "300px", marginBottom: "0.5rem" }}>
        <Canvas camera={{ position: [0, 2.2, 6.8], fov: 44 }} dpr={[1, 1.5]}>
          <ambientLight intensity={0.85} />
          <directionalLight position={[5, 7, 5]} intensity={0.9} />

          {/* Timeline rail */}
          <mesh position={[0, -0.02, 0]} rotation={[0, 0, Math.PI / 2]}>
            <cylinderGeometry args={[0.045, 0.045, railLength, 16]} />
            <meshStandardMaterial color="#94a3b8" />
          </mesh>

          {sessions.map((sess, idx) => (
            <SessionBlock
              key={sess.id}
              session={sess}
              index={idx}
              total={sessions.length}
              selected={selectedSession?.id === sess.id}
              onSelect={onSelectSession}
              onHover={setHovered}
            />
          ))}

          {hovered ? (
            <Html position={[hovered.x, hovered.y, hovered.z]} center>
              <div className="scene-tooltip">
                <strong>{hovered.title}</strong>
                <div>{hovered.time}</div>
                <div>Speaker: {hovered.speaker}</div>
              </div>
            </Html>
          ) : null}

          <OrbitControls
            enablePan
            enableZoom
            minDistance={3}
            maxDistance={15}
            maxPolarAngle={Math.PI / 2.05}
          />
        </Canvas>
      </div>
    </div>
  );
}
