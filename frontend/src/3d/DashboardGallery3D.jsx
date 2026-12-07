import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Canvas, useFrame } from "@react-three/fiber";
import * as THREE from "three";
import { PixelHandCursor } from "../components/PixelHandCursors";

const CARD_WIDTH = 3.28;
const CARD_HEIGHT = 2.05;
const CARD_RADIUS = 0.15;
const SPHERE_RADIUS = 6.2;
const PARTICLE_COUNT = 300;
const AUTO_ROTATE_IDLE_MS = 2000;
const AUTO_ROTATE_SPEED = 0.1; // rad/s
const FLY_IN_DURATION_MS = 900;

const CARD_VERTEX_SHADER = `
  #include <common>
  #include <fog_pars_vertex>
  varying vec2 vUv;

  void main() {
    vUv = uv;
    vec4 mvPosition = modelViewMatrix * vec4(position, 1.0);
    gl_Position = projectionMatrix * mvPosition;
    #include <fog_vertex>
  }
`;

const CARD_FRAGMENT_SHADER = `
  #include <common>
  #include <fog_pars_fragment>
  uniform sampler2D uMap;
  uniform float uFocused;
  uniform float uTime;
  uniform float uOpacity;
  varying vec2 vUv;

  void main() {
    vec4 texColor = texture2D(uMap, vUv);
    vec3 col = texColor.rgb;

    // Unfocused cards: warm tint + horizontal scanlines, dimmed to at least 45%
    float luma = dot(col, vec3(0.299, 0.587, 0.114));
    vec3 warmTint = mix(col, vec3(luma * 1.08, luma * 0.88, luma * 0.64), 0.72);
    float scanline = 0.88 + 0.12 * sin(vUv.y * 220.0 + uTime * 2.2);
    vec3 unfocusedColor = warmTint * 0.56 * scanline;

    vec3 focusedColor = col * 1.04;
    vec3 finalColor = mix(unfocusedColor, focusedColor, uFocused);

    gl_FragColor = vec4(finalColor, uOpacity);
    #include <fog_fragment>
  }
`;

function easeInOutCubic(t) {
  return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
}

function easeOutCubic(t) {
  return 1 - Math.pow(1 - t, 3);
}

function drawTruncatedLine(ctx, text, x, y, maxWidth) {
  const str = String(text || "");
  if (ctx.measureText(str).width <= maxWidth) {
    ctx.fillText(str, x, y);
    return;
  }
  let clipped = str;
  while (clipped.length > 3 && ctx.measureText(`${clipped}...`).width > maxWidth) {
    clipped = clipped.slice(0, -1);
  }
  ctx.fillText(`${clipped}...`, x, y);
}

function drawRoundedRectPath(ctx, x, y, width, height, radius) {
  const r = Math.min(radius, width / 2, height / 2);
  ctx.beginPath();
  ctx.moveTo(x + r, y);
  ctx.lineTo(x + width - r, y);
  ctx.quadraticCurveTo(x + width, y, x + width, y + r);
  ctx.lineTo(x + width, y + height - r);
  ctx.quadraticCurveTo(x + width, y + height, x + width - r, y + height);
  ctx.lineTo(x + r, y + height);
  ctx.quadraticCurveTo(x, y + height, x, y + height - r);
  ctx.lineTo(x, y + r);
  ctx.quadraticCurveTo(x, y, x + r, y);
  ctx.closePath();
}

function drawPillBadge(ctx, label, x, y, bgColor, textColor) {
  ctx.font = "700 23px Inter, system-ui, -apple-system, sans-serif";
  const clean = String(label || "").toUpperCase().slice(0, 22);
  const textWidth = ctx.measureText(clean).width;
  const padX = 20;
  const pillW = Math.min(textWidth + padX * 2, 380);
  const pillH = 44;

  ctx.fillStyle = bgColor;
  drawRoundedRectPath(ctx, x, y, pillW, pillH, 22);
  ctx.fill();

  ctx.fillStyle = textColor;
  ctx.textBaseline = "middle";
  drawTruncatedLine(ctx, clean, x + padX, y + pillH / 2 + 1, pillW - padX * 2);
  ctx.textBaseline = "alphabetic";
  return pillW;
}

