/**
 * Pass 1a — interpret free-text art direction into a typed ArtDirection.
 * Deterministic: the same direction always yields the same result.
 */
import { mixHex, parseArtDirection, type ArtDirection, type ModelPreset, type ShaderPreset, type TypeVoice } from "@wsb/schema";

type Family = "abyss" | "ember" | "neon" | "forest" | "noir" | "mono" | "cosmic" | "daylight";

interface FamilySeed {
  words: string[];
  scheme: "dark" | "light";
  palette: ArtDirection["palette"];
  shader: ShaderPreset;
  shaderColors: [string, string, string];
  model: ModelPreset;
  voice: TypeVoice;
  mood: string[];
  bloom: number;
}

export const FAMILIES: Record<Family, FamilySeed> = {
  abyss: {
    words: ["ocean", "oceanic", "sea", "deep", "abyss", "marine", "navy", "midnight", "tidal", "water", "aquatic", "bioluminescent", "pacific", "nautical"],
    scheme: "dark",
    palette: { background: "#050b16", surface: "#0b1728", ink: "#eaf2f7", inkMuted: "#93a8ba", accent: "#3ee0c5", accent2: "#ffb35c", glow: "#2a7fff" },
    shader: "liquid", shaderColors: ["#020611", "#0b3b5c", "#3ee0c5"], model: "orb", voice: "editorial-serif",
    mood: ["deep", "luminous", "precise"], bloom: 0.75,
  },
  ember: {
    words: ["sunset", "warm", "desert", "fire", "ember", "terracotta", "rust", "heat", "dusk", "volcanic", "clay", "solar"],
    scheme: "dark",
    palette: { background: "#120806", surface: "#21110c", ink: "#fbefe6", inkMuted: "#c7a898", accent: "#ff7a3d", accent2: "#ffd27a", glow: "#ff3d6e" },
    shader: "liquid", shaderColors: ["#0d0403", "#6b1d12", "#ff8a3d"], model: "orb", voice: "swiss-grotesk",
    mood: ["warm", "radiant", "grounded"], bloom: 0.8,
  },
  neon: {
    words: ["neon", "cyber", "cyberpunk", "synth", "synthwave", "rave", "electric", "vapor", "vaporwave", "club", "arcade", "holographic", "y2k"],
    scheme: "dark",
    palette: { background: "#07020f", surface: "#140a26", ink: "#f5efff", inkMuted: "#ad9fca", accent: "#ff3df2", accent2: "#3dfcff", glow: "#7a3dff" },
    shader: "aurora", shaderColors: ["#05010c", "#4a0f8a", "#ff3df2"], model: "torus", voice: "swiss-grotesk",
    mood: ["electric", "kinetic", "nocturnal"], bloom: 1.15,
  },
  forest: {
    words: ["forest", "moss", "organic", "botanical", "earth", "earthy", "green", "verdant", "garden", "natural", "wild", "fern", "sustainable"],
    scheme: "dark",
    palette: { background: "#07100b", surface: "#102017", ink: "#eef5ea", inkMuted: "#9fb6a3", accent: "#9be15d", accent2: "#f2c14e", glow: "#2fbf71" },
    shader: "aurora", shaderColors: ["#030805", "#1f4d33", "#9be15d"], model: "waves", voice: "editorial-serif",
    mood: ["organic", "verdant", "calm"], bloom: 0.6,
  },
  noir: {
    words: ["luxury", "luxurious", "gold", "noir", "black", "premium", "opulent", "couture", "jewel", "velvet", "elegant", "exclusive"],
    scheme: "dark",
    palette: { background: "#0a0908", surface: "#16130f", ink: "#f6f1e7", inkMuted: "#aba190", accent: "#d4af6a", accent2: "#e8dcc4", glow: "#b8862f" },
    shader: "grain", shaderColors: ["#050403", "#3a2c16", "#d4af6a"], model: "crystal", voice: "editorial-serif",
    mood: ["refined", "opulent", "quiet"], bloom: 0.55,
  },
  mono: {
    words: ["minimal", "minimalist", "monochrome", "brutal", "brutalist", "swiss", "stark", "grayscale", "greyscale", "industrial", "concrete", "austere", "graphic"],
    scheme: "dark",
    palette: { background: "#0b0b0c", surface: "#171719", ink: "#f4f4f2", inkMuted: "#a2a29e", accent: "#ff4a1c", accent2: "#f4f4f2", glow: "#ffffff" },
    shader: "grain", shaderColors: ["#050505", "#2a2a2c", "#d9d9d6"], model: "crystal", voice: "swiss-grotesk",
    mood: ["stark", "rigorous", "graphic"], bloom: 0.35,
  },
  cosmic: {
    words: ["space", "cosmic", "cosmos", "galaxy", "nebula", "star", "stars", "stellar", "celestial", "orbital", "astral", "interstellar", "lunar"],
    scheme: "dark",
    palette: { background: "#04030c", surface: "#0e0c21", ink: "#eeeaff", inkMuted: "#a19cc6", accent: "#8f7bff", accent2: "#ff9fd6", glow: "#4d6bff" },
    shader: "nebula", shaderColors: ["#020109", "#2b1a6b", "#8f7bff"], model: "torus", voice: "swiss-grotesk",
    mood: ["vast", "celestial", "luminous"], bloom: 0.95,
  },
  daylight: {
    words: ["pastel", "soft", "dreamy", "airy", "paper", "light", "daylight", "bright", "white", "sunlit", "fresh", "playful", "cream"],
    scheme: "light",
    palette: { background: "#f6f3ee", surface: "#ffffff", ink: "#14120f", inkMuted: "#585249", accent: "#2f4bf0", accent2: "#e0553a", glow: "#9fb3ff" },
    shader: "liquid", shaderColors: ["#f6f3ee", "#cfd8ff", "#ffb19d"], model: "orb", voice: "swiss-grotesk",
    mood: ["airy", "optimistic", "clear"], bloom: 0.2,
  },
};

