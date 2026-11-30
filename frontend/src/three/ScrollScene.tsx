/**
 * ScrollScene — 3D scroll-driven animation for Marginalia landing page.
 *
 * Four acts tied to scroll progress (0 → 1):
 *   1. The Archive (0–0.25):  stacked papers peel off ONE BY ONE
 *   2. The Extraction (0.25–0.5): pages fan out, chunks lift off
 *   3. The Search (0.5–0.75): question appears, relevant pages gather
 *   4. The Insight (0.75–1.0): answer card assembles, scene closes
 *
 * Scroll runway: 800vh for a slow, comfortable pace.
 * Damped progress for silky-smooth transitions.
 */

import { useRef, useMemo, useEffect, useState } from "react";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { Text } from "@react-three/drei";
import * as THREE from "three";
import "./ScrollScene.css";

// ── Easing helper ────────────────────────────
function easeInOutCubic(t: number): number {
  return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
}

function clamp01(v: number): number {
  return Math.max(0, Math.min(1, v));
}

// ── Damped scroll tracking ───────────────────
function useScrollProgress(): number {
  const rawRef = useRef(0);
  const dampedRef = useRef(0);
  const [progress, setProgress] = useState(0);

  useEffect(() => {
    const heroEl = document.querySelector(".scroll-hero") as HTMLElement | null;
    if (!heroEl) return;

    let ticking = false;
    const onScroll = () => {
      if (ticking) return;
      ticking = true;
      requestAnimationFrame(() => {
        const rect = heroEl.getBoundingClientRect();
        const total = heroEl.offsetHeight - window.innerHeight;
        const scrolled = -rect.top;
        rawRef.current = Math.max(0, Math.min(1, scrolled / total));
        ticking = false;
      });
    };

    window.addEventListener("scroll", onScroll, { passive: true });
    onScroll();
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  // Smooth damping — lerp toward raw at ~6% per frame
  useEffect(() => {
    let frameId: number;
    const tick = () => {
      dampedRef.current += (rawRef.current - dampedRef.current) * 0.06;
      if (Math.abs(rawRef.current - dampedRef.current) < 0.0005) {
        dampedRef.current = rawRef.current;
      }
      setProgress(dampedRef.current);
      frameId = requestAnimationFrame(tick);
    };
    frameId = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frameId);
  }, []);

  return progress;
}

// ── Paper sheet ──────────────────────────────
function PaperSheet({
  index,
  total,
  progress,
}: {
  index: number;
  total: number;
  progress: number;
}) {
  const meshRef = useRef<THREE.Mesh>(null);

  // Alternating parchment + terracotta
  const baseColor = index % 2 === 0 ? "#E2D5BF" : "#C0592E";
  const material = useMemo(
    () =>
      new THREE.MeshStandardMaterial({
        color: new THREE.Color(baseColor),
        roughness: 0.75,
        metalness: 0.0,
        side: THREE.DoubleSide,
      }),
    [index]
  );

  // Store target positions to avoid reading own mutated state
  const target = useRef({ x: 0, y: 0, z: 0, rx: 0, ry: 0, rz: 0, s: 1 });

  useFrame(() => {
    if (!meshRef.current) return;
    const mesh = meshRef.current;
    const mat = mesh.material as THREE.MeshStandardMaterial;
    const normalIndex = index / total; // 0..1 normalized

    // Stagger: each paper has its own "trigger" offset
    const stagger = normalIndex * 0.15; // spread over 15% of act time

    if (progress < 0.25) {
      // ═══ Act 1: Papers peel off ONE BY ONE from the stack ═══
      // Each paper waits for its turn based on stagger
      const actProgress = progress / 0.25;
      const paperT = clamp01((actProgress - stagger) / (1 - stagger));
      const eased = easeInOutCubic(paperT);

      const stackY = (index - total / 2) * 0.03; // tight stack
      const spreadY = (index - total / 2) * 0.35; // spread out

      target.current.x = 0;
      target.current.y = THREE.MathUtils.lerp(stackY, spreadY, eased);
      target.current.z = Math.sin(eased * Math.PI) * 0.3; // arc forward then back
      target.current.rx = 0;
      target.current.rz = eased * (index - total / 2) * 0.03;
      target.current.s = 1;

      mat.color.set(baseColor);
      mat.opacity = 1;
      mat.transparent = false;
      mesh.visible = true;
    } else if (progress < 0.5) {
      // ═══ Act 2: Pages fan out into 3D orbit ═══
      const actProgress = (progress - 0.25) / 0.25;
      const eased = easeInOutCubic(actProgress);
      const angle = normalIndex * Math.PI * 2 + eased * Math.PI * 0.5;
      const radius = 1.2 + eased * 2;

      target.current.x = Math.cos(angle) * radius * eased;
      target.current.y = (index - total / 2) * 0.35 * (1 - eased * 0.3) + Math.sin(angle) * 0.5 * eased;
      target.current.z = Math.sin(angle) * radius * 0.4 * eased;
      target.current.rx = eased * 0.2;
      target.current.rz = eased * normalIndex * 0.3;
      target.current.s = 1 - eased * 0.15;

      mat.color.set(baseColor);
      mat.opacity = 1;
      mat.transparent = false;
      mesh.visible = true;
    } else if (progress < 0.75) {
      // ═══ Act 3: Relevant pages (every 3rd) pull in, others fade ═══
      const actProgress = (progress - 0.5) / 0.25;
      const eased = easeInOutCubic(actProgress);
      const angle = normalIndex * Math.PI * 2 + Math.PI * 0.5 + eased * Math.PI;
      const isRelevant = index % 3 === 0;

      if (isRelevant) {
        const radius = 2.5 - eased * 1.5;
        target.current.x = Math.cos(angle) * radius;
        target.current.y = Math.sin(angle * 0.5) * 0.6;
        target.current.z = Math.sin(angle) * radius * 0.3;
        target.current.rz = angle * 0.05;
        target.current.s = 0.85 + eased * 0.15;

        mat.color.lerp(new THREE.Color("#C0592E"), eased * 0.08);
        mat.opacity = 1;
        mat.transparent = false;
      } else {
        const radius = 3.2 + eased * 1.5;
        target.current.x = Math.cos(angle) * radius;
        target.current.y = Math.sin(angle * 0.7) * 0.8;
        target.current.z = Math.sin(angle) * radius * 0.3;
        target.current.rz = angle * 0.1;
        target.current.s = 0.85 - eased * 0.2;

        mat.opacity = 1 - eased * 0.7;
        mat.transparent = true;
      }
      mesh.visible = mat.opacity > 0.05;
    } else {
      // ═══ Act 4: Relevant pages assemble into answer card, scene closes ═══
      const actProgress = (progress - 0.75) / 0.25;
      const eased = easeInOutCubic(actProgress);
      const isRelevant = index % 3 === 0;

      if (isRelevant) {
        const slot = Math.floor(index / 3);
        const totalSlots = Math.ceil(total / 3);
        const cardY = (totalSlots / 2 - slot) * 0.45;

        target.current.x = THREE.MathUtils.lerp(target.current.x, 0, eased);
        target.current.y = THREE.MathUtils.lerp(target.current.y, cardY, eased);
        target.current.z = THREE.MathUtils.lerp(target.current.z, 0, eased);
        target.current.rz = THREE.MathUtils.lerp(target.current.rz, 0, eased);
        target.current.s = 1;

        mat.color.set("#C0592E");
        mat.opacity = 1;
        mat.transparent = false;
        mesh.visible = true;
      } else {
        mat.opacity = Math.max(0, 0.3 - eased);
        mat.transparent = true;
        mesh.visible = mat.opacity > 0.01;
      }
    }

    // Smooth lerp to target
    const lerpRate = 0.12;
    mesh.position.x += (target.current.x - mesh.position.x) * lerpRate;
    mesh.position.y += (target.current.y - mesh.position.y) * lerpRate;
    mesh.position.z += (target.current.z - mesh.position.z) * lerpRate;
    mesh.rotation.x += (target.current.rx - mesh.rotation.x) * lerpRate;
    mesh.rotation.z += (target.current.rz - mesh.rotation.z) * lerpRate;
    const s = mesh.scale.x + (target.current.s - mesh.scale.x) * lerpRate;
    mesh.scale.setScalar(s);
  });

  return (
    <mesh ref={meshRef} material={material}>
      <boxGeometry args={[2.4, 0.01, 3.2]} />
    </mesh>
  );
}

// ── Text chunk (floating rectangle) ──────────
function TextChunk({
  index,
  total,
  progress,
}: {
  index: number;
  total: number;
  progress: number;
}) {
  const meshRef = useRef<THREE.Mesh>(null);
  const target = useRef({ x: 0, y: 0, z: 0 });

  const material = useMemo(
    () =>
      new THREE.MeshStandardMaterial({
        color: new THREE.Color("#D8D2C8"),
        roughness: 0.95,
        metalness: 0.0,
        transparent: true,
        opacity: 0,
      }),
    []
  );

  useFrame(() => {
    if (!meshRef.current) return;
    const mesh = meshRef.current;
    const normalIndex = index / total;

    if (progress < 0.25) {
      mesh.visible = false;
      return;
    }

    mesh.visible = true;

    if (progress < 0.5) {
      // Act 2: chunks appear and lift off
      const t = easeInOutCubic((progress - 0.25) / 0.25);
      const angle = normalIndex * Math.PI * 2;
      target.current.x = Math.cos(angle) * (1 + t * 2);
      target.current.y = t * 2 + (index % 3) * 0.3;
      target.current.z = Math.sin(angle) * 0.8;
      material.opacity = t * 0.8;
      mesh.scale.set(0.6, 0.02, 0.4);
    } else if (progress < 0.75) {
      // Act 3: orbit question
      const t = easeInOutCubic((progress - 0.5) / 0.25);
      const angle = normalIndex * Math.PI * 2 + t * Math.PI * 1.5;
      const isRelevant = index % 4 === 0;
      const radius = isRelevant ? 1.5 - t * 0.8 : 2 + t * 1;

      target.current.x = Math.cos(angle) * radius;
      target.current.y = Math.sin(angle * 0.7) * 1.2;
      target.current.z = Math.sin(angle) * radius * 0.3;

      if (isRelevant) {
        material.color.set("#C0592E");
        material.opacity = 0.7 + t * 0.3;
      } else {
        material.color.set("#D8D2C8");
        material.opacity = Math.max(0, 0.6 - t * 0.5);
      }
    } else {
      // Act 4: fade out
      const t = easeInOutCubic((progress - 0.75) / 0.25);
      material.opacity = Math.max(0, 0.8 - t * 1.2);
      if (material.opacity < 0.01) mesh.visible = false;
    }

    // Smooth lerp
    mesh.position.x += (target.current.x - mesh.position.x) * 0.1;
    mesh.position.y += (target.current.y - mesh.position.y) * 0.1;
    mesh.position.z += (target.current.z - mesh.position.z) * 0.1;
  });

  return (
    <mesh ref={meshRef} material={material}>
      <boxGeometry args={[0.6, 0.015, 0.4]} />
    </mesh>
  );
}

// ── Question text ────────────────────────────
function QuestionText({ progress }: { progress: number }) {
  const ref = useRef<any>(null);

  useFrame(() => {
    if (!ref.current) return;
    if (progress >= 0.45 && progress < 0.85) {
      const t = Math.min(1, (progress - 0.45) / 0.1);
      ref.current.fillOpacity = t;
      ref.current.position.y = 0;
      ref.current.position.z = 1;
    } else {
      ref.current.fillOpacity = 0;
    }
  });

  return (
    <Text
      ref={ref}
      fontSize={0.2}
      color="#2C2825"
      anchorX="center"
      anchorY="middle"
      maxWidth={4}
      textAlign="center"
    >
      What are the main arguments for...?
    </Text>
  );
}

// ── Citation tag ─────────────────────────────
function CitationTag({ progress }: { progress: number }) {
  const ref = useRef<any>(null);

  useFrame(() => {
    if (!ref.current) return;
    if (progress >= 0.8) {
      const t = Math.min(1, (progress - 0.8) / 0.1);
      ref.current.fillOpacity = t;
      ref.current.position.set(0.8, -0.2, 0.5);
    } else {
      ref.current.fillOpacity = 0;
    }
  });

  return (
    <Text
      ref={ref}
      fontSize={0.1}
      color="#C0592E"
      anchorX="left"
      anchorY="middle"
    >
      [Source: lecture_notes.pdf, p. 12]
    </Text>
  );
}

// ── Camera controller ────────────────────────
function CameraRig({ progress }: { progress: number }) {
  const { camera } = useThree();
  const target = useRef({ x: 0, y: 2, z: 6 });

  useFrame(() => {
    if (progress < 0.25) {
      // Push in toward the stack
      const t = easeInOutCubic(progress / 0.25);
      target.current.x = 0;
      target.current.y = 2 - t * 1;
      target.current.z = 6 - t * 2;
    } else if (progress < 0.5) {
      // Orbit slightly
      const t = easeInOutCubic((progress - 0.25) / 0.25);
      target.current.x = Math.sin(t * 0.5) * 2;
      target.current.y = 1 + t * 0.5;
      target.current.z = 4 - t;
    } else if (progress < 0.75) {
      // Center on question
      const t = easeInOutCubic((progress - 0.5) / 0.25);
      target.current.x = THREE.MathUtils.lerp(target.current.x, 0, t);
      target.current.y = THREE.MathUtils.lerp(target.current.y, 1, t);
      target.current.z = THREE.MathUtils.lerp(target.current.z, 4, t);
    } else {
      // Pull back to reveal final card
      const t = easeInOutCubic((progress - 0.75) / 0.25);
      target.current.x = 0;
      target.current.y = 0.5 + t * 0.5;
      target.current.z = 4 + t * 2;
    }

    // Smooth camera follow
    const rate = 0.06;
    camera.position.x += (target.current.x - camera.position.x) * rate;
    camera.position.y += (target.current.y - camera.position.y) * rate;
    camera.position.z += (target.current.z - camera.position.z) * rate;
    camera.lookAt(0, 0, 0);
  });

  return null;
}

// ── Scroll overlay text ──────────────────────
function ScrollOverlay({ progress }: { progress: number }) {
  const getActiveSection = () => {
    if (progress < 0.18) return 0;
    if (progress < 0.42) return 1;
    if (progress < 0.68) return 2;
    if (progress < 0.93) return 3;
    return 4;
  };

  const section = getActiveSection();

  const copy = [
    {
      heading: "Your research papers, searchable.",
      sub: "Drop your PDFs. Ask anything.",
    },
    {
      heading: "Every page, indexed.",
      sub: "Text is extracted page by page and split into searchable passages.",
    },
    {
      heading: "Relevant passages found.",
      sub: "Keyword and semantic search work together to find what matters.",
    },
    {
      heading: "Cited answers assembled.",
      sub: "Every claim points back to a file and page number.",
    },
  ];

  if (section >= copy.length) return null;
  const { heading, sub } = copy[section];

  return (
    <div className="scroll-overlay" role="presentation">
      <div className="scroll-overlay-text" key={section}>
        <h2>{heading}</h2>
        <p>{sub}</p>
        {section === 0 && (
          <a href="/register" className="btn btn-primary btn-lg scroll-cta">
            Start reading smarter
          </a>
        )}
      </div>
    </div>
  );
}

// ── Main scene ───────────────────────────────
export default function ScrollScene() {
  const progress = useScrollProgress();
  const paperCount = 12;
  const chunkCount = 16;

  return (
    <div className="scene-sticky-stage">
      <div className="scene-canvas-wrapper">
        <Canvas
          dpr={Math.min(window.devicePixelRatio, 1.5)}
          camera={{ position: [0, 2, 6], fov: 50 }}
          gl={{ antialias: true, alpha: true }}
          style={{ background: "transparent" }}
        >
          {/* Lighting — warm enough to show parchment tones */}
          <ambientLight intensity={1.0} color="#F7F3ED" />
          <directionalLight
            position={[5, 8, 3]}
            intensity={1.2}
            color="#FFF5E6"
          />
          <directionalLight
            position={[-3, 4, -2]}
            intensity={0.4}
            color="#F5E6D0"
          />

          {/* Papers */}
          {Array.from({ length: paperCount }, (_, i) => (
            <PaperSheet
              key={`p-${i}`}
              index={i}
              total={paperCount}
              progress={progress}
            />
          ))}

          {/* Chunks */}
          {Array.from({ length: chunkCount }, (_, i) => (
            <TextChunk
              key={`c-${i}`}
              index={i}
              total={chunkCount}
              progress={progress}
            />
          ))}

          {/* Question text */}
          <QuestionText progress={progress} />

          {/* Citation tag */}
          <CitationTag progress={progress} />

          {/* Camera */}
          <CameraRig progress={progress} />
        </Canvas>
      </div>

      <ScrollOverlay progress={progress} />
    </div>
  );
}