function drawCardToCanvas(canvas, card, bgImage = null) {
  const ctx = canvas.getContext("2d");
  const w = canvas.width;
  const h = canvas.height;
  const accent = card.accentColor || "#2563eb";

  // Light warm paper background gradient
  const grad = ctx.createLinearGradient(0, 0, w, h);
  grad.addColorStop(0, "#fdfaf3");
  grad.addColorStop(1, "#f4ecdc");
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, w, h);

  // Subtle watermark cover artwork (low alpha so dark typography remains effortless to read)
  if (bgImage) {
    ctx.save();
    ctx.globalAlpha = 0.08;
    ctx.drawImage(bgImage, 0, 0, w, h);
    ctx.restore();
  }

  // Left vertical coloured accent stripe & top-right geometric accent block
  ctx.fillStyle = accent;
  ctx.fillRect(0, 0, 34, h);

  ctx.fillStyle = accent;
  drawRoundedRectPath(ctx, w - 188, 44, 132, 44, 14);
  ctx.fill();

  // Inner soft hairline frame
  ctx.strokeStyle = "rgba(15, 23, 42, 0.1)";
  ctx.lineWidth = 3;
  ctx.strokeRect(2, 2, w - 4, h - 4);

  // Small Mode & Category badges
  let badgeX = 68;
  const modeLabel = card.modeText || card.badge || "WORKSHOP";
  const modeWidth = drawPillBadge(ctx, modeLabel, badgeX, 44, "#0f172a", "#f8fafc");
  badgeX += modeWidth + 14;

  if (card.categoryText && card.categoryText.toLowerCase() !== String(modeLabel).toLowerCase()) {
    drawPillBadge(ctx, card.categoryText, badgeX, 44, accent, "#ffffff");
  }

  // Bold 70px Workshop Title (up to 3 lines)
  ctx.fillStyle = "#0f172a";
  ctx.font = "700 70px Inter, system-ui, -apple-system, sans-serif";
  const maxTextW = w - 136;
  const words = String(card.title || "Untitled Workshop").split(/\s+/).filter(Boolean);
  const lines = [];
  let current = "";
  for (const word of words) {
    const test = current ? `${current} ${word}` : word;
    if (ctx.measureText(test).width > maxTextW && current) {
      lines.push(current);
      current = word;
    } else {
      current = test;
    }
  }
  if (current) lines.push(current);

  const visibleLines = lines.slice(0, 3);
  if (lines.length > 3 && visibleLines[2]) {
    let last = visibleLines[2];
    while (last.length > 3 && ctx.measureText(`${last}...`).width > maxTextW) {
      last = last.slice(0, -1);
    }
    visibleLines[2] = `${last}...`;
  }

  let titleY = 188;
  for (const ln of visibleLines) {
    drawTruncatedLine(ctx, ln, 68, titleY, maxTextW);
    titleY += 84;
  }

  // Warm footer divider + Date & Venue in 40px
  ctx.strokeStyle = "rgba(15, 23, 42, 0.14)";
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.moveTo(68, h - 172);
  ctx.lineTo(w - 56, h - 172);
  ctx.stroke();

  ctx.fillStyle = "#1e293b";
  ctx.font = "600 40px Inter, system-ui, -apple-system, sans-serif";
  drawTruncatedLine(ctx, card.dateText || "", 68, h - 114, maxTextW);

  ctx.fillStyle = "#475569";
  ctx.font = "500 40px Inter, system-ui, -apple-system, sans-serif";
  drawTruncatedLine(ctx, card.venueText || "", 68, h - 56, maxTextW);
}

function createCardTexture(card) {
  const canvas = document.createElement("canvas");
  canvas.width = 1024;
  canvas.height = 640;
  drawCardToCanvas(canvas, card, null);

  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.anisotropy = 4;

  let cancelled = false;
  if (card.imageUrl) {
    const img = new Image();
    img.crossOrigin = "anonymous";
    img.onload = () => {
      if (cancelled) return;
      drawCardToCanvas(canvas, card, img);
      texture.needsUpdate = true;
    };
    img.src = card.imageUrl;
  }

  return {
    texture,
    dispose: () => {
      cancelled = true;
      texture.dispose();
    },
  };
}

function createSoftShadowTexture() {
  const canvas = document.createElement("canvas");
  canvas.width = 256;
  canvas.height = 256;
  const ctx = canvas.getContext("2d");
  const grad = ctx.createRadialGradient(128, 128, 24, 128, 128, 124);
  grad.addColorStop(0, "rgba(2, 6, 23, 0.72)");
  grad.addColorStop(0.55, "rgba(2, 6, 23, 0.34)");
  grad.addColorStop(1, "rgba(2, 6, 23, 0)");
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, 256, 256);

  const tex = new THREE.CanvasTexture(canvas);
  return tex;
}

function makeRoundedRectShape(width, height, radius) {
  const hw = width / 2;
  const hh = height / 2;
  const r = Math.min(radius, hw, hh);
  const shape = new THREE.Shape();
  shape.moveTo(-hw + r, -hh);
  shape.lineTo(hw - r, -hh);
  shape.quadraticCurveTo(hw, -hh, hw, -hh + r);
  shape.lineTo(hw, hh - r);
  shape.quadraticCurveTo(hw, hh, hw - r, hh);
  shape.lineTo(-hw + r, hh);
  shape.quadraticCurveTo(-hw, hh, -hw, hh - r);
  shape.lineTo(-hw, -hh + r);
  shape.quadraticCurveTo(-hw, -hh, -hw + r, -hh);
  return shape;
}

function createRoundedCardFaceGeometry(width, height, radius) {
  const shape = makeRoundedRectShape(width, height, radius);
  const geom = new THREE.ShapeGeometry(shape, 10);
  const posAttr = geom.attributes.position;
  const uvs = new Float32Array(posAttr.count * 2);
  for (let i = 0; i < posAttr.count; i += 1) {
    const x = posAttr.getX(i);
    const y = posAttr.getY(i);
    uvs[i * 2] = (x + width / 2) / width;
    uvs[i * 2 + 1] = (y + height / 2) / height;
  }
  geom.setAttribute("uv", new THREE.BufferAttribute(uvs, 2));
  return geom;
}

