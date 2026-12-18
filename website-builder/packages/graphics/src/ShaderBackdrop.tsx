import { useFrame } from "@react-three/fiber";
import { useEffect, useMemo } from "react";
import * as THREE from "three";
import { usePrefersReducedMotion } from "./capability";
import { useDisposable } from "./dispose";
import { FallbackSurface } from "./FallbackSurface";
import { usePointerParallax, useScrollProgress } from "./motion";
import { SafeCanvas } from "./SafeCanvas";
import { getBackdropShaders } from "./shaders";
import type { ColorTriple, ShaderPreset } from "./types";

export interface ShaderBackdropProps {
  preset?: ShaderPreset;
  colors: ColorTriple;
  intensity?: number;
  speed?: number;
  grain?: number;
  className?: string;
  fallbackLabel?: string;
}

const clamp = (v: number, lo: number, hi: number): number =>
  Number.isFinite(v) ? Math.min(hi, Math.max(lo, v)) : lo;

interface BackdropUniforms {
  [uniform: string]: THREE.IUniform;
  uTime: THREE.IUniform<number>;
  uResolution: THREE.IUniform<THREE.Vector2>;
  uPointer: THREE.IUniform<THREE.Vector2>;
  uScroll: THREE.IUniform<number>;
  uColorA: THREE.IUniform<THREE.Color>;
  uColorB: THREE.IUniform<THREE.Color>;
  uColorC: THREE.IUniform<THREE.Color>;
  uIntensity: THREE.IUniform<number>;
  uGrain: THREE.IUniform<number>;
}

interface BackdropSceneProps {
  preset: ShaderPreset;
  colors: ColorTriple;
  intensity: number;
  speed: number;
  grain: number;
}

function BackdropScene({ preset, colors, intensity, speed, grain }: BackdropSceneProps): JSX.Element {
  const reducedMotion = usePrefersReducedMotion();
  const pointer = usePointerParallax();
  const scroll = useScrollProgress();
  const drawingBuffer = useMemo(() => new THREE.Vector2(), []);

  const geometry = useDisposable(() => new THREE.PlaneGeometry(2, 2), []);
  const material = useDisposable(() => {
    const uniforms: BackdropUniforms = {
      uTime: { value: 0 },
      uResolution: { value: new THREE.Vector2(1, 1) },
      uPointer: { value: new THREE.Vector2(0, 0) },
      uScroll: { value: 0 },
      uColorA: { value: new THREE.Color() },
      uColorB: { value: new THREE.Color() },
      uColorC: { value: new THREE.Color() },
      uIntensity: { value: 0.6 },
      uGrain: { value: 0.08 },
    };
    const { vertexShader, fragmentShader } = getBackdropShaders(preset);
    return new THREE.ShaderMaterial({
      uniforms,
      vertexShader,
      fragmentShader,
      depthTest: false,
      depthWrite: false,
      toneMapped: false,
    });
  }, [preset]);

  const uniforms = material.uniforms as BackdropUniforms;

  const [colorA, colorB, colorC] = colors;
  useEffect(() => {
    uniforms.uColorA.value.set(colorA);
    uniforms.uColorB.value.set(colorB);
    uniforms.uColorC.value.set(colorC);
    uniforms.uIntensity.value = intensity;
    uniforms.uGrain.value = grain;
  }, [uniforms, colorA, colorB, colorC, intensity, grain]);

  useFrame((state, delta) => {
    const dt = Math.min(delta, 0.1);
    if (!reducedMotion) uniforms.uTime.value += dt * speed;

    state.gl.getDrawingBufferSize(drawingBuffer);
    uniforms.uResolution.value.copy(drawingBuffer);

    const target = pointer.current;
    const ease = reducedMotion ? 1 : 1 - Math.exp(-dt * 2.5);
    const p = uniforms.uPointer.value;
    if (reducedMotion) {
      p.set(0, 0);
    } else {
      p.x += (target.x - p.x) * ease;
      p.y += (target.y - p.y) * ease;
    }
    uniforms.uScroll.value += (scroll.current - uniforms.uScroll.value) * (reducedMotion ? 1 : ease);
  });

  return <mesh geometry={geometry} material={material} frustumCulled={false} />;
}

/** Full-bleed animated shader background with a 2D fallback. */
export function ShaderBackdrop({
  preset = "liquid",
  colors,
  intensity = 0.6,
  speed = 1,
  grain = 0.08,
  className,
  fallbackLabel,
}: ShaderBackdropProps): JSX.Element {
  const fallback = <FallbackSurface variant="backdrop" colors={colors} label={fallbackLabel} />;
  return (
    <SafeCanvas
      className={className}
      fallback={fallback}
      dpr={[1, 1.5]}
      ariaLabel={fallbackLabel}
    >
      <BackdropScene
        preset={preset}
        colors={colors}
        intensity={clamp(intensity, 0, 1)}
        speed={Number.isFinite(speed) ? speed : 1}
        grain={clamp(grain, 0, 0.5)}
      />
    </SafeCanvas>
  );
}
