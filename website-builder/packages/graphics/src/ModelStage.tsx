import { Environment, Float, Lightformer, OrbitControls } from "@react-three/drei";
import { useFrame } from "@react-three/fiber";
import { useEffect, useMemo, useRef, type MutableRefObject } from "react";
import * as THREE from "three";
import { usePrefersReducedMotion } from "./capability";
import { useDisposable } from "./dispose";
import { FallbackSurface } from "./FallbackSurface";
import { LIGHTING_PRESETS, Lighting } from "./Lighting";
import { usePointerParallax } from "./motion";
import { PostFX } from "./PostFX";
import { SafeCanvas } from "./SafeCanvas";
import { wavesFragmentShader, wavesVertexShader } from "./shaders";
import type { ColorTriple, ModelPreset } from "./types";

export interface ModelStageProps {
  model?: ModelPreset;
  colors: ColorTriple;
  accent?: string;
  bloom?: number;
  grain?: number;
  interactive?: boolean;
  autoRotate?: boolean;
  focus?: number;
  variantIndex?: number;
  className?: string;
  fallbackLabel?: string;
}

/** Resolved, hue-shifted palette shared by every model. */
interface StagePalette {
  dark: THREE.Color;
  mid: THREE.Color;
  light: THREE.Color;
  accent: THREE.Color;
}

interface ModelProps {
  palette: StagePalette;
  variant: number;
  /** Eased 0..1 focus value, written every frame by the stage. */
  focus: MutableRefObject<number>;
  animate: boolean;
}

const clamp = (v: number, lo: number, hi: number): number =>
  Number.isFinite(v) ? Math.min(hi, Math.max(lo, v)) : lo;

function safeColor(hex: string, fallback: string): THREE.Color {
  const c = new THREE.Color(fallback);
  if (/^#?([0-9a-f]{3}|[0-9a-f]{6})$/i.test(hex.trim())) {
    c.set(hex.trim().startsWith("#") ? hex.trim() : `#${hex.trim()}`);
  } else {
    try {
      c.setStyle(hex);
    } catch {
      /* keep fallback */
    }
  }
  return c;
}

function usePalette(colors: ColorTriple, accent: string, variant: number): StagePalette {
  const [a, b, c] = colors;
  return useMemo(() => {
    // Alternate the direction of the hue nudge so neighbouring tabs differ.
    const step = Math.ceil(variant / 2) * 0.035 * (variant % 2 === 0 ? -1 : 1);
    const shift = (col: THREE.Color): THREE.Color => (variant === 0 ? col : col.offsetHSL(step, 0, 0));
    return {
      dark: shift(safeColor(a, "#0b1020")),
      mid: shift(safeColor(b, "#3a4a8c")),
      light: shift(safeColor(c, "#c9d6ff")),
      accent: shift(safeColor(accent, c)),
    };
  }, [a, b, c, accent, variant]);
}

/* ------------------------------------------------------------------ orb */

interface WobbleUniforms {
  uWobbleTime: THREE.IUniform<number>;
  uWobbleAmp: THREE.IUniform<number>;
}