function createRoundedCardSlabGeometry(width, height, radius, depth = 0.065) {
  const shape = makeRoundedRectShape(width + 0.07, height + 0.07, radius + 0.03);
  const geom = new THREE.ExtrudeGeometry(shape, {
    depth,
    bevelEnabled: true,
    bevelThickness: 0.016,
    bevelSize: 0.016,
    bevelSegments: 2,
    curveSegments: 10,
  });
  geom.translate(0, 0, -depth - 0.012);
  return geom;
}

function computeFibonacciSpherePoints(count, radius) {
  const points = [];
  const goldenAngle = Math.PI * (3 - Math.sqrt(5));
  for (let i = 0; i < count; i += 1) {
    const yNorm = 1 - ((i + 0.5) / count) * 2;
    const r = Math.sqrt(Math.max(0, 1 - yNorm * yNorm));
    const theta = goldenAngle * i;
    points.push(
      new THREE.Vector3(
        Math.cos(theta) * r * radius,
        yNorm * radius * 0.62,
        Math.sin(theta) * r * radius
      )
    );
  }
  // Sort so index 0 starts closest to the front-center camera (+Z equator), keeping workshops prominent
  points.sort((a, b) => {
    const scoreA = Math.abs(a.y) * 1.4 - a.z * 0.5;
    const scoreB = Math.abs(b.y) * 1.4 - b.z * 0.5;
    return scoreA - scoreB;
  });
  return points;
}

function DriftingParticles({ reducedMotion }) {
  const pointsRef = useRef();

  const { geometry, basePositions, phases } = useMemo(() => {
    const pos = new Float32Array(PARTICLE_COUNT * 3);
    const base = new Float32Array(PARTICLE_COUNT * 3);
    const ph = new Float32Array(PARTICLE_COUNT);

    for (let i = 0; i < PARTICLE_COUNT; i += 1) {
      // Deterministic pseudo-random golden spiral shell distribution around gallery
      const u = ((i * 0.61803398875) % 1);
      const v = ((i * 0.38196601125) % 1);
      const theta = u * Math.PI * 2;
      const phi = Math.acos(2 * v - 1);
      const radius = 3.4 + ((i * 7) % 19) * 0.55;

      const x = radius * Math.sin(phi) * Math.cos(theta);
      const y = radius * Math.cos(phi) * 0.72;
      const z = radius * Math.sin(phi) * Math.sin(theta);

      pos[i * 3] = x;
      pos[i * 3 + 1] = y;
      pos[i * 3 + 2] = z;

      base[i * 3] = x;
      base[i * 3 + 1] = y;
      base[i * 3 + 2] = z;
      ph[i] = i * 0.73;
    }

    const geom = new THREE.BufferGeometry();
    geom.setAttribute("position", new THREE.BufferAttribute(pos, 3));
    return { geometry: geom, basePositions: base, phases: ph };
  }, []);

  useEffect(() => {
    return () => {
      geometry.dispose();
    };
  }, [geometry]);

  useFrame(({ clock }) => {
    if (reducedMotion || !pointsRef.current) return;
    const t = clock.getElapsedTime();
    const attr = geometry.attributes.position;
    const arr = attr.array;
    for (let i = 0; i < PARTICLE_COUNT; i += 1) {
      const idx = i * 3;
      const p = phases[i];
      arr[idx] = basePositions[idx] + Math.sin(t * 0.22 + p) * 0.24;
      arr[idx + 1] = basePositions[idx + 1] + Math.cos(t * 0.27 + p * 1.1) * 0.28;
      arr[idx + 2] = basePositions[idx + 2] + Math.sin(t * 0.19 + p * 0.8) * 0.22;
    }
    attr.needsUpdate = true;
    pointsRef.current.rotation.y = t * 0.015;
  });

  return (
    <points ref={pointsRef} geometry={geometry}>
      <pointsMaterial
        color="#93c5fd"
        size={0.055}
        transparent
        opacity={0.65}
        sizeAttenuation
        depthWrite={false}
      />
    </points>
  );
}

