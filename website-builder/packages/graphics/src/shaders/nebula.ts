import { backdropCommon, backdropOutput } from "./common";

/** Layered fbm gas clouds with sparse twinkling stars. */
export const nebulaFragmentShader = /* glsl */ `
${backdropCommon}

float starLayer(vec2 fragCoord, float cellSize, float threshold, float seed) {
  vec2 g = fragCoord / cellSize;
  vec2 cell = floor(g);
  float h = hash12(cell + seed);
  if (h < threshold) {
    return 0.0;
  }
  vec2 offset = vec2(hash12(cell + seed + 7.13), hash12(cell + seed + 3.71)) * 0.7 + 0.15;
  float dist = length(fract(g) - offset) * cellSize;
  float twinkle = 0.55 + 0.45 * sin(uTime * (0.8 + h * 3.0) + h * 40.0);
  return (1.0 - smoothstep(0.0, 1.8, dist)) * twinkle;
}

void main() {
  vec2 uv = aspectUv();
  float t = uTime * 0.025;
  vec2 p = uv * 1.5 + uPointer * (0.06 + 0.12 * uIntensity) + vec2(0.0, uScroll * 0.6);

  float n1 = fbm(p * 1.2 + vec2(t, -t * 0.7));
  float n2 = fbm(p * 2.6 + n1 * (1.2 + 1.6 * uIntensity) - vec2(t * 1.3, 0.0));
  float dust = fbm(p * 5.5 + n2 * 2.0 + vec2(0.0, t * 0.5));

  float density = smoothstep(0.3, 0.95, n2 * 0.8 + n1 * 0.45);
  vec3 col = uColorA * 0.3;
  col = mix(col, uColorB, density * 0.85);
  col = mix(col, uColorC, smoothstep(0.5, 1.0, density * (0.6 + dust * 0.8)) * 0.75);
  col *= 0.8 + 0.35 * dust;
  col *= 1.0 - smoothstep(0.55, 0.85, dust) * 0.35 * (1.0 - density);

  vec2 sc = gl_FragCoord.xy + uPointer * 12.0;
  float stars = starLayer(sc, 28.0, 0.965, 0.0) + starLayer(sc, 61.0, 0.93, 19.7) * 1.3;
  col += mix(vec3(1.0), uColorC, 0.3) * stars * (1.0 - density * 0.6);

  float vig = 1.0 - 0.4 * dot(uv, uv);
  col *= vig;

  float grainAmount = uGrain;
${backdropOutput}
}
`;
