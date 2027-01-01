import type { ShaderPreset } from "../types";
import { auroraFragmentShader } from "./aurora";
import { backdropVertexShader } from "./common";
import { grainFragmentShader } from "./grain";
import { liquidFragmentShader } from "./liquid";
import { nebulaFragmentShader } from "./nebula";

export { backdropVertexShader } from "./common";
export { wavesFragmentShader, wavesVertexShader } from "./waves";

export const BACKDROP_FRAGMENT_SHADERS: Record<ShaderPreset, string> = {
  liquid: liquidFragmentShader,
  aurora: auroraFragmentShader,
  nebula: nebulaFragmentShader,
  grain: grainFragmentShader,
};

export function getBackdropShaders(preset: ShaderPreset): { vertexShader: string; fragmentShader: string } {
  return {
    vertexShader: backdropVertexShader,
    fragmentShader: BACKDROP_FRAGMENT_SHADERS[preset] ?? liquidFragmentShader,
  };
}