function SphereCard({
  card,
  index,
  position,
  frontGeometry,
  slabGeometry,
  shadowGeometry,
  shadowTexture,
  texture,
  isFocused,
  flyInRef,
  pullBackRef,
  reducedMotion,
  onCardClick,
}) {
  const anchorRef = useRef();
  const floatRef = useRef();
  const slabMatRef = useRef();
  const shadowMatRef = useRef();

  const cardMaterial = useMemo(() => {
    const uniforms = THREE.UniformsUtils.merge([
      THREE.UniformsLib.fog,
      {
        uMap: { value: texture },
        uFocused: { value: isFocused ? 1.0 : 0.0 },
        uTime: { value: 0 },
        uOpacity: { value: 1.0 },
      },
    ]);

    return new THREE.ShaderMaterial({
      uniforms,
      vertexShader: CARD_VERTEX_SHADER,
      fragmentShader: CARD_FRAGMENT_SHADER,
      transparent: true,
      fog: true,
    });
  }, [texture]);

  useEffect(() => {
    return () => {
      cardMaterial.dispose();
    };
  }, [cardMaterial]);

  useEffect(() => {
    if (anchorRef.current) {
      // Face card outward away from sphere center (0, 0, 0)
      anchorRef.current.lookAt(position.x * 2, position.y * 2, position.z * 2);
    }
  }, [position]);

  useFrame(({ clock }) => {
    if (!floatRef.current) return;
    const t = clock.getElapsedTime();
    cardMaterial.uniforms.uTime.value = t;

    const flying = flyInRef.current.active;
    const isFlyTarget = flying && flyInRef.current.targetIndex === index;
    const pullingBack = pullBackRef.current.active;
    const isPullTarget = pullingBack && pullBackRef.current.targetIndex === index;

    const focusTarget = isFlyTarget || isPullTarget || isFocused ? 1.0 : 0.0;
    cardMaterial.uniforms.uFocused.value = reducedMotion
      ? focusTarget
      : THREE.MathUtils.lerp(cardMaterial.uniforms.uFocused.value, focusTarget, 0.14);

    // Compute opacity during fly-in (other cards fade out) or reverse pull-back (others fade in)
    let targetOpacity = 1.0;
    if (flying && !isFlyTarget) {
      const p = Math.min(1, (performance.now() - flyInRef.current.startTime) / (FLY_IN_DURATION_MS * 0.65));
      targetOpacity = 1.0 - p;
    } else if (pullingBack && !isPullTarget) {
      const p = Math.min(1, (performance.now() - pullBackRef.current.startTime) / FLY_IN_DURATION_MS);
      targetOpacity = easeOutCubic(p);
    }
    cardMaterial.uniforms.uOpacity.value = targetOpacity;

    if (slabMatRef.current) {
      slabMatRef.current.opacity = targetOpacity;
      const targetEmissive = isFocused || isFlyTarget ? 0.55 : 0.08;
      slabMatRef.current.emissiveIntensity = reducedMotion
        ? targetEmissive
        : THREE.MathUtils.lerp(slabMatRef.current.emissiveIntensity, targetEmissive, 0.12);
    }

    if (shadowMatRef.current) {
      shadowMatRef.current.opacity = (isFocused ? 0.85 : 0.5) * targetOpacity;
    }

    // Scale to 1.3 for focused card
    const targetScale = isFocused || isFlyTarget ? 1.3 : 0.96;
    const nextScale = reducedMotion
      ? targetScale
      : THREE.MathUtils.lerp(floatRef.current.scale.x, targetScale, 0.12);
    floatRef.current.scale.set(nextScale, nextScale, 1);

    // Continuous gentle per-card sine bob + tiny tilt
    if (reducedMotion || isFlyTarget) {
      floatRef.current.position.y = 0;
      floatRef.current.rotation.x = 0;
      floatRef.current.rotation.z = 0;
    } else {
      const phase = index * 1.07;
      floatRef.current.position.y = Math.sin(t * 1.15 + phase) * 0.085;
      floatRef.current.rotation.x = Math.cos(t * 0.85 + phase) * 0.032;
      floatRef.current.rotation.z = Math.sin(t * 0.72 + phase * 1.3) * 0.024;
    }
  });

  const clickable = Boolean(card.workshopId);

  return (
    <group ref={anchorRef} position={position}>
      <group
        ref={floatRef}
        onClick={(e) => {
          e.stopPropagation();
          onCardClick(card, index);
        }}
        onPointerOver={(e) => {
          if (clickable) {
            e.stopPropagation();
            document.body.style.cursor = "pointer";
          }
        }}
        onPointerOut={() => {
          document.body.style.cursor = "";
        }}
      >
        {/* Soft depth shadow behind card */}
        <mesh position={[0, -0.08, -0.11]} geometry={shadowGeometry}>
          <meshBasicMaterial
            ref={shadowMatRef}
            map={shadowTexture}
            transparent
            opacity={0.55}
            depthWrite={false}
          />
        </mesh>

        {/* Solid beveled extruded slab with subtle emissive glow on focus */}
        <mesh geometry={slabGeometry}>
          <meshStandardMaterial
            ref={slabMatRef}
            color="#1e293b"
            emissive={card.accentColor || "#38bdf8"}
            emissiveIntensity={0.08}
            roughness={0.45}
            metalness={0.2}
            transparent
          />
        </mesh>

        {/* Front 1024x640 canvas card plane */}
        <mesh position={[0, 0, 0.008]} geometry={frontGeometry} material={cardMaterial} />
      </group>
    </group>
  );
}