function Orb({ palette, variant, focus, animate }: ModelProps): JSX.Element {
  const detail = 18 + (variant % 3) * 4;
  const geometry = useDisposable(() => new THREE.IcosahedronGeometry(1, detail), [detail]);
  const wobble = useMemo<WobbleUniforms>(
    () => ({ uWobbleTime: { value: 0 }, uWobbleAmp: { value: 0.07 } }),
    [],
  );
  const material = useDisposable(() => {
    const m = new THREE.MeshPhysicalMaterial({
      metalness: 0.05,
      roughness: 0.12,
      transmission: 0.72,
      thickness: 1.4,
      ior: 1.45,
      clearcoat: 1,
      clearcoatRoughness: 0.06,
      iridescence: 0.35,
      iridescenceIOR: 1.3,
      attenuationDistance: 2.2,
      emissiveIntensity: 0.08,
    });
    m.onBeforeCompile = (shader) => {
      shader.uniforms.uWobbleTime = wobble.uWobbleTime;
      shader.uniforms.uWobbleAmp = wobble.uWobbleAmp;
      shader.vertexShader = shader.vertexShader
        .replace(
          "#include <common>",
          "#include <common>\nuniform float uWobbleTime;\nuniform float uWobbleAmp;",
        )
        .replace(
          "#include <begin_vertex>",
          [
            "#include <begin_vertex>",
            "float wsbWob = sin(position.x * 2.3 + uWobbleTime * 1.3) * sin(position.y * 2.1 + uWobbleTime * 1.1) * sin(position.z * 2.6 + uWobbleTime * 0.9);",
            "wsbWob += 0.5 * sin(position.y * 4.7 - uWobbleTime * 1.7);",
            "transformed += normal * wsbWob * uWobbleAmp;",
          ].join("\n"),
        );
    };
    m.customProgramCacheKey = () => "wsb-orb-wobble";
    return m;
  }, [wobble]);

  useEffect(() => {
    material.color.copy(palette.light).lerp(palette.mid, 0.35);
    material.attenuationColor.copy(palette.mid);
    material.emissive.copy(palette.accent);
    material.sheenColor.copy(palette.accent);
  }, [material, palette]);

  useFrame((_, delta) => {
    if (animate) wobble.uWobbleTime.value += Math.min(delta, 0.1);
    const f = focus.current;
    wobble.uWobbleAmp.value = 0.06 + f * 0.05;
    material.emissiveIntensity = 0.06 + f * 0.55;
  });

  return <mesh geometry={geometry} material={material} />;
}

/* ---------------------------------------------------------------- torus */

const KNOT_PQ: ReadonlyArray<readonly [number, number]> = [
  [2, 3],
  [3, 4],
  [2, 5],
  [3, 5],
];

function TorusKnot({ palette, variant, focus }: ModelProps): JSX.Element {
  const pq = KNOT_PQ[variant % KNOT_PQ.length] ?? [2, 3];
  const [p, q] = pq;
  const geometry = useDisposable(
    () => new THREE.TorusKnotGeometry(0.72, 0.24, 260, 36, p, q),
    [p, q],
  );
  const material = useDisposable(
    () =>
      new THREE.MeshPhysicalMaterial({
        metalness: 0.9,
        roughness: 0.2,
        clearcoat: 0.6,
        clearcoatRoughness: 0.15,
        iridescence: 1,
        iridescenceIOR: 1.35,
        iridescenceThicknessRange: [120, 480],
        emissiveIntensity: 0.05,
      }),
    [],
  );

  useEffect(() => {
    material.color.copy(palette.mid).lerp(palette.light, 0.4);
    material.emissive.copy(palette.accent);
  }, [material, palette]);

  useFrame(() => {
    material.emissiveIntensity = 0.04 + focus.current * 0.5;
  });

  return <mesh geometry={geometry} material={material} />;
}

/* -------------------------------------------------------------- crystal */

function Crystal({ palette, variant, focus }: ModelProps): JSX.Element {
  const kind = variant % 3;
  const geometry = useDisposable((): THREE.BufferGeometry => {
    if (kind === 1) return new THREE.DodecahedronGeometry(1.05, 0);
    if (kind === 2) return new THREE.OctahedronGeometry(1.15, 1);
    return new THREE.OctahedronGeometry(1.2, 0);
  }, [kind]);
  const material = useDisposable(
    () =>
      new THREE.MeshPhysicalMaterial({
        flatShading: true,
        metalness: 0,
        roughness: 0.04,
        transmission: 0.92,
        thickness: 1.6,
        ior: 2.1,
        clearcoat: 1,
        clearcoatRoughness: 0.02,
        iridescence: 0.45,
        iridescenceIOR: 1.5,
        specularIntensity: 1,
        attenuationDistance: 1.8,
        emissiveIntensity: 0.05,
      }),
    [],
  );

  useEffect(() => {
    material.color.copy(palette.light);
    material.attenuationColor.copy(palette.mid);
    material.specularColor.copy(palette.light);
    material.emissive.copy(palette.accent);
  }, [material, palette]);

  useFrame(() => {
    material.emissiveIntensity = 0.05 + focus.current * 0.6;
  });

  return <mesh geometry={geometry} material={material} scale={[1, 1.25, 1]} />;
}

