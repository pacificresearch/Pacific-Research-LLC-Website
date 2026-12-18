import { useMemo } from "react";
import * as THREE from "three";

export interface LightingPreset {
  ambient: number;
  key: [number, number, number];
  keyIntensity: number;
  rimIntensity: number;
}

export const LIGHTING_PRESETS: Record<"studio" | "rim" | "dusk", LightingPreset> = {
  studio: { ambient: 0.45, key: [3, 4, 5], keyIntensity: 2.2, rimIntensity: 1.4 },
  rim: { ambient: 0.2, key: [-2.5, 3, 4], keyIntensity: 1.4, rimIntensity: 3.2 },
  dusk: { ambient: 0.3, key: [5, 1.5, 2.5], keyIntensity: 1.7, rimIntensity: 2 },
};

export interface LightingProps {
  preset?: keyof typeof LIGHTING_PRESETS;
  accent?: string;
}

/** Ambient + key + accent-tinted rim and fill lights. */
export function Lighting({ preset = "studio", accent = "#ffffff" }: LightingProps): JSX.Element {
  const config = LIGHTING_PRESETS[preset] ?? LIGHTING_PRESETS.studio;
  const accentColor = useMemo(() => {
    const c = new THREE.Color();
    try {
      c.set(accent);
    } catch {
      c.set("#ffffff");
    }
    return c;
  }, [accent]);
  const [kx, ky, kz] = config.key;
  const keyColor = preset === "dusk" ? "#ffd9b8" : "#ffffff";

  return (
    <>
      <ambientLight intensity={config.ambient} />
      <directionalLight position={[kx, ky, kz]} intensity={config.keyIntensity} color={keyColor} />
      <directionalLight
        position={[-kx * 0.8, ky * 0.4 + 1, -Math.abs(kz) - 2]}
        intensity={config.rimIntensity}
        color={accentColor}
      />
      <pointLight
        position={[-kx, -ky * 0.6, kz * 0.5]}
        intensity={config.rimIntensity * 2}
        distance={12}
        decay={2}
        color={accentColor}
      />
    </>
  );
}