function GallerySceneContent({
  cards,
  focusedIndex,
  onFocusChange,
  rotationRef,
  draggingRef,
  lastInputTimeRef,
  flyInRef,
  pullBackRef,
  reducedMotion,
  onCardClick,
  onFlyInComplete,
  transitionVersion = 0,
  transitionDirection = 1,
}) {
  const sphereGroupRef = useRef();
  const globeRef = useRef();
  const globeMatRef = useRef();
  const ringMatRef = useRef();

  const tempVec = useMemo(() => new THREE.Vector3(), []);
  const lookTargetVec = useMemo(() => new THREE.Vector3(0, 0, 0), []);
  const cameraPushRef = useRef({ active: false, startTime: 0 });
  const prevVersionRef = useRef(transitionVersion);

  useEffect(() => {
    if (transitionVersion !== prevVersionRef.current) {
      prevVersionRef.current = transitionVersion;
      rotationRef.current.targetY += transitionDirection * (Math.PI / 2);
      lastInputTimeRef.current = performance.now();
      cameraPushRef.current = { active: true, startTime: performance.now() };
    }
  }, [transitionVersion, transitionDirection, rotationRef, lastInputTimeRef]);

  const frontGeometry = useMemo(
    () => createRoundedCardFaceGeometry(CARD_WIDTH, CARD_HEIGHT, CARD_RADIUS),
    []
  );
  const slabGeometry = useMemo(
    () => createRoundedCardSlabGeometry(CARD_WIDTH, CARD_HEIGHT, CARD_RADIUS),
    []
  );
  const shadowGeometry = useMemo(
    () => new THREE.PlaneGeometry(CARD_WIDTH * 1.18, CARD_HEIGHT * 1.22),
    []
  );
  const shadowTexture = useMemo(() => createSoftShadowTexture(), []);

  const globeGeometry = useMemo(() => new THREE.SphereGeometry(3.15, 26, 18), []);
  const ringGeometry = useMemo(() => new THREE.TorusGeometry(3.65, 0.018, 10, 84), []);

  const textureEntries = useMemo(() => cards.map((card) => createCardTexture(card)), [cards]);
  const positions = useMemo(
    () => computeFibonacciSpherePoints(cards.length, SPHERE_RADIUS),
    [cards.length]
  );

  // Snap sphere rotation when opening via Reverse Pull-Back from Browser Back
  useEffect(() => {
    if (pullBackRef.current.active && pullBackRef.current.targetIndex >= 0) {
      const pos = positions[pullBackRef.current.targetIndex];
      if (pos) {
        const yAngle = -Math.atan2(pos.x, pos.z);
        const xAngle = Math.atan2(pos.y, Math.hypot(pos.x, pos.z));
        rotationRef.current.targetY = yAngle;
        rotationRef.current.targetX = xAngle;
        if (sphereGroupRef.current) {
          sphereGroupRef.current.rotation.y = yAngle;
          sphereGroupRef.current.rotation.x = xAngle;
        }
      }
    }
  }, [positions, pullBackRef, rotationRef]);

  useEffect(() => {
    return () => {
      frontGeometry.dispose();
      slabGeometry.dispose();
      shadowGeometry.dispose();
      shadowTexture.dispose();
      globeGeometry.dispose();
      ringGeometry.dispose();
      document.body.style.cursor = "";
    };
  }, [frontGeometry, slabGeometry, shadowGeometry, shadowTexture, globeGeometry, ringGeometry]);

  useEffect(() => {
    return () => {
      textureEntries.forEach((entry) => entry.dispose());
    };
  }, [textureEntries]);

  useFrame(({ camera, pointer, viewport, clock }, delta) => {
    const dt = Math.min(delta, 0.05);
    const now = performance.now();
    const elapsedTime = clock.getElapsedTime();
    const baseCamZ = viewport.aspect < 1.18 ? 13.4 : 11.6;

    // 1. Handle Fly-In Navigation (900ms into clicked workshop card)
    if (flyInRef.current.active) {
      const fly = flyInRef.current;
      if (!fly.captured && sphereGroupRef.current) {
        const pos = positions[fly.targetIndex] || new THREE.Vector3(0, 0, SPHERE_RADIUS);
        const cardWorld = pos.clone().applyEuler(sphereGroupRef.current.rotation);
        const normal = cardWorld.clone().normalize();
        fly.startCamPos = camera.position.clone();
        fly.endCamPos = cardWorld.clone().addScaledVector(normal, 1.05);
        fly.endLookAt = cardWorld.clone();
        fly.captured = true;
      }

      const progress = reducedMotion ? 1 : Math.min(1, (now - fly.startTime) / FLY_IN_DURATION_MS);
      const eased = easeInOutCubic(progress);

      if (fly.startCamPos && fly.endCamPos && fly.endLookAt) {
        camera.position.lerpVectors(fly.startCamPos, fly.endCamPos, eased);
        lookTargetVec.set(0, 0, 0).lerp(fly.endLookAt, eased);
        camera.lookAt(lookTargetVec);
      }

      if (globeMatRef.current) globeMatRef.current.opacity = 0.12 * (1 - eased);
      if (ringMatRef.current) ringMatRef.current.opacity = 0.16 * (1 - eased);

      if (progress >= 1 && !fly.navigated) {
        fly.navigated = true;
        onFlyInComplete(fly.workshopId);
      }
      return;
    }

    // 2. Auto-rotation (~0.1 rad/s) starting immediately and resuming 2s after last user input
    const idleLongEnough = now - lastInputTimeRef.current >= AUTO_ROTATE_IDLE_MS;
    if (!reducedMotion && !draggingRef.current && !pullBackRef.current.active && idleLongEnough) {
      rotationRef.current.targetY += dt * AUTO_ROTATE_SPEED;
    }

    // 3. Smooth rotation easing + detect closest card to camera
    if (sphereGroupRef.current) {
      const lerpAlpha = reducedMotion ? 1 : 0.08;
      sphereGroupRef.current.rotation.y = THREE.MathUtils.lerp(
        sphereGroupRef.current.rotation.y,
        rotationRef.current.targetY,
        lerpAlpha
      );
      sphereGroupRef.current.rotation.x = THREE.MathUtils.lerp(
        sphereGroupRef.current.rotation.x,
        rotationRef.current.targetX,
        lerpAlpha
      );

      let bestIdx = 0;
      let bestDistSq = Infinity;
      const euler = sphereGroupRef.current.rotation;
      for (let i = 0; i < positions.length; i += 1) {
        tempVec.copy(positions[i]).applyEuler(euler);
        const distSq = tempVec.distanceToSquared(camera.position);
        if (distSq < bestDistSq) {
          bestDistSq = distSq;
          bestIdx = i;
        }
      }
      if (bestIdx !== focusedIndex) {
        onFocusChange(bestIdx);
      }
    }

    // 4. Faintly pulsing wireframe globe
    if (globeRef.current && !reducedMotion) {
      globeRef.current.rotation.y -= dt * 0.055;
      const pulse = 1 + 0.018 * Math.sin(elapsedTime * 1.4);
      globeRef.current.scale.setScalar(pulse);
      if (globeMatRef.current) {
        globeMatRef.current.opacity = 0.1 + 0.05 * Math.sin(elapsedTime * 1.4);
      }
      if (ringMatRef.current) {
        ringMatRef.current.opacity = 0.14 + 0.05 * Math.cos(elapsedTime * 1.1);
      }
    }

    // 5. Camera positioning (Reverse pull-back on Back navigation OR Auth push-in OR subtle mouse parallax)
    if (pullBackRef.current.active) {
      const pull = pullBackRef.current;
      const p = reducedMotion ? 1 : Math.min(1, (now - pull.startTime) / FLY_IN_DURATION_MS);
      const eased = easeOutCubic(p);
      camera.position.x = THREE.MathUtils.lerp(0, pointer.x * 0.68, eased);
      camera.position.y = THREE.MathUtils.lerp(0, pointer.y * 0.4, eased);
      camera.position.z = THREE.MathUtils.lerp(SPHERE_RADIUS + 1.05, baseCamZ, eased);
      camera.lookAt(0, 0, 0);
      if (p >= 1) {
        pullBackRef.current.active = false;
      }
      return;
    }

    let targetZ = baseCamZ;
    if (cameraPushRef.current.active) {
      const elapsed = now - cameraPushRef.current.startTime;
      const duration = 900;
      if (elapsed >= duration || reducedMotion) {
        cameraPushRef.current.active = false;
      } else {
        targetZ = baseCamZ - Math.sin((elapsed / duration) * Math.PI) * 1.65;
      }
    }

    const parallaxX = reducedMotion ? 0 : pointer.x * 0.68;
    const parallaxY = reducedMotion ? 0 : pointer.y * 0.4;
    camera.position.x = THREE.MathUtils.lerp(camera.position.x, parallaxX, 0.05);
    camera.position.y = THREE.MathUtils.lerp(camera.position.y, parallaxY, 0.05);
    camera.position.z = THREE.MathUtils.lerp(camera.position.z, targetZ, 0.12);
    camera.lookAt(0, 0, 0);
  });

  return (
    <>
      <color attach="background" args={["#04060c"]} />
      <fog attach="fog" args={["#04060c", 7.8, 21.5]} />

      <ambientLight intensity={0.85} />
      <directionalLight position={[4, 6, 9]} intensity={0.95} color="#ffffff" />

      <DriftingParticles reducedMotion={reducedMotion} />

      <group ref={globeRef}>
        <mesh geometry={globeGeometry}>
          <meshBasicMaterial ref={globeMatRef} wireframe color="#38bdf8" transparent opacity={0.12} />
        </mesh>
        <mesh geometry={ringGeometry} rotation={[Math.PI / 2.2, 0.2, 0]}>
          <meshBasicMaterial ref={ringMatRef} color="#60a5fa" transparent opacity={0.16} />
        </mesh>
      </group>

      <group ref={sphereGroupRef}>
        {cards.map((card, idx) => (
          <SphereCard
            key={card.id}
            card={card}
            index={idx}
            position={positions[idx]}
            frontGeometry={frontGeometry}
            slabGeometry={slabGeometry}
            shadowGeometry={shadowGeometry}
            shadowTexture={shadowTexture}
            texture={textureEntries[idx].texture}
            isFocused={idx === focusedIndex}
            flyInRef={flyInRef}
            pullBackRef={pullBackRef}
            reducedMotion={reducedMotion}
            onCardClick={onCardClick}
          />
        ))}
      </group>
    </>
  );
}