const HUES: Record<string, string> = {
  teal: "#2ee6c9", turquoise: "#2ee6d6", aqua: "#3df5f0", cyan: "#3dfcff", amber: "#ffb347", coral: "#ff6f61",
  crimson: "#e0313f", red: "#ff3b3b", scarlet: "#ff2d2d", cobalt: "#2f5bff", blue: "#3b7bff", azure: "#3ba4ff",
  violet: "#8b5cff", purple: "#9b4dff", lavender: "#b9a4ff", magenta: "#ff3df2", pink: "#ff6fb5", rose: "#ff6f9c",
  lime: "#b6ff3d", chartreuse: "#c8ff2e", gold: "#d4af6a", golden: "#e2b860", orange: "#ff7a1a", tangerine: "#ff8c2e",
  emerald: "#2fd47a", jade: "#3fc59a", mint: "#7dffc4", yellow: "#ffe14d", copper: "#d9804a", bronze: "#c08a4e",
  silver: "#d6dbe0", ivory: "#f4efe2", indigo: "#5b5bff", sage: "#a7c4a0", ochre: "#d69a2d",
};

const SHADER_WORDS: Record<ShaderPreset, string[]> = {
  liquid: ["liquid", "fluid", "flow", "flowing", "water", "molten", "silk", "ink", "smoke", "wave", "waves"],
  aurora: ["aurora", "northern", "ethereal", "curtain", "borealis", "glow", "prismatic", "iridescent"],
  nebula: ["nebula", "cosmic", "galaxy", "stars", "starfield", "space", "dust"],
  grain: ["grain", "grainy", "film", "analog", "analogue", "noise", "risograph", "print", "texture", "brutal", "brutalist"],
};

