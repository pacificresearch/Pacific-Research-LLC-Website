import { backdropCommon, backdropOutput } from "./common";

/** Soft drifting gradient mesh under heavy animated film grain. */
export const grainFragmentShader = /* glsl */ `
${backdropCommon}

float blobWeight(vec2 uv, vec2 c, float radius) {
  vec2 d = uv - c;
  return 1.0 / (0.02 + dot(d, d) / (radius * radius));
}

void main() {
  vec2 uv = aspectUv();
  float t = uTime * 0.12;
  float amp = 0.25 + 0.5 * uIntensity;
  vec2 shift = uPointer * 0.08 + vec2(0.0, uScroll * 0.3);

  vec2 c1 = vec2(sin(t * 0.9) * 0.6, cos(t * 0.7) * 0.35) * amp + vec2(-0.35, 0.2) + shift;
  vec2 c2 = vec2(cos(t * 0.6 + 1.3) * 0.55, sin(t * 0.8 + 0.4) * 0.4) * amp + vec2(0.4, -0.15) - shift;
  vec2 c3 = vec2(sin(t * 0.5 + 2.1) * 0.5, cos(t * 0.9 + 2.7) * 0.3) * amp + vec2(0.1, 0.3);
  vec2 c4 = vec2(cos(t * 0.75 + 4.2) * 0.45, sin(t * 0.55 + 3.3) * 0.35) * amp + vec2(-0.2, -0.3);

  float w1 = blobWeight(uv, c1, 0.45);
  float w2 = blobWeight(uv, c2, 0.5);
  float w3 = blobWeight(uv, c3, 0.35);
  float w4 = blobWeight(uv, c4, 0.55);

  vec3 mixCol = mix(uColorA, uColorB, 0.5);
  vec3 col = (uColorA * w1 + uColorB * w2 + uColorC * w3 + mixCol * w4) / (w1 + w2 + w3 + w4);

  float n = fbm(uv * 1.8 + vec2(t * 0.4, -t * 0.3));
  col = mix(col, palette3(n), 0.18);
  col *= 0.92 + 0.12 * n;

  float vig = 1.0 - 0.3 * dot(uv, uv);
  col *= vig;

  float grainAmount = uGrain * 2.4 + 0.05;
${backdropOutput}
}
`;
