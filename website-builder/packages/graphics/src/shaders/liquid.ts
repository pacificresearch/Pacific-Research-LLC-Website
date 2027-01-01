import { backdropCommon, backdropOutput } from "./common";

/** Domain-warped fbm flow (Inigo Quilez style double warp). */
export const liquidFragmentShader = /* glsl */ `
${backdropCommon}

void main() {
  vec2 uv = aspectUv();
  float t = uTime * 0.07;
  float warp = 1.6 + 2.6 * uIntensity;
  vec2 p = uv * 2.1 + uPointer * (0.12 + 0.2 * uIntensity);
  p.y -= uScroll * 0.8;

  vec2 q = vec2(
    fbm(p + vec2(0.0, 0.0) + vec2(t, -t * 0.6)),
    fbm(p + vec2(5.2, 1.3) - vec2(t * 0.8, t * 0.3))
  );
  vec2 r = vec2(
    fbm(p + warp * q + vec2(1.7, 9.2) + 0.9 * t),
    fbm(p + warp * q + vec2(8.3, 2.8) - 0.7 * t)
  );
  float f = fbm(p + warp * r);

  float shade = clamp(f * f * 1.9 + 0.35 * length(q) - 0.1, 0.0, 1.0);
  vec3 col = palette3(shade);
  col = mix(col, uColorC, smoothstep(0.6, 1.05, r.x) * 0.45);
  col = mix(col, uColorA, smoothstep(0.55, 0.95, q.y) * 0.35);

  float ridge = abs(f - 0.5);
  col += uColorC * (1.0 - smoothstep(0.0, 0.06, ridge)) * 0.12 * (0.5 + uIntensity);

  float vig = 1.0 - 0.35 * dot(uv, uv);
  col *= vig;

  float grainAmount = uGrain;
${backdropOutput}
}
`;
