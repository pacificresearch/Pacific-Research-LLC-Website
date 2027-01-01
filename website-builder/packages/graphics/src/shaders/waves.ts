/** Displaced plane used by ModelStage's "waves" model. GLSL ES 1.0. */

export const wavesVertexShader = /* glsl */ `
uniform float uTime;
uniform float uAmplitude;
uniform float uFrequency;
uniform float uFocus;

varying float vHeight;
varying vec3 vNormalV;
varying vec3 vViewPos;
varying vec2 vUv;

float waveHeight(vec2 p) {
  float t = uTime;
  float h = sin(p.x * uFrequency + t * 0.9) * 0.5;
  h += sin(p.y * uFrequency * 1.3 - t * 0.7) * 0.35;
  h += sin((p.x + p.y) * uFrequency * 0.7 + t * 1.3) * 0.25;
  h += sin(length(p) * uFrequency * 1.8 - t * 1.6) * 0.2;
  return h * uAmplitude * (1.0 + uFocus * 0.35);
}

void main() {
  vUv = uv;
  vec3 pos = position;
  float h = waveHeight(pos.xy);
  float eps = 0.02;
  float hx = waveHeight(pos.xy + vec2(eps, 0.0));
  float hy = waveHeight(pos.xy + vec2(0.0, eps));
  vec3 n = normalize(vec3(-(hx - h) / eps, -(hy - h) / eps, 1.0));

  pos.z += h;
  vHeight = h / max(uAmplitude, 0.0001);

  vec4 mv = modelViewMatrix * vec4(pos, 1.0);
  vViewPos = mv.xyz;
  vNormalV = normalize(normalMatrix * n);
  gl_Position = projectionMatrix * mv;
}
`;

export const wavesFragmentShader = /* glsl */ `
uniform vec3 uColorA;
uniform vec3 uColorB;
uniform vec3 uColorC;
uniform vec3 uAccent;
uniform float uFocus;
uniform float uTime;

varying float vHeight;
varying vec3 vNormalV;
varying vec3 vViewPos;
varying vec2 vUv;

void main() {
  vec3 n = normalize(vNormalV);
  vec3 viewDir = normalize(-vViewPos);
  vec3 lightDir = normalize(vec3(0.4, 0.8, 0.6));

  float k = clamp(vHeight * 0.5 + 0.5, 0.0, 1.0);
  vec3 base = mix(uColorA, uColorB, smoothstep(0.0, 0.6, k));
  base = mix(base, uColorC, smoothstep(0.55, 1.0, k));

  float diff = max(dot(n, lightDir), 0.0);
  vec3 halfDir = normalize(lightDir + viewDir);
  float spec = pow(max(dot(n, halfDir), 0.0), 48.0);
  float fres = pow(1.0 - max(dot(n, viewDir), 0.0), 3.0);

  vec3 col = base * (0.35 + 0.75 * diff);
  col += uColorC * spec * 0.9;
  col += uAccent * fres * (0.6 + uFocus * 0.8);
  col += uAccent * smoothstep(0.75, 1.0, k) * (0.25 + uFocus * 0.9);

  float lines = smoothstep(0.92, 1.0, abs(sin(vUv.y * 120.0 + uTime * 0.2)));
  col += uColorC * lines * 0.05;

  vec2 e = min(vUv, 1.0 - vUv);
  float edge = smoothstep(0.0, 0.18, min(e.x, e.y));

  gl_FragColor = vec4(col, edge);
  #include <colorspace_fragment>
}
`;