const MODEL_WORDS: Record<ModelPreset, string[]> = {
  orb: ["orb", "sphere", "blob", "bubble", "pearl", "organic", "droplet", "soft"],
  torus: ["torus", "ring", "loop", "orbit", "knot", "tech", "machine", "mechanical"],
  crystal: ["crystal", "glass", "prism", "gem", "jewel", "facet", "faceted", "diamond", "sharp", "ice"],
  waves: ["waves", "terrain", "landscape", "topography", "dunes", "ripple", "contour"],
};

const VOICE_WORDS: Record<TypeVoice, string[]> = {
  "editorial-serif": ["editorial", "serif", "classic", "classical", "magazine", "literary", "heritage", "timeless", "elegant", "luxury", "journal"],
  "swiss-grotesk": ["swiss", "grotesk", "grotesque", "modern", "modernist", "sans", "bold", "clean", "geometric", "brutal", "brutalist"],
  "technical-mono": ["mono", "monospace", "code", "terminal", "technical", "hacker", "data", "engineering", "scientific"],
};

const CALM = ["calm", "slow", "serene", "quiet", "still", "gentle", "meditative", "restrained", "subtle", "minimal", "understated"];
const ENERGY = ["energetic", "kinetic", "bold", "fast", "dynamic", "explosive", "loud", "vibrant", "playful", "punchy", "rave", "intense"];

const MOOD_LEXICON = [
  "calm", "serene", "bold", "luminous", "precise", "rigorous", "warm", "cinematic", "kinetic", "electric", "organic",
  "refined", "opulent", "playful", "stark", "ethereal", "trustworthy", "confident", "scientific", "technical", "human",
  "vivid", "nocturnal", "airy", "quiet", "brutal", "elegant", "raw", "futuristic", "timeless", "deep", "minimal",
  "high-trust", "editorial", "immersive", "tactile", "atmospheric", "crisp", "lush", "moody", "radiant", "graphic",
];

export const STACKS: Record<TypeVoice, { display: string; tracking: number }> = {
  "editorial-serif": {
    display: "'Iowan Old Style', 'Palatino Linotype', Palatino, 'Book Antiqua', 'URW Palladio L', Georgia, serif",
    tracking: -0.02,
  },
  "swiss-grotesk": {
    display: "'Helvetica Neue', Helvetica, 'Inter', 'Segoe UI', 'Arial Nova', Arial, sans-serif",
    tracking: -0.04,
  },
  "technical-mono": {
    display: "'JetBrains Mono', 'SFMono-Regular', 'Cascadia Code', Menlo, Consolas, monospace",
    tracking: -0.03,
  },
};
export const BODY_STACK = "'Inter', 'Segoe UI', Roboto, 'Helvetica Neue', Arial, system-ui, sans-serif";
export const MONO_STACK = "'JetBrains Mono', 'SFMono-Regular', 'Cascadia Code', Menlo, Consolas, monospace";

export function tokenize(direction: string): string[] {
  return direction.toLowerCase().normalize("NFKD").replace(/[\u0300-\u036f]/g, "").match(/[a-z0-9]+(?:-[a-z0-9]+)*/g) ?? [];
}

function score(tokens: string[], words: string[]): number {
  const set = new Set(words);
  return tokens.reduce((n, t) => n + (set.has(t) ? 1 : 0), 0);
}

function pickBest<K extends string>(tokens: string[], table: Record<K, string[]>, fallback: K): K {
  let best = fallback;
  let bestScore = 0;
  for (const k of Object.keys(table) as K[]) {
    const s = score(tokens, table[k]);
    if (s > bestScore) {
      best = k;
      bestScore = s;
    }
  }
  return best;
}

function titleCase(s: string): string {
  return s
    .split(/[\s-]+/)
    .filter(Boolean)
    .map((w) => w[0]!.toUpperCase() + w.slice(1))
    .join(" ");
}

