/**
 * Contracts shared by the engine, the renderer and every site.
 * Zod schemas are the source of truth; TS types are inferred from them so a
 * tree that passes `parseSiteSpec` is exactly what the renderer expects.
 */
import { z } from "zod";

/* ------------------------------------------------------------------ */
/* Art direction                                                       */
/* ------------------------------------------------------------------ */

export const HexColor = z
  .string()
  .regex(/^#[0-9a-fA-F]{6}$/, "colour must be a 6-digit hex like #12ab9f");

export const ShaderPreset = z.enum(["liquid", "aurora", "nebula", "grain"]);
export type ShaderPreset = z.infer<typeof ShaderPreset>;

export const ModelPreset = z.enum(["orb", "torus", "crystal", "waves"]);
export type ModelPreset = z.infer<typeof ModelPreset>;

export const TypeVoice = z.enum(["editorial-serif", "swiss-grotesk", "technical-mono"]);
export type TypeVoice = z.infer<typeof TypeVoice>;

export const Palette = z.object({
  background: HexColor,
  surface: HexColor,
  ink: HexColor,
  inkMuted: HexColor,
  accent: HexColor,
  accent2: HexColor,
  glow: HexColor,
});
export type Palette = z.infer<typeof Palette>;

export const ArtDirection = z.object({
  name: z.string().min(1),
  direction: z.string().min(1),
  mood: z.array(z.string().min(1)).min(1),
  scheme: z.enum(["dark", "light"]),
  palette: Palette,
  typography: z.object({
    voice: TypeVoice,
    display: z.string().min(1),
    body: z.string().min(1),
    mono: z.string().min(1),
    /** Tracking applied to display type, in em. */
    displayTracking: z.number().min(-0.08).max(0.1),
  }),
  motion: z.object({
    /** 0 = still, 1 = maximum kinetic energy. */
    intensity: z.number().min(0).max(1),
    /** Shader clock multiplier. */
    speed: z.number().min(0.05).max(3),
  }),
  graphics: z.object({
    shader: ShaderPreset,
    model: ModelPreset,
    /** Shader colour stops, dark → light. */
    shaderColors: z.tuple([HexColor, HexColor, HexColor]),
    bloom: z.number().min(0).max(2),
    grain: z.number().min(0).max(0.5),
  }),
  radius: z.enum(["none", "soft", "round"]),
});
export type ArtDirection = z.infer<typeof ArtDirection>;

/* ------------------------------------------------------------------ */
/* Page tree                                                           */
/* ------------------------------------------------------------------ */

export const SECTION_COMPONENTS = [
  "ShaderHeroStage",
  "EditorialSplitBand",
  "BentoShowcaseGrid",
  "MotionFeatureStrip",
  "InteractiveSpotlightStage",
  "MinimalFooterCTA",
] as const;
export const SectionComponent = z.enum(SECTION_COMPONENTS);
export type SectionComponent = z.infer<typeof SectionComponent>;

const id = z
  .string()
  .regex(/^[a-z0-9][a-z0-9-]*$/, "ids are lowercase kebab-case");

export const BLOCK_KINDS = [
  "heading",
  "text",
  "cta",
  "card",
  "stat",
  "feature",
  "media",
  "phrase",
  "link",
] as const;
export const BlockKind = z.enum(BLOCK_KINDS);
export type BlockKind = z.infer<typeof BlockKind>;

const HeadingProps = z.object({
  text: z.string().min(1).max(140),
  level: z.union([z.literal(1), z.literal(2), z.literal(3)]),
  eyebrow: z.string().max(60).optional(),
});
const TextProps = z.object({ text: z.string().min(1).max(600) });
const CtaProps = z.object({
  label: z.string().min(1).max(40),
  href: z.string().min(1),
  variant: z.enum(["primary", "ghost"]).default("primary"),
});
const CardProps = z.object({
  title: z.string().min(1).max(80),
  body: z.string().min(1).max(280),
  span: z.enum(["sm", "md", "lg", "xl"]).default("md"),
  tag: z.string().max(32).optional(),
  emphasis: z.boolean().default(false),
});
const StatProps = z.object({ value: z.string().min(1).max(12), label: z.string().min(1).max(60) });
const FeatureProps = z.object({
  title: z.string().min(1).max(70),
  body: z.string().min(1).max(260),
});
const MediaProps = z.object({
  visual: ModelPreset,
  caption: z.string().max(120).optional(),
  alt: z.string().min(1).max(160),
});
const PhraseProps = z.object({ text: z.string().min(1).max(48) });
const LinkProps = z.object({ label: z.string().min(1).max(40), href: z.string().min(1) });

export const BLOCK_PROP_SCHEMAS = {
  heading: HeadingProps,
  text: TextProps,
  cta: CtaProps,
  card: CardProps,
  stat: StatProps,
  feature: FeatureProps,
  media: MediaProps,
  phrase: PhraseProps,
  link: LinkProps,
} as const satisfies Record<BlockKind, z.ZodTypeAny>;

export type BlockPropsMap = { [K in BlockKind]: z.infer<(typeof BLOCK_PROP_SCHEMAS)[K]> };

type BlockOf<K extends BlockKind> = {
  type: "block";
  id: string;
  kind: K;
  props: BlockPropsMap[K];
  children?: BlockNode[] | undefined;
};
export type BlockNode = { [K in BlockKind]: BlockOf<K> }[BlockKind];

function blockVariant<K extends BlockKind>(kind: K) {
  return z.object({
    type: z.literal("block"),
    id,
    kind: z.literal(kind),
    props: BLOCK_PROP_SCHEMAS[kind],
    children: z.lazy(() => z.array(BlockNodeSchema)).optional(),
  });
}

export const BlockNodeSchema: z.ZodType<BlockNode, z.ZodTypeDef, unknown> = z.lazy(() =>
  z.discriminatedUnion("kind", [
    blockVariant("heading"),
    blockVariant("text"),
    blockVariant("cta"),
    blockVariant("card"),
    blockVariant("stat"),
    blockVariant("feature"),
    blockVariant("media"),
    blockVariant("phrase"),
    blockVariant("link"),
  ]),
) as unknown as z.ZodType<BlockNode, z.ZodTypeDef, unknown>;

export const SectionNodeSchema = z.object({
  type: z.literal("section"),
  id,
  component: SectionComponent,
  /** Visual tone of the band; the renderer maps this onto palette tokens. */
  tone: z.enum(["base", "surface", "accent", "inverse"]).default("base"),
  /** 0–1 overlay strength laid between graphics and text to guarantee contrast. */
  scrim: z.number().min(0).max(1).default(0.35),
  /** Layout variant; each component documents its own options. */
  variant: z.enum(["default", "reverse", "centered"]).default("default"),
  children: z.array(BlockNodeSchema).min(1),
});
export type SectionNode = z.infer<typeof SectionNodeSchema>;

export const PageNodeSchema = z.object({
  type: z.literal("page"),
  id,
  slug: z.string().regex(/^\/[a-z0-9-/]*$/),
  title: z.string().min(1).max(70),
  description: z.string().min(1).max(170),
  sections: z.array(SectionNodeSchema).min(1),
});
export type PageNode = z.infer<typeof PageNodeSchema>;

/** Internal page path, optionally with a section anchor: "/", "/work", "/about#team", "#contact". */
export const InternalHref = z.string().regex(/^(\/[a-z0-9-/]*)?(#[a-z0-9][a-z0-9-]*)?$/).min(1);

export const NavItemSchema = z.object({
  label: z.string().min(1).max(24),
  href: InternalHref,
});
export type NavItem = z.infer<typeof NavItemSchema>;

export const SiteSpecSchema = z.object({
  $schema: z.string().optional(),
  version: z.literal(1),
  site: z.string().regex(/^[a-z0-9][a-z0-9-]{0,47}$/),
  title: z.string().min(1).max(70),
  generatedAt: z.string(),
  /** Optional header navigation. Absent = no header (single-page sites stay as they were). */
  nav: z.array(NavItemSchema).min(1).max(7).optional(),
  pages: z.array(PageNodeSchema).min(1),
});
export type SiteSpec = z.infer<typeof SiteSpecSchema>;

/* ------------------------------------------------------------------ */
/* Validation helpers                                                  */
/* ------------------------------------------------------------------ */

export class SpecValidationError extends Error {
  constructor(
    public readonly label: string,
    public readonly issues: z.ZodIssue[],
  ) {
    super(
      `${label} failed validation:\n` +
        issues.map((i) => `  • ${i.path.join(".") || "(root)"}: ${i.message}`).join("\n"),
    );
    this.name = "SpecValidationError";
  }
}

/** Parse or throw a readable error — malformed trees never reach the renderer. */
export function parseSiteSpec(input: unknown): SiteSpec {
  const r = SiteSpecSchema.safeParse(input);
  if (!r.success) throw new SpecValidationError("pageTree", r.error.issues);
  return r.data;
}

export function parseArtDirection(input: unknown): ArtDirection {
  const r = ArtDirection.safeParse(input);
  if (!r.success) throw new SpecValidationError("artDirection", r.error.issues);
  return r.data;
}

export function validateBlockProps<K extends BlockKind>(kind: K, props: unknown) {
  return BLOCK_PROP_SCHEMAS[kind].safeParse(props);
}

/** Narrow helper used by components to pull typed children. */
export function blocksOf<K extends BlockKind>(
  nodes: readonly BlockNode[] | undefined,
  kind: K,
): Array<Extract<BlockNode, { kind: K }>> {
  return (nodes ?? []).filter((n): n is Extract<BlockNode, { kind: K }> => n.kind === kind);
}

/* ------------------------------------------------------------------ */
/* Colour maths (shared by engine critique and renderer)               */
/* ------------------------------------------------------------------ */

export function hexToRgb(hex: string): [number, number, number] {
  const n = parseInt(hex.slice(1), 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}

export function rgbToHex([r, g, b]: [number, number, number]): string {
  const c = (v: number) => Math.round(Math.max(0, Math.min(255, v))).toString(16).padStart(2, "0");
  return `#${c(r)}${c(g)}${c(b)}`;
}

export function relativeLuminance(hex: string): number {
  const [r, g, b] = hexToRgb(hex).map((v) => {
    const s = v / 255;
    return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
  }) as [number, number, number];
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

export function contrastRatio(a: string, b: string): number {
  const la = relativeLuminance(a);
  const lb = relativeLuminance(b);
  const [hi, lo] = la > lb ? [la, lb] : [lb, la];
  return (hi + 0.05) / (lo + 0.05);
}

/** Linear mix of two hex colours, t ∈ [0,1]. */
export function mixHex(a: string, b: string, t: number): string {
  const A = hexToRgb(a);
  const B = hexToRgb(b);
  return rgbToHex([A[0] + (B[0] - A[0]) * t, A[1] + (B[1] - A[1]) * t, A[2] + (B[2] - A[2]) * t]);
}

/** Desktop columns (of 6) each bento card span occupies. Shared by renderer and critic. */
export const BENTO_SPAN_COLUMNS = { sm: 2, md: 3, lg: 4, xl: 6 } as const;
export type BentoSpan = keyof typeof BENTO_SPAN_COLUMNS;

/* ------------------------------------------------------------------ */
/* Tone tokens (shared by renderer and critic so they never disagree)  */
/* ------------------------------------------------------------------ */

export interface ToneColors {
  bg: string;
  fg: string;
  muted: string;
  accent: string;
  line: string;
}

/** Whichever candidate reads best on `bg`. */
export function bestInk(bg: string, ...candidates: string[]): string {
  let best = candidates[0] ?? "#ffffff";
  for (const c of candidates) if (contrastRatio(bg, c) > contrastRatio(bg, best)) best = c;
  return best;
}

export function toneColors(tone: SectionNode["tone"], art: ArtDirection): ToneColors {
  const p = art.palette;
  switch (tone) {
    case "surface":
      return { bg: p.surface, fg: p.ink, muted: p.inkMuted, accent: p.accent, line: mixHex(p.surface, p.ink, 0.14) };
    case "accent": {
      const fg = bestInk(p.accent, p.background, p.ink, "#0b0b0f", "#ffffff");
      return { bg: p.accent, fg, muted: mixHex(p.accent, fg, 0.86), accent: fg, line: mixHex(p.accent, fg, 0.25) };
    }
    case "inverse": {
      const fg = bestInk(p.ink, p.background, "#0b0b0f", "#ffffff");
      const accent = contrastRatio(p.ink, p.accent2) >= 3 ? p.accent2 : contrastRatio(p.ink, p.accent) >= 3 ? p.accent : fg;
      return { bg: p.ink, fg, muted: mixHex(p.ink, fg, 0.72), accent, line: mixHex(p.ink, fg, 0.18) };
    }
    case "base":
    default:
      return { bg: p.background, fg: p.ink, muted: p.inkMuted, accent: p.accent, line: mixHex(p.background, p.ink, 0.14) };
  }
}

/** Split an internal href into its page path (or null for same-page) and anchor. */
export function splitHref(href: string): { path: string | null; anchor: string | null } {
  const m = /^(\/[^#]*)?(?:#(.*))?$/.exec(href);
  return { path: m?.[1] ?? null, anchor: m?.[2] ?? null };
}

/** Normalise a path: no trailing slash except the root. */
export function normalizePath(path: string): string {
  const p = path.replace(/\/+$/, "");
  return p === "" ? "/" : p;
}