export default function DashboardGallery3D({
  cards,
  onOpenWorkshop,
  overlayControls,
  className = "gallery-hero",
  fixedTitle = null,
  hideDragHint = false,
  transitionVersion = 0,
  transitionDirection = 1,
  reverseFromWorkshopId = null,
}) {
  const [focusedIndex, setFocusedIndex] = useState(0);
  const [hasInteracted, setHasInteracted] = useState(false);
  const [isFlyingIn, setIsFlyingIn] = useState(false);
  const [isTabVisible, setIsTabVisible] = useState(() =>
    typeof document === "undefined" ? true : !document.hidden
  );
  const [reducedMotion, setReducedMotion] = useState(() =>
    typeof window !== "undefined" && typeof window.matchMedia === "function"
      ? window.matchMedia("(prefers-reduced-motion: reduce)").matches
      : false
  );

  const rotationRef = useRef({ targetY: 0, targetX: 0 });
  const draggingRef = useRef(false);
  const lastInputTimeRef = useRef(-Infinity);
  const dragStartRef = useRef({ x: 0, y: 0, startRotY: 0, startRotX: 0, moved: 0 });
  const flyInRef = useRef({
    active: false,
    targetIndex: -1,
    workshopId: null,
    startTime: 0,
    captured: false,
    navigated: false,
  });
  const pullBackRef = useRef({
    active: false,
    targetIndex: -1,
    startTime: 0,
  });
  const consumedReverseRef = useRef(false);

  // Trigger reverse pull-back once if arriving back via Browser Back
  useEffect(() => {
    if (!reverseFromWorkshopId || consumedReverseRef.current || reducedMotion) return;
    const targetIdx = cards.findIndex((c) => c.workshopId === Number(reverseFromWorkshopId));
    if (targetIdx >= 0) {
      consumedReverseRef.current = true;
      setFocusedIndex(targetIdx);
      pullBackRef.current = {
        active: true,
        targetIndex: targetIdx,
        startTime: performance.now(),
      };
      lastInputTimeRef.current = performance.now();
    }
  }, [reverseFromWorkshopId, cards, reducedMotion]);

  useEffect(() => {
    function handleVisibility() {
      setIsTabVisible(!document.hidden);
    }
    document.addEventListener("visibilitychange", handleVisibility);
    return () => document.removeEventListener("visibilitychange", handleVisibility);
  }, []);

  useEffect(() => {
    if (typeof window === "undefined" || typeof window.matchMedia !== "function") return undefined;
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    const onChange = () => setReducedMotion(mq.matches);
    mq.addEventListener?.("change", onChange);
    return () => mq.removeEventListener?.("change", onChange);
  }, []);

  const safeIdx = cards.length > 0 ? Math.min(focusedIndex, cards.length - 1) : 0;
  const focusedCard = cards[safeIdx];

  const markUserInput = useCallback(() => {
    setHasInteracted(true);
    lastInputTimeRef.current = performance.now();
  }, []);

  const startFlyIn = useCallback(
    (card, idx) => {
      if (!card?.workshopId || flyInRef.current.active) return;
      if (reducedMotion) {
        onOpenWorkshop(card.workshopId);
        return;
      }
      setIsFlyingIn(true);
      flyInRef.current = {
        active: true,
        targetIndex: idx,
        workshopId: card.workshopId,
        startTime: performance.now(),
        captured: false,
        navigated: false,
      };
    },
    [onOpenWorkshop, reducedMotion]
  );

  function rotateByStep(dir) {
    if (flyInRef.current.active) return;
    markUserInput();
    const step = (Math.PI * 2) / Math.max(1, cards.length);
    rotationRef.current.targetY += dir * step;
  }

  function focusCardAtIndex(idx) {
    if (flyInRef.current.active || !cards[idx]) return;
    markUserInput();
    const positions = computeFibonacciSpherePoints(cards.length, SPHERE_RADIUS);
    const pos = positions[idx];
    if (pos) {
      const twoPi = Math.PI * 2;
      const desiredY = -Math.atan2(pos.x, pos.z);
      const curMod = ((rotationRef.current.targetY % twoPi) + twoPi) % twoPi;
      const desMod = ((desiredY % twoPi) + twoPi) % twoPi;
      let diff = desMod - curMod;
      if (diff > Math.PI) diff -= twoPi;
      if (diff < -Math.PI) diff += twoPi;
      rotationRef.current.targetY += diff;
      rotationRef.current.targetX = Math.atan2(pos.y, Math.hypot(pos.x, pos.z));
    }
  }

  function handlePointerDown(e) {
    if (flyInRef.current.active) return;
    if (e.target.closest("button, a")) return;
    draggingRef.current = true;
    lastInputTimeRef.current = performance.now();
    dragStartRef.current = {
      x: e.clientX,
      y: e.clientY,
      startRotY: rotationRef.current.targetY,
      startRotX: rotationRef.current.targetX,
      moved: 0,
    };
  }

  function handlePointerMove(e) {
    if (!draggingRef.current || flyInRef.current.active) return;
    const dx = e.clientX - dragStartRef.current.x;
    const dy = e.clientY - dragStartRef.current.y;
    dragStartRef.current.moved = Math.max(dragStartRef.current.moved, Math.hypot(dx, dy));
    if (dragStartRef.current.moved > 6) {
      markUserInput();
    }
    rotationRef.current.targetY = dragStartRef.current.startRotY + dx * 0.0065;
    rotationRef.current.targetX = THREE.MathUtils.clamp(
      dragStartRef.current.startRotX + dy * 0.0035,
      -0.8,
      0.8
    );
  }

  function handlePointerUp() {
    if (draggingRef.current) {
      draggingRef.current = false;
      lastInputTimeRef.current = performance.now();
    }
  }

  function handleWheel(e) {
    if (flyInRef.current.active) return;
    markUserInput();
    const delta = Math.abs(e.deltaX) > Math.abs(e.deltaY) ? e.deltaX : e.deltaY;
    rotationRef.current.targetY += delta * 0.0022;
  }

  function handleKeyDown(e) {
    if (flyInRef.current.active) return;
    if (e.key === "ArrowLeft") {
      e.preventDefault();
      rotateByStep(1);
    } else if (e.key === "ArrowRight") {
      e.preventDefault();
      rotateByStep(-1);
    } else if (e.key === "Enter" && focusedCard?.workshopId) {
      e.preventDefault();
      startFlyIn(focusedCard, safeIdx);
    }
  }

  function handleCardClick(card, idx) {
    // Ignore drags; decorative cards do nothing on click
    if (dragStartRef.current.moved > 6) return;
    if (!card?.workshopId) return;
    startFlyIn(card, idx);
  }

  return (
    <section
      className={`${className}${isFlyingIn ? " is-flying-in" : ""}`}
      aria-label="Interactive 3D workshop gallery. Drag, scroll, or use ArrowLeft and ArrowRight to rotate. Press Enter on a focused workshop to open it."
      tabIndex={0}
      onPointerDown={handlePointerDown}
      onPointerMove={handlePointerMove}
      onPointerUp={handlePointerUp}
      onPointerCancel={handlePointerUp}
      onPointerLeave={handlePointerUp}
      onWheel={handleWheel}
      onKeyDown={handleKeyDown}
    >
      <div className="gallery-hero-topbar">{overlayControls}</div>

      {fixedTitle || focusedCard ? (
        <div className="gallery-title-overlay" aria-live="polite">
          <h2 className="gallery-outlined-title">{fixedTitle || focusedCard.title}</h2>
        </div>
      ) : null}

      <div className="gallery-canvas-wrap">
        <Canvas
          camera={{ position: [0, 0, 11.6], fov: 46 }}
          dpr={[1, 2]}
          frameloop={isTabVisible ? "always" : "never"}
          gl={{ antialias: true, powerPreference: "high-performance" }}
        >
          <GallerySceneContent
            cards={cards}
            focusedIndex={safeIdx}
            onFocusChange={setFocusedIndex}
            rotationRef={rotationRef}
            draggingRef={draggingRef}
            lastInputTimeRef={lastInputTimeRef}
            flyInRef={flyInRef}
            pullBackRef={pullBackRef}
            reducedMotion={reducedMotion}
            onCardClick={handleCardClick}
            onFlyInComplete={onOpenWorkshop}
            transitionVersion={transitionVersion}
            transitionDirection={transitionDirection}
          />
        </Canvas>
      </div>

      <div className="gallery-bottom-caption">
        {!hideDragHint ? (
          <div className={`gallery-drag-hint ${hasInteracted ? "is-hidden" : ""}`}>
            <PixelHandCursor direction="left" />
            <span>Drag, scroll, or use arrow keys</span>
            <PixelHandCursor direction="right" />
          </div>
        ) : null}

        <span className="gallery-byline">BY EventScribe</span>

        {!fixedTitle && focusedCard?.dateText ? (
          <span className="gallery-focused-date">{focusedCard.dateText}</span>
        ) : null}

        {/* Keyboard-accessible card controls with individual aria-labels and visible focus rings */}
        <nav className="gallery-a11y-dots" aria-label="Workshop gallery cards">
          {cards.map((card, idx) => {
            const label = card.workshopId
              ? `${card.title}, ${card.dateText}${card.venueText ? `, ${card.venueText}` : ""}. ${
                  idx === safeIdx ? "Focused card, activate to open workshop." : "Activate to focus."
                }`
              : `Decorative preview card: ${card.title}`;
            return (
              <button
                key={card.id}
                type="button"
                className={`gallery-a11y-dot${idx === safeIdx ? " is-active" : ""}`}
                aria-label={label}
                aria-current={idx === safeIdx ? "true" : undefined}
                onClick={() => {
                  if (idx === safeIdx && card.workshopId) {
                    startFlyIn(card, idx);
                  } else {
                    focusCardAtIndex(idx);
                  }
                }}
              />
            );
          })}
        </nav>
      </div>
    </section>
  );
}