/** Brand name: --name, else "called/named X", else the site slug title-cased. */
export function deriveName(direction: string, site: string, explicit?: string): string {
  if (explicit) return explicit.slice(0, 60);
  const m = /\b(?:called|named|brand(?:ed)?(?: as)?:?)\s+["“']?([A-Z0-9][\w&.'’-]*(?:\s+[A-Z0-9][\w&.'’-]*){0,3})/.exec(direction);
  if (m?.[1]) return m[1].replace(/[.,;:]+$/, "");
  return titleCase(site);
}

/** What the site is for — used by the copy writer. */
export function deriveSubject(direction: string): string {
  const m = /\bfor (?:an? |the )?([^.,;:!?—–()]{3,80})/i.exec(direction);
  return (m?.[1] ?? "")
    .split(/\s+(?:called|named|branded)\s+/i)[0]!
    .trim()
    .replace(/\s+/g, " ");
}

export function detectFamily(tokens: string[]): Family {
  const scores = (Object.keys(FAMILIES) as Family[]).map((f) => [f, score(tokens, FAMILIES[f].words)] as const);
  let best: Family = "abyss";
  let bestScore = 0;
  for (const [f, s] of scores) if (s > bestScore) [best, bestScore] = [f, s];
  return best;
}

export function interpretDirection(direction: string, site: string, explicitName?: string): ArtDirection {
  const tokens = tokenize(direction);
  const family = detectFamily(tokens);
  const seed = FAMILIES[family];
  const palette = { ...seed.palette };
  const shaderColors: [string, string, string] = [...seed.shaderColors];

  // Explicit colours: hex codes first, then colour words, in order of appearance.
  const hexes = direction.match(/#[0-9a-fA-F]{6}\b/g) ?? [];
  const hueWords = tokens.filter((t) => t in HUES).map((t) => HUES[t]!);
  const picks = [...hexes.map((h) => h.toLowerCase()), ...hueWords];
  if (picks[0]) {
    palette.accent = picks[0];
    palette.glow = mixHex(picks[0], seed.palette.glow, 0.35);
    shaderColors[2] = picks[0];
    shaderColors[1] = mixHex(seed.shaderColors[0], picks[0], seed.scheme === "dark" ? 0.32 : 0.45);
  }
  if (picks[1]) palette.accent2 = picks[1];

  const intensityRaw = 0.55 + 0.12 * score(tokens, ENERGY) - 0.12 * score(tokens, CALM);
  const intensity = Math.round(Math.min(0.95, Math.max(0.15, intensityRaw)) * 100) / 100;

  const voice = pickBest(tokens, VOICE_WORDS, seed.voice);
  const stack = STACKS[voice];
  const shader = pickBest(tokens, SHADER_WORDS, seed.shader);
  const model = pickBest(tokens, MODEL_WORDS, seed.model);

  const grainWords = score(tokens, SHADER_WORDS.grain);
  const grain = Math.min(0.3, (family === "mono" || family === "noir" ? 0.12 : 0.06) + grainWords * 0.05);

  const sharp = score(tokens, ["brutal", "brutalist", "swiss", "sharp", "angular", "stark", "architectural"]);
  const round = score(tokens, ["soft", "organic", "pastel", "round", "rounded", "friendly", "playful", "bubbly"]);
  const radius: ArtDirection["radius"] = sharp > round ? "none" : round > sharp ? "round" : "soft";

  const mood = [...new Set([...MOOD_LEXICON.filter((w) => tokens.includes(w)), ...seed.mood])].slice(0, 5);

  return parseArtDirection({
    name: deriveName(direction, site, explicitName),
    direction,
    mood,
    scheme: seed.scheme,
    palette,
    typography: {
      voice,
      display: stack.display,
      body: BODY_STACK,
      mono: MONO_STACK,
      displayTracking: stack.tracking,
    },
    motion: { intensity, speed: Math.round((0.35 + intensity * 0.8) * 100) / 100 },
    graphics: { shader, model, shaderColors, bloom: seed.bloom, grain: Math.round(grain * 100) / 100 },
    radius,
  });
}
