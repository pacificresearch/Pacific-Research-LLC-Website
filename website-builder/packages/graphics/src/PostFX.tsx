import { Bloom, EffectComposer, Noise, Vignette } from "@react-three/postprocessing";
import { BlendFunction } from "postprocessing";

export interface PostFXProps {
  bloom?: number;
  grain?: number;
  vignette?: number;
}

/** Bloom + film grain + vignette. Renders nothing when bloom and grain are both off. */
export function PostFX({ bloom = 0.6, grain = 0.06, vignette = 0.35 }: PostFXProps): JSX.Element | null {
  const bloomAmount = Number.isFinite(bloom) ? Math.max(0, bloom) : 0;
  const grainAmount = Number.isFinite(grain) ? Math.max(0, Math.min(1, grain)) : 0;
  const vignetteAmount = Number.isFinite(vignette) ? Math.max(0, Math.min(1, vignette)) : 0;
  if (bloomAmount <= 0 && grainAmount <= 0) return null;

  const effects: JSX.Element[] = [];
  if (bloomAmount > 0) {
    effects.push(
      <Bloom
        key="bloom"
        mipmapBlur
        intensity={bloomAmount}
        luminanceThreshold={0.6}
        luminanceSmoothing={0.2}
      />,
    );
  }
  if (grainAmount > 0) {
    effects.push(
      <Noise key="noise" premultiply opacity={grainAmount} blendFunction={BlendFunction.SCREEN} />,
    );
  }
  if (vignetteAmount > 0) {
    effects.push(<Vignette key="vignette" eskil={false} offset={0.3} darkness={vignetteAmount} />);
  }

  return <EffectComposer multisampling={4}>{effects}</EffectComposer>;
}
