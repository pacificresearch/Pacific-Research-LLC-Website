import { backdropCommon, backdropOutput } from "./common";

/** Vertical curtains of light bands over a deep sky gradient. */
export const auroraFragmentShader = /* glsl */ `
${backdropCommon}

void main() {
  vec2 uv = aspectUv();
  float t = uTime * 0.1;

  vec3 col = mix(uColorA * 0.55, uColorA, smoothstep(0.0, 1.0, vUv.y));
  col = mix(col, mix(uColorA, uColorB, 0.25), (1.0 - smoothstep(0.0, 0.35, vUv.y)) * 0.5);

  vec3 light = vec3(0.0);
  for (int i = 0; i < 4; i++) {
    float fi = float(i);
    float x = uv.x * (1.1 + fi * 0.3) + fi * 1.73 + uPointer.x * (0.1 + 0.2 * uIntensity);
    float wave = fbm(vec2(x * 0.8, t * (0.5 + fi * 0.17) + fi * 3.1));
    float base = -0.18 + fi * 0.11 - uScroll * 0.25 + uPointer.y * 0.04;
    float center = base + (wave - 0.5) * (0.35 + 0.55 * uIntensity);
    float d = uv.y - center;

    float lowerEdge = smoothstep(-0.035, 0.01, d);
    float fade = exp(-max(d, 0.0) * (2.6 + fi * 0.8));
    float rays = fbm(vec2(x * 7.0 + wave * 4.0, uv.y * 0.5 - t * 1.5 - fi));
    rays = 0.3 + 0.7 * smoothstep(0.25, 0.85, rays);
    float edgeGlow = exp(-d * d * 900.0) * 0.6;

    float band = (lowerEdge * fade * rays + edgeGlow) * (0.55 - fi * 0.08);
    vec3 tint = mix(uColorB, uColorC, clamp(fi / 3.0 + (wave - 0.5) * 0.6, 0.0, 1.0));
    light += tint * band;
  }
  col += light * (0.7 + 0.5 * uIntensity);

  vec2 cell = floor(gl_FragCoord.xy / 3.0);
  float s = hash12(cell);
  col += vec3(step(0.997, s) * 0.5 * smoothstep(0.2, 0.8, vUv.y));

  float vig = 1.0 - 0.3 * dot(uv, uv);
  col *= vig;

  float grainAmount = uGrain;
${backdropOutput}
}
`;
