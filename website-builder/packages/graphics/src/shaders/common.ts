/**
 * Shared GLSL (ES 1.0 compatible) used by every backdrop preset. three.js
 * prepends the precision header, so none is declared here.
 */

/** Full-screen quad: ignores the camera entirely. */
export const backdropVertexShader = /* glsl */ `
varying vec2 vUv;

void main() {
  vUv = uv;
  gl_Position = vec4(position.xy, 0.0, 1.0);
}
`;

export const backdropCommon = /* glsl */ `
uniform float uTime;
uniform vec2 uResolution;
uniform vec2 uPointer;
uniform float uScroll;
uniform vec3 uColorA;
uniform vec3 uColorB;
uniform vec3 uColorC;
uniform float uIntensity;
uniform float uGrain;

varying vec2 vUv;

float hash12(vec2 p) {
  vec3 p3 = fract(vec3(p.xyx) * 0.1031);
  p3 += dot(p3, p3.yzx + 33.33);
  return fract((p3.x + p3.y) * p3.z);
}

float vnoise(vec2 p) {
  vec2 i = floor(p);
  vec2 f = fract(p);
  vec2 u = f * f * (3.0 - 2.0 * f);
  float a = hash12(i);
  float b = hash12(i + vec2(1.0, 0.0));
  float c = hash12(i + vec2(0.0, 1.0));
  float d = hash12(i + vec2(1.0, 1.0));
  return mix(mix(a, b, u.x), mix(c, d, u.x), u.y);
}

float fbm(vec2 p) {
  float v = 0.0;
  float a = 0.5;
  mat2 rot = mat2(0.8, 0.6, -0.6, 0.8);
  for (int i = 0; i < 5; i++) {
    v += a * vnoise(p);
    p = rot * p * 2.02 + vec2(1.7, 9.2);
    a *= 0.5;
  }
  return v;
}

vec3 palette3(float t) {
  float k = clamp(t, 0.0, 1.0);
  vec3 lo = mix(uColorA, uColorB, smoothstep(0.0, 0.55, k));
  return mix(lo, uColorC, smoothstep(0.5, 1.0, k));
}

vec2 aspectUv() {
  vec2 uv = vUv - 0.5;
  uv.x *= uResolution.x / max(uResolution.y, 1.0);
  return uv;
}

float filmGrain(vec2 fragCoord, float t) {
  float frame = floor(t * 24.0);
  return hash12(fragCoord + vec2(fract(frame * 0.6180339) * 917.0, fract(frame * 0.4142135) * 613.0)) - 0.5;
}
`;

/**
 * Closes a fragment shader: writes the linear colour, converts to the
 * renderer's output colour space and adds film grain in display space.
 */
export const backdropOutput = /* glsl */ `
  gl_FragColor = vec4(clamp(col, 0.0, 1.0), 1.0);
  #include <colorspace_fragment>
  gl_FragColor.rgb += filmGrain(gl_FragCoord.xy, uTime) * grainAmount;
  gl_FragColor.rgb = clamp(gl_FragColor.rgb, 0.0, 1.0);
`;