/* ---------------------------------------------------------------- waves */

interface WavesUniforms {
  [uniform: string]: THREE.IUniform;
  uTime: THREE.IUniform<number>;
  uAmplitude: THREE.IUniform<number>;
  uFrequency: THREE.IUniform<number>;
  uFocus: THREE.IUniform<number>;
  uColorA: THREE.IUniform<THREE.Color>;
  uColorB: THREE.IUniform<THREE.Color>;
  uColorC: THREE.IUniform<THREE.Color>;
  uAccent: THREE.IUniform<THREE.Color>;
}

function Waves({ palette, variant, focus, animate }: ModelProps): JSX.Element {
  const segments = 150 + (variant % 3) * 25;
  const geometry = useDisposable(
    () => new THREE.PlaneGeometry(4.4, 4.4, segments, segments),
    [segments],
  );
  const material = useDisposable(() => {
    const uniforms: WavesUniforms = {
      uTime: { value: 0 },
      uAmplitude: { value: 0.22 },
      uFrequency: { value: 2.2 },
      uFocus: { value: 0 },
      uColorA: { value: new THREE.Color() },
      uColorB: { value: new THREE.Color() },
      uColorC: { value: new THREE.Color() },
      uAccent: { value: new THREE.Color() },
    };
    return new THREE.ShaderMaterial({
      uniforms,
      vertexShader: wavesVertexShader,
      fragmentShader: wavesFragmentShader,
      transparent: true,
      side: THREE.DoubleSide,
      toneMapped: false,
    });
  }, []);
  const uniforms = material.uniforms as WavesUniforms;

  useEffect(() => {
    uniforms.uColorA.value.copy(palette.dark);
    uniforms.uColorB.value.copy(palette.mid);
    uniforms.uColorC.value.copy(palette.light);
    uniforms.uAccent.value.copy(palette.accent);
    uniforms.uFrequency.value = 2.0 + (variant % 4) * 0.35;
  }, [uniforms, palette, variant]);

  useFrame((_, delta) => {
    if (animate) uniforms.uTime.value += Math.min(delta, 0.1);
    uniforms.uFocus.value = focus.current;
  });

  return (
    <mesh
      geometry={geometry}
      material={material}
      rotation={[-Math.PI / 2 + 0.45, 0, 0]}
      position={[0, -0.25, 0]}
    />
  );
}

const MODEL_COMPONENTS: Record<ModelPreset, (props: ModelProps) => JSX.Element> = {
  orb: Orb,
  torus: TorusKnot,
  crystal: Crystal,
  waves: Waves,
};

const LIGHTING_FOR_MODEL: Record<ModelPreset, keyof typeof LIGHTING_PRESETS> = {
  orb: "studio",
  torus: "rim",
  crystal: "studio",
  waves: "dusk",
};

/* ---------------------------------------------------------------- scene */

interface StageSceneProps {
  model: ModelPreset;
  colors: ColorTriple;
  accent: string;
  bloom: number;
  grain: number;
  interactive: boolean;
  autoRotate: boolean;
  focus: number;
  variantIndex: number;
  reducedMotion: boolean;
}

