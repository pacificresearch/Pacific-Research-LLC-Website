export type { ColorTriple, ModelPreset, ShaderPreset } from "./types";

export { isWebGLAvailable, useWebGLAvailable, usePrefersReducedMotion } from "./capability";
export { WebGLBoundary, type WebGLBoundaryProps } from "./WebGLBoundary";
export { FallbackSurface, type FallbackSurfaceProps } from "./FallbackSurface";
export { SafeCanvas, type SafeCanvasProps } from "./SafeCanvas";

export { disposeObject3D, useDisposable } from "./dispose";
export { usePointerParallax, useScrollProgress } from "./motion";

export { ShaderBackdrop, type ShaderBackdropProps } from "./ShaderBackdrop";
export { ModelStage, type ModelStageProps } from "./ModelStage";
export { LIGHTING_PRESETS, Lighting, type LightingPreset, type LightingProps } from "./Lighting";
export { PostFX, type PostFXProps } from "./PostFX";