function StageScene({
  model,
  colors,
  accent,
  bloom,
  grain,
  interactive,
  autoRotate,
  focus,
  variantIndex,
  reducedMotion,
}: StageSceneProps): JSX.Element {
  const palette = usePalette(colors, accent, variantIndex);
  const pointer = usePointerParallax();
  const tiltRef = useRef<THREE.Group>(null);
  const spinRef = useRef<THREE.Group>(null);
  const focusGroupRef = useRef<THREE.Group>(null);
  const easedFocus = useRef(focus);
  const animate = !reducedMotion;
  const spinBias = variantIndex * 0.6;

  useFrame((_, rawDelta) => {
    const delta = Math.min(rawDelta, 0.1);
    const ease = (rate: number): number => (reducedMotion ? 1 : 1 - Math.exp(-delta * rate));

    easedFocus.current += (focus - easedFocus.current) * ease(5);

    const focusGroup = focusGroupRef.current;
    if (focusGroup) focusGroup.scale.setScalar(1 + easedFocus.current * 0.12);

    const spin = spinRef.current;
    if (spin && autoRotate && animate) {
      spin.rotation.y += delta * (model === "waves" ? 0.12 : 0.3);
    }

    const tilt = tiltRef.current;
    if (tilt) {
      const p = reducedMotion ? { x: 0, y: 0 } : pointer.current;
      const k = ease(3);
      tilt.rotation.x += (-p.y * 0.16 - tilt.rotation.x) * k;
      tilt.rotation.y += (p.x * 0.24 - tilt.rotation.y) * k;
    }
  });

  const Model = MODEL_COMPONENTS[model] ?? Orb;
  const accentHex = `#${palette.accent.getHexString()}`;
  const midHex = `#${palette.mid.getHexString()}`;
  const lightHex = `#${palette.light.getHexString()}`;

  return (
    <>
      <Lighting preset={LIGHTING_FOR_MODEL[model] ?? "studio"} accent={accentHex} />
      <Environment resolution={256}>
        <Lightformer
          form="rect"
          intensity={2.4}
          color="#ffffff"
          position={[0, 3.5, -4]}
          scale={[9, 2.5, 1]}
          target={[0, 0, 0]}
        />
        <Lightformer
          form="ring"
          intensity={2.2}
          color={accentHex}
          position={[-4.5, 0.5, 2]}
          scale={3}
          target={[0, 0, 0]}
        />
        <Lightformer
          form="rect"
          intensity={1.6}
          color={midHex}
          position={[4.5, -1, 1]}
          scale={[3, 6, 1]}
          target={[0, 0, 0]}
        />
        <Lightformer
          form="circle"
          intensity={3}
          color={lightHex}
          position={[0, 6, 1]}
          scale={4}
          target={[0, 0, 0]}
        />
      </Environment>

      <group ref={tiltRef}>
        <Float
          enabled={animate}
          speed={1.3}
          rotationIntensity={model === "waves" ? 0.15 : 0.45}
          floatIntensity={model === "waves" ? 0.25 : 0.6}
          floatingRange={[-0.08, 0.08]}
        >
          <group ref={spinRef} rotation={[0, spinBias, 0]}>
            <group ref={focusGroupRef}>
              <Model palette={palette} variant={variantIndex} focus={easedFocus} animate={animate} />
            </group>
          </group>
        </Float>
      </group>

      {interactive ? (
        <OrbitControls
          enableZoom={false}
          enablePan={false}
          enableDamping
          dampingFactor={0.08}
          rotateSpeed={0.6}
        />
      ) : null}

      {bloom > 0 ? <PostFX bloom={bloom} grain={grain} /> : null}
    </>
  );
}

/** A lit, post-processed hero object (orb / torus knot / crystal / waves). */
export function ModelStage({
  model = "orb",
  colors,
  accent,
  bloom = 0.6,
  grain = 0.06,
  interactive = false,
  autoRotate,
  focus = 0,
  variantIndex = 0,
  className,
  fallbackLabel,
}: ModelStageProps): JSX.Element {
  const reducedMotion = usePrefersReducedMotion();
  const resolvedAutoRotate = reducedMotion ? false : (autoRotate ?? true);
  const variant = Number.isFinite(variantIndex) ? Math.max(0, Math.floor(variantIndex)) : 0;
  const fallback = <FallbackSurface variant="object" colors={colors} label={fallbackLabel} />;

  return (
    <SafeCanvas
      className={className}
      fallback={fallback}
      interactive={interactive}
      ariaLabel={fallbackLabel}
      camera={{ position: [0, 0, 4.6], fov: 38 }}
    >
      <StageScene
        model={model}
        colors={colors}
        accent={accent ?? colors[2]}
        bloom={clamp(bloom, 0, 2)}
        grain={clamp(grain, 0, 0.5)}
        interactive={interactive}
        autoRotate={resolvedAutoRotate}
        focus={clamp(focus, 0, 1)}
        variantIndex={variant}
        reducedMotion={reducedMotion}
      />
    </SafeCanvas>
  );
}
