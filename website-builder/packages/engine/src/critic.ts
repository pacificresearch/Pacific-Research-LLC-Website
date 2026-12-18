/**
 * Pass 2 — recursive critique & patch.
 *
 * Every node (art direction, page, section, block, nested block) is audited
 * against five check families: structure, schema/props, contrast/readability,
 * responsive-overflow risk, and art-direction alignment. A failing node is
 * patched and re-audited, at most MAX_PASSES times; a node that passes stops
 * immediately. Healthy nodes are never touched. Children are audited before
 * their parents, so a parent's checks see already-repaired children.
 */
import {
  ArtDirection as ArtDirectionSchema,
  BENTO_SPAN_COLUMNS,
  BLOCK_PROP_SCHEMAS,
  SectionNodeSchema,
  blocksOf,
  contrastRatio,
  mixHex,
  normalizePath,
  parseSiteSpec,
  relativeLuminance,
  splitHref,
  toneColors,
  type ArtDirection,
  type BentoSpan,
  type BlockKind,
  type BlockNode,
  type PageNode,
  type SectionComponent,
  type SectionNode,
  type NavItem,
  type SiteSpec,
} from "@wsb/schema";

export const MAX_PASSES = 2;

export type CheckFamily = "structure" | "schema" | "contrast" | "overflow" | "alignment";
export interface Issue {
  family: CheckFamily;
  message: string;
}
export interface NodeRecord {
  path: string;
  node: "art" | "site" | "page" | "section" | "block";
  status: "pass" | "patched" | "unresolved";
  passes: number;
  issues: Issue[];
  remaining: Issue[];
}
export interface CritiqueReport {
  passesCap: number;
  nodes: number;
  patched: number;
  unresolved: number;
  records: NodeRecord[];
}

type Check<T> = (node: T) => Issue[];
type Patch<T> = (node: T, issues: Issue[]) => T;

/** The bounded per-node loop: check → patch → re-check, ≤ MAX_PASSES patches, early exit on pass. */
function refine<T>(node: T, path: string, kind: NodeRecord["node"], check: Check<T>, patch: Patch<T>, out: NodeRecord[]): T {
  let current = node;
  let issues = check(current);
  const first = issues;
  let passes = 0;
  while (issues.length > 0 && passes < MAX_PASSES) {
    current = patch(current, issues);
    passes++;
    issues = check(current);
  }
  out.push({
    path,
    node: kind,
    status: first.length === 0 ? "pass" : issues.length === 0 ? "patched" : "unresolved",
    passes,
    issues: first,
    remaining: issues,
  });
  return current;
}

/* ------------------------------------------------------------------ */
/* Colour helpers                                                      */
/* ------------------------------------------------------------------ */

/** Move `color` toward black or white (whichever raises contrast) until `target` is met. */
export function pushContrast(color: string, against: string, target: number): string {
  const toward = relativeLuminance(against) > 0.18 ? "#000000" : "#ffffff";
  let c = color;
  for (let t = 0.06; t <= 1.0001 && contrastRatio(c, against) < target; t += 0.06) c = mixHex(color, toward, t);
  return c;
}

/* ------------------------------------------------------------------ */
/* Art-direction node                                                  */
/* ------------------------------------------------------------------ */

const AA = 4.5;
const AA_LARGE = 3;

function checkArt(art: ArtDirection): Issue[] {
  const p = art.palette;
  const issues: Issue[] = [];
  const parsed = ArtDirectionSchema.safeParse(art);
  if (!parsed.success) issues.push({ family: "schema", message: parsed.error.issues.map((i) => i.message).join("; ") });
  const pairs: Array<[string, string, string, number]> = [
    ["ink on background", p.ink, p.background, 7],
    ["ink on surface", p.ink, p.surface, AA],
    ["muted ink on background", p.inkMuted, p.background, AA],
    ["muted ink on surface", p.inkMuted, p.surface, AA],
    ["accent on background", p.accent, p.background, AA_LARGE],
    ["accent on surface", p.accent, p.surface, AA_LARGE],
  ];
  for (const [label, a, b, min] of pairs) {
    const r = contrastRatio(a, b);
    if (r < min) issues.push({ family: "contrast", message: `${label} ${r.toFixed(2)}:1 < ${min}:1` });
  }
  for (const tone of ["accent", "inverse"] as const) {
    const t = toneColors(tone, art);
    const r = contrastRatio(t.fg, t.bg);
    if (r < AA) issues.push({ family: "contrast", message: `${tone} band text ${r.toFixed(2)}:1 < ${AA}:1` });
    const m = contrastRatio(t.muted, t.bg);
    if (m < AA) issues.push({ family: "contrast", message: `${tone} band muted text ${m.toFixed(2)}:1 < ${AA}:1` });
  }
  if (art.mood.length === 0) issues.push({ family: "alignment", message: "no mood words" });
  return issues;
}

function patchArt(art: ArtDirection): ArtDirection {
  const p = { ...art.palette };
  p.ink = pushContrast(p.ink, p.background, 7);
  p.ink = pushContrast(p.ink, p.surface, AA);
  p.inkMuted = pushContrast(p.inkMuted, p.background, AA);
  p.inkMuted = pushContrast(p.inkMuted, p.surface, AA);
  p.accent = pushContrast(p.accent, p.background, AA_LARGE);
  p.accent = pushContrast(p.accent, p.surface, AA_LARGE);
  const next: ArtDirection = { ...art, palette: p, mood: art.mood.length ? art.mood : ["considered"] };
  // Accent band: if neither light nor dark text reads on the accent, deepen/lighten the accent itself.
  // Step the accent away from its band text until both text and muted text clear AA
  // (bounded; stays ≥3:1 on the page background as a UI colour).
  for (let step = 0; step < 12; step++) {
    const a = toneColors("accent", next);
    if (contrastRatio(a.fg, a.bg) >= AA && contrastRatio(a.muted, a.bg) >= AA) break;
    const target = Math.min(21, contrastRatio(a.fg, a.bg) + 0.6);
    next.palette = { ...next.palette, accent: pushContrast(next.palette.accent, a.fg, target) };
  }
  return next;
}

/* ------------------------------------------------------------------ */
/* Blocks                                                              */
/* ------------------------------------------------------------------ */

/** Narrowest viewport we guarantee (px) and the gutter at that size. */
const MIN_VIEWPORT = 360;
const GUTTER = 20;
/** Minimum rendered px size of each heading level at MIN_VIEWPORT (from the clamp() scale). */
const MIN_HEADING_PX: Record<1 | 2 | 3, number> = { 1: 40, 2: 30.4, 3: 19.2 };
/** Average glyph advance as a fraction of font size; wide display faces run ~0.62. */
const GLYPH = 0.62;

export function maxWordChars(level: 1 | 2 | 3, columnPx = MIN_VIEWPORT - GUTTER * 2): number {
  return Math.floor(columnPx / (MIN_HEADING_PX[level] * GLYPH));
}

const SHY = "\u00AD";
/** Insert soft hyphens so an over-long word can break instead of overflowing. */
export function softHyphenate(text: string, maxChars: number): string {
  return text.replace(/[^\s*]+/g, (word) => {
    const clean = word.replaceAll(SHY, "");
    if (clean.length <= maxChars) return word;
    const chunk = Math.max(4, maxChars - 2);
    const parts: string[] = [];
    for (let i = 0; i < clean.length; i += chunk) parts.push(clean.slice(i, i + chunk));
    return parts.join(SHY);
  });
}

function longestWord(text: string): number {
  return Math.max(0, ...text.split(/\s+/).map((w) => w.replace(/\*/g, "").split(SHY).reduce((m, s) => Math.max(m, s.length), 0)));
}

const HREF = /^(#[a-z0-9][a-z0-9-]*|\/[\w\-./]*(#[a-z0-9][a-z0-9-]*)?|https?:\/\/\S+|mailto:\S+@\S+|tel:[+\d\s()-]+)$/i;

function truncateWords(s: string, max: number): string {
  if (s.length <= max) return s;
  const cut = s.slice(0, max - 1);
  const sentence = cut.lastIndexOf(". ");
  if (sentence > max * 0.5) return cut.slice(0, sentence + 1);
  return cut.slice(0, cut.lastIndexOf(" ") > 0 ? cut.lastIndexOf(" ") : max - 1).replace(/[,;:\s]+$/, "") + "…";
}

function checkBlock(b: BlockNode): Issue[] {
  const issues: Issue[] = [];
  const parsed = BLOCK_PROP_SCHEMAS[b.kind].safeParse(b.props);
  if (!parsed.success) {
    issues.push({ family: "schema", message: parsed.error.issues.map((i) => `${i.path.join(".")}: ${i.message}`).join("; ") });
    return issues;
  }
  switch (b.kind) {
    case "heading": {
      const limit = maxWordChars(b.props.level);
      if (longestWord(b.props.text) > limit)
        issues.push({ family: "overflow", message: `word longer than ${limit} chars overflows at ${MIN_VIEWPORT}px` });
      if (b.props.level === 1 && b.props.text.replace(/\*/g, "").length > 90)
        issues.push({ family: "overflow", message: "h1 longer than 90 chars wraps past one viewport on mobile" });
      if ((b.props.text.match(/\*/g)?.length ?? 0) % 2 === 1)
        issues.push({ family: "schema", message: "unbalanced *emphasis* marker" });
      break;
    }
    case "text":
      if (b.props.text.length > 420) issues.push({ family: "contrast", message: "paragraph over 420 chars hurts readability over graphics" });
      if (longestWord(b.props.text) > 28) issues.push({ family: "overflow", message: "unbreakable token over 28 chars" });
      break;
    case "cta":
    case "link":
      if (!HREF.test(b.props.href)) issues.push({ family: "schema", message: `invalid href "${b.props.href}"` });
      break;
    case "phrase":
      if (b.props.text.length > 32) issues.push({ family: "overflow", message: "kinetic phrase over 32 chars" });
      break;
    case "card":
      if (longestWord(b.props.title) > maxWordChars(3, 280)) issues.push({ family: "overflow", message: "card title word too long" });
      break;
    case "media":
      if (b.props.alt.trim().length < 8) issues.push({ family: "alignment", message: "media alt text not descriptive" });
      break;
    default:
      break;
  }
  return issues;
}

function patchBlock(b: BlockNode): BlockNode {
  const schema = BLOCK_PROP_SCHEMAS[b.kind];
  // Coerce strings into their declared bounds before re-parsing.
  const raw: Record<string, unknown> = { ...(b.props as Record<string, unknown>) };
  const shape = (schema as unknown as { shape: Record<string, { _def: unknown }> }).shape;
  for (const [k, v] of Object.entries(raw)) {
    if (typeof v !== "string") continue;
    const def = shape[k]?._def as { checks?: Array<{ kind: string; value: number }>; innerType?: { _def: { checks?: Array<{ kind: string; value: number }> } } } | undefined;
    const checks = def?.checks ?? def?.innerType?._def.checks ?? [];
    const max = checks.find((c) => c.kind === "max")?.value;
    if (max && v.length > max) raw[k] = truncateWords(v, max);
  }
  let props = schema.safeParse(raw).success ? (schema.parse(raw) as Record<string, unknown>) : raw;

  switch (b.kind) {
    case "heading": {
      let text = String(props.text ?? "Untitled");
      if ((text.match(/\*/g)?.length ?? 0) % 2 === 1) text = text.replace(/\*/g, "");
      const level = (props.level as 1 | 2 | 3) ?? 2;
      if (level === 1 && text.replace(/\*/g, "").length > 90) text = truncateWords(text, 90);
      text = softHyphenate(text, maxWordChars(level));
      props = { ...props, text };
      break;
    }
    case "text":
      props = { ...props, text: softHyphenate(truncateWords(String(props.text), 420), 28) };
      break;
    case "cta":
    case "link":
      if (!HREF.test(String(props.href))) props = { ...props, href: "#contact" };
      break;
    case "phrase":
      props = { ...props, text: truncateWords(String(props.text), 32) };
      break;
    case "card":
      props = { ...props, title: softHyphenate(String(props.title), maxWordChars(3, 280)) };
      break;
    case "media":
      if (String(props.alt ?? "").trim().length < 8) props = { ...props, alt: `Abstract ${String(props.visual)} visual` };
      break;
    default:
      break;
  }
  return { ...b, props } as BlockNode;
}

function auditBlocks(blocks: BlockNode[], path: string, out: NodeRecord[]): BlockNode[] {
  return blocks.map((b) => {
    const withChildren = b.children ? { ...b, children: auditBlocks(b.children, `${path}/${b.id}`, out) } : b;
    return refine(withChildren as BlockNode, `${path}/${b.id}`, "block", checkBlock, patchBlock, out);
  });
}

/* ------------------------------------------------------------------ */
/* Sections                                                            */
/* ------------------------------------------------------------------ */

type Need = Partial<Record<BlockKind, number>>;
export const REQUIRED: Record<SectionComponent, Need> = {
  ShaderHeroStage: { heading: 1, text: 1, cta: 1 },
  EditorialSplitBand: { heading: 1, text: 1, media: 1 },
  BentoShowcaseGrid: { heading: 1, card: 4 },
  MotionFeatureStrip: { phrase: 4 },
  InteractiveSpotlightStage: { heading: 1, feature: 2, media: 1 },
  MinimalFooterCTA: { heading: 1, cta: 1 },
};

/** Rows of the 6-col bento grid; returns the leftover columns of the last row (0 = tiles cleanly). */
export function bentoRows(spans: BentoSpan[]): { rows: BentoSpan[][]; leftover: number } {
  const rows: BentoSpan[][] = [];
  let row: BentoSpan[] = [];
  let used = 0;
  for (const s of spans) {
    const w = BENTO_SPAN_COLUMNS[s];
    if (used + w > 6) {
      rows.push(row);
      row = [];
      used = 0;
    }
    row.push(s);
    used += w;
  }
  if (row.length) rows.push(row);
  const gaps = rows.map((r) => 6 - r.reduce((n, s) => n + BENTO_SPAN_COLUMNS[s], 0));
  return { rows, leftover: gaps.reduce((a, b) => a + b, 0) };
}

/** Effective background behind hero copy: shader colour seen through the scrim. */
export function heroBackdrops(section: SectionNode, art: ArtDirection): string[] {
  const t = toneColors(section.tone, art);
  const s = section.scrim;
  const coverage = section.variant === "centered" ? s * 0.55 : (Math.min(0.92, s + 0.25) + s * 0.55) / 2;
  return art.graphics.shaderColors.map((c) => mixHex(c, t.bg, coverage));
}

/** Lowest scrim (≤0.9) that puts hero copy at AA over every shader colour; switch to the
 * stronger left-wash layout if the centred one can't get there. */
export function fitHeroScrim(s: SectionNode, art: ArtDirection): SectionNode {
  const worst = (n: SectionNode) => Math.min(...heroBackdrops(n, art).map((bg) => contrastRatio(art.palette.ink, bg)));
  for (const variant of s.variant === "centered" ? (["centered", "default"] as const) : ([s.variant] as const)) {
    for (let scrim = Math.max(s.scrim, 0.2); scrim <= 0.9001; scrim += 0.02) {
      const cand = { ...s, variant, scrim: Math.round(scrim * 100) / 100 };
      if (worst(cand) >= AA) return cand;
    }
  }
  return { ...s, variant: s.variant === "centered" ? "default" : s.variant, scrim: 0.9 };
}

function sectionChecker(art: ArtDirection): Check<SectionNode> {
  return (s) => {
    const issues: Issue[] = [];
    const parsed = SectionNodeSchema.safeParse(s);
    if (!parsed.success) issues.push({ family: "schema", message: parsed.error.issues.map((i) => `${i.path.join(".")}: ${i.message}`).join("; ") });

    for (const [kind, min] of Object.entries(REQUIRED[s.component]) as Array<[BlockKind, number]>) {
      const have = blocksOf(s.children, kind).length;
      if (have < min) issues.push({ family: "structure", message: `${s.component} needs ≥${min} ${kind} (has ${have})` });
    }
    const ids = new Set<string>();
    const walk = (bs: BlockNode[]) =>
      bs.forEach((b) => {
        if (ids.has(b.id)) issues.push({ family: "structure", message: `duplicate block id ${b.id}` });
        ids.add(b.id);
        if (b.children) walk(b.children);
      });
    walk(s.children);

    const t = toneColors(s.tone, art);
    const fg = contrastRatio(t.fg, t.bg);
    if (fg < AA) issues.push({ family: "contrast", message: `${s.tone} tone text ${fg.toFixed(2)}:1` });

    if (s.component === "ShaderHeroStage") {
      const worst = Math.min(...heroBackdrops(s, art).map((bg) => contrastRatio(art.palette.ink, bg)));
      if (worst < AA) issues.push({ family: "contrast", message: `hero copy over shader ${worst.toFixed(2)}:1 < ${AA}:1 (scrim ${s.scrim})` });
      const h = blocksOf(s.children, "heading")[0];
      if (h && h.props.level !== 1) issues.push({ family: "structure", message: "hero heading must be h1" });
      if (h && !h.props.text.includes("*")) issues.push({ family: "alignment", message: "hero headline lacks the signature emphasis treatment" });
    }
    if (s.component === "BentoShowcaseGrid") {
      const { leftover } = bentoRows(blocksOf(s.children, "card").map((c) => c.props.span));
      if (leftover > 0) issues.push({ family: "overflow", message: `bento rows leave ${leftover} empty column(s) on desktop` });
      if (blocksOf(s.children, "card").filter((c) => c.props.emphasis).length > 1)
        issues.push({ family: "alignment", message: "more than one emphasis card dilutes the accent" });
    }
    if (s.component === "EditorialSplitBand") {
      const m = blocksOf(s.children, "media")[0];
      if (m && m.props.visual !== art.graphics.model)
        issues.push({ family: "alignment", message: `editorial media "${m.props.visual}" ≠ art model "${art.graphics.model}"` });
    }
    if (s.component !== "ShaderHeroStage") {
      for (const h of blocksOf(s.children, "heading")) {
        if (h.props.level === 1) issues.push({ family: "structure", message: "only the hero may carry an h1" });
        if (!h.props.eyebrow) issues.push({ family: "alignment", message: "section heading missing its eyebrow label" });
      }
    }
    return issues;
  };
}

const TITLE = (id: string) => id.replace(/-/g, " ").replace(/^\w/, (c) => c.toUpperCase());

function filler(s: SectionNode, kind: BlockKind, n: number, art: ArtDirection): BlockNode {
  const id = `${s.id}-${kind}-fill-${n}`;
  const mood = art.mood[0] ?? "considered";
  switch (kind) {
    case "heading":
      return { type: "block", id, kind, props: { text: `${TITLE(s.id)}, *${mood}*.`, level: s.component === "ShaderHeroStage" ? 1 : 2, eyebrow: TITLE(s.id) } };
    case "text":
      return { type: "block", id, kind, props: { text: `${art.name} keeps every detail ${mood} and deliberate.` } };
    case "cta":
      return { type: "block", id, kind, props: { label: "Get in touch", href: "#contact", variant: "primary" } };
    case "media":
      return { type: "block", id, kind, props: { visual: art.graphics.model, alt: `Abstract ${art.graphics.model} in ${mood} light` } };
    case "card":
      return { type: "block", id, kind, props: { title: `${TITLE(mood)} detail`, body: `Another facet of ${art.name}, held to the same standard.`, span: "md", emphasis: false } };
    case "feature":
      return { type: "block", id, kind, props: { title: `${TITLE(mood)} by default`, body: `Considered from the first sketch to the final pixel.` } };
    case "phrase":
      return { type: "block", id, kind, props: { text: TITLE(art.mood[n % art.mood.length] ?? "Craft") } };
    case "stat":
      return { type: "block", id, kind, props: { value: String(n + 1).padStart(2, "0"), label: "Step" } };
    case "link":
      return { type: "block", id, kind, props: { label: "Top", href: "#main" } };
  }
}

/** Re-pack bento spans so every desktop row fills all 6 columns. */
export function retileBento(spans: BentoSpan[]): BentoSpan[] {
  const out = [...spans];
  const { rows } = bentoRows(out);
  let i = 0;
  for (const row of rows) {
    const used = row.reduce((n, s) => n + BENTO_SPAN_COLUMNS[s], 0);
    const gap = 6 - used;
    if (gap > 0) {
      const lastIdx = i + row.length - 1;
      const target = BENTO_SPAN_COLUMNS[out[lastIdx]!] + gap;
      const fit = (Object.entries(BENTO_SPAN_COLUMNS) as Array<[BentoSpan, number]>).find(([, w]) => w === target);
      if (fit) out[lastIdx] = fit[0];
      else if (row.length === 1) out[lastIdx] = "xl";
      else {
        // e.g. [sm, sm] → [md, md]
        const each = (Object.entries(BENTO_SPAN_COLUMNS) as Array<[BentoSpan, number]>).find(([, w]) => w * row.length === 6);
        for (let k = i; k <= lastIdx; k++) out[k] = each ? each[0] : "xl";
      }
    }
    i += row.length;
  }
  return out;
}

function sectionPatcher(art: ArtDirection): Patch<SectionNode> {
  return (s, issues) => {
    let next: SectionNode = { ...s, children: [...s.children] };
    const fams = new Set(issues.map((i) => i.family));

    // structure: add missing blocks, de-duplicate ids, fix heading levels
    for (const [kind, min] of Object.entries(REQUIRED[s.component]) as Array<[BlockKind, number]>) {
      for (let n = blocksOf(next.children, kind).length; n < min; n++) next.children.push(filler(next, kind, n, art));
    }
    const seen = new Set<string>();
    const dedupe = (bs: BlockNode[]): BlockNode[] =>
      bs.map((b) => {
        let id = b.id;
        for (let k = 2; seen.has(id); k++) id = `${b.id}-${k}`;
        seen.add(id);
        return { ...b, id, ...(b.children ? { children: dedupe(b.children) } : {}) } as BlockNode;
      });
    next.children = dedupe(next.children);
    next.children = next.children.map((b) => {
      if (b.kind !== "heading") return b;
      const level = s.component === "ShaderHeroStage" ? 1 : b.props.level === 1 ? 2 : b.props.level;
      const eyebrow = b.props.eyebrow ?? (s.component === "ShaderHeroStage" ? undefined : TITLE(s.id));
      let text = b.props.text;
      if (s.component === "ShaderHeroStage" && !text.includes("*")) {
        const words = text.split(" ");
        const last = words.pop() ?? text;
        const m = /^(.*?)([.!?…]*)$/.exec(last)!;
        text = [...words, `*${m[1]}*${m[2]}`].join(" ");
      }
      return { ...b, props: { ...b.props, level, text, ...(eyebrow ? { eyebrow } : {}) } };
    });

    // contrast
    if (fams.has("contrast")) {
      if (contrastRatio(toneColors(next.tone, art).fg, toneColors(next.tone, art).bg) < AA) next = { ...next, tone: "base" };
      if (s.component === "ShaderHeroStage") next = fitHeroScrim(next, art);
    }

    // overflow: bento tiling
    if (s.component === "BentoShowcaseGrid") {
      const cards = blocksOf(next.children, "card");
      const spans = retileBento(cards.map((c) => c.props.span));
      let ci = 0;
      let emphasised = false;
      next.children = next.children.map((b) => {
        if (b.kind !== "card") return b;
        const span = spans[ci++] ?? b.props.span;
        const emphasis = b.props.emphasis && !emphasised;
        if (emphasis) emphasised = true;
        return { ...b, props: { ...b.props, span, emphasis } };
      });
    }

    // alignment
    if (s.component === "EditorialSplitBand") {
      next.children = next.children.map((b) =>
        b.kind === "media" ? { ...b, props: { ...b.props, visual: art.graphics.model } } : b,
      );
    }
    return SectionNodeSchema.parse(next);
  };
}

/* ------------------------------------------------------------------ */
/* Page                                                                */
/* ------------------------------------------------------------------ */

function collectAnchors(page: PageNode): Set<string> {
  const ids = new Set(["main", "top"]);
  page.sections.forEach((s) => ids.add(s.id));
  return ids;
}

/** slug → anchors on that page, for every page of the site. */
type SiteIndex = Map<string, Set<string>>;
function indexSite(pages: readonly PageNode[]): SiteIndex {
  return new Map(pages.map((p) => [normalizePath(p.slug), collectAnchors(p)]));
}

/** Does an internal href resolve, seen from `from`? External links always "resolve". */
export function resolves(href: string, from: PageNode, index: SiteIndex): boolean {
  if (!href.startsWith("/") && !href.startsWith("#")) return true;
  const { path, anchor } = splitHref(href);
  const target = path === null ? normalizePath(from.slug) : normalizePath(path);
  const anchors = index.get(target);
  if (!anchors) return false;
  return anchor === null || anchor === "" || anchors.has(anchor);
}

/** Closest working replacement for a dead internal link. */
function repairHref(href: string, from: PageNode, index: SiteIndex): string {
  const { path, anchor } = splitHref(href);
  const target = path === null ? normalizePath(from.slug) : normalizePath(path);
  const anchors = index.get(target);
  if (anchors && path !== null) return target; // page exists, anchor doesn't → page top
  if (anchor && index.get(normalizePath(from.slug))?.has(anchor)) return `#${anchor}`;
  return index.get(normalizePath(from.slug))?.has("contact") ? "#contact" : "#main";
}

function pageChecker(index: SiteIndex): Check<PageNode> {
  return (page) => {
    const issues: Issue[] = [];
    const first = page.sections[0];
    const last = page.sections[page.sections.length - 1];
    if (first?.component !== "ShaderHeroStage") issues.push({ family: "structure", message: "page must open with ShaderHeroStage" });
    if (last?.component !== "MinimalFooterCTA") issues.push({ family: "structure", message: "page must close with MinimalFooterCTA" });
    const ids = new Set<string>();
    for (const s of page.sections) {
      if (ids.has(s.id)) issues.push({ family: "structure", message: `duplicate section id ${s.id}` });
      ids.add(s.id);
    }
    const live = new Map(index);
    live.set(normalizePath(page.slug), collectAnchors(page));
    const walk = (bs: BlockNode[]) =>
      bs.forEach((b) => {
        if ((b.kind === "cta" || b.kind === "link") && !resolves(b.props.href, page, live))
          issues.push({ family: "structure", message: `dead link ${b.props.href}` });
        if (b.children) walk(b.children);
      });
    page.sections.forEach((s) => walk(s.children));
    for (let i = 1; i < page.sections.length; i++) {
      const a = page.sections[i - 1]!;
      const b = page.sections[i]!;
      if (a.tone === b.tone && a.tone !== "base") issues.push({ family: "alignment", message: `adjacent ${a.tone} bands (${a.id}, ${b.id}) blur together` });
    }
    return issues;
  };
}

function pagePatcher(index: SiteIndex): Patch<PageNode> {
  return (page) => {
    let sections = [...page.sections];
    const hero = sections.findIndex((s) => s.component === "ShaderHeroStage");
    if (hero > 0) sections.unshift(...sections.splice(hero, 1));
    const footer = sections.findIndex((s) => s.component === "MinimalFooterCTA");
    if (footer >= 0 && footer !== sections.length - 1) sections.push(...sections.splice(footer, 1));
    const seen = new Set<string>();
    sections = sections.map((s) => {
      let id = s.id;
      for (let k = 2; seen.has(id); k++) id = `${s.id}-${k}`;
      seen.add(id);
      return { ...s, id };
    });
    for (let i = 1; i < sections.length; i++) {
      const prev = sections[i - 1]!;
      const cur = sections[i]!;
      if (prev.tone === cur.tone && cur.tone !== "base") sections[i] = { ...cur, tone: "base" };
    }
    const draft = { ...page, sections };
    const live = new Map(index);
    live.set(normalizePath(draft.slug), collectAnchors(draft));
    const fix = (bs: BlockNode[]): BlockNode[] =>
      bs.map((b) => {
        const kids = b.children ? { children: fix(b.children) } : {};
        if ((b.kind === "cta" || b.kind === "link") && !resolves(b.props.href, draft, live))
          return { ...b, ...kids, props: { ...b.props, href: repairHref(b.props.href, draft, live) } } as BlockNode;
        return { ...b, ...kids } as BlockNode;
      });
    return { ...draft, sections: draft.sections.map((s) => ({ ...s, children: fix(s.children) })) };
  };
}

/* ------------------------------------------------------------------ */
/* Site                                                                */
/* ------------------------------------------------------------------ */

function checkSite(spec: SiteSpec): Issue[] {
  const issues: Issue[] = [];
  const slugs = spec.pages.map((p) => normalizePath(p.slug));
  if (new Set(slugs).size !== slugs.length) issues.push({ family: "structure", message: "duplicate page slugs" });
  if (!slugs.includes("/")) issues.push({ family: "structure", message: "no page at /" });
  if (spec.pages.length > 1) {
    if (!spec.nav) issues.push({ family: "structure", message: "multi-page site without navigation" });
    else {
      const index = indexSite(spec.pages);
      const home = spec.pages.find((p) => normalizePath(p.slug) === "/") ?? spec.pages[0]!;
      for (const item of spec.nav) {
        // "#x" nav items are resolved per page; require the anchor on every page.
        const ok = item.href.startsWith("#")
          ? spec.pages.every((p) => resolves(item.href, p, index))
          : resolves(item.href, home, index);
        if (!ok) issues.push({ family: "structure", message: `nav item "${item.label}" → ${item.href} does not resolve` });
      }
      const linked = new Set(spec.nav.map((n) => splitHref(n.href).path).filter((p): p is string => p !== null).map(normalizePath));
      for (const s of slugs) if (!linked.has(s)) issues.push({ family: "structure", message: `page ${s} unreachable from navigation` });
    }
  }
  return issues;
}

function patchSite(spec: SiteSpec): SiteSpec {
  const seen = new Set<string>();
  const pages = spec.pages.filter((p) => {
    const s = normalizePath(p.slug);
    if (seen.has(s)) return false;
    seen.add(s);
    return true;
  });
  if (!seen.has("/") && pages[0]) pages[0] = { ...pages[0], slug: "/" };
  if (pages.length < 2) return { ...spec, pages };
  const label = (p: PageNode) => (normalizePath(p.slug) === "/" ? "Home" : p.title.split(/\s+[—–-]\s+/)[0]!.slice(0, 24) || p.id);
  const nav: NavItem[] = pages.map((p) => ({ label: label(p), href: normalizePath(p.slug) }));
  if (pages.every((p) => collectAnchors(p).has("contact"))) nav.push({ label: "Contact", href: "#contact" });
  return { ...spec, pages, nav: nav.slice(0, 7) };
}

/* ------------------------------------------------------------------ */
/* Entry                                                               */
/* ------------------------------------------------------------------ */

export function critique(spec: SiteSpec, art: ArtDirection): { spec: SiteSpec; art: ArtDirection; report: CritiqueReport } {
  const records: NodeRecord[] = [];
  const fixedArt = refine(art, "art", "art", checkArt, patchArt, records);
  const checkSection = sectionChecker(fixedArt);
  const patchSection = sectionPatcher(fixedArt);

  const pages = spec.pages.map((page) => {
    const sections = page.sections.map((s) => {
      const path = `${page.id}/${s.id}`;
      const withKids: SectionNode = { ...s, children: auditBlocks(s.children, path, records) };
      const fixed = refine(withKids, path, "section", checkSection, patchSection, records);
      // Blocks a section patch introduced are audited too (never re-auditing ones already passed).
      const known = new Set(withKids.children.map((b) => b.id));
      const added = fixed.children.filter((b) => !known.has(b.id));
      if (!added.length) return fixed;
      const audited = new Map(auditBlocks(added, path, records).map((b) => [b.id, b]));
      return { ...fixed, children: fixed.children.map((b) => audited.get(b.id) ?? b) };
    });
    return { ...page, sections };
  });

  // Pages are audited against the whole site so cross-page links resolve.
  const index = indexSite(pages);
  const auditedPages = pages.map((page) => refine(page, page.id, "page", pageChecker(index), pagePatcher(index), records));
  const site = refine({ ...spec, pages: auditedPages }, "site", "site", checkSite, patchSite, records);

  const finalSpec = parseSiteSpec(site);
  const report: CritiqueReport = {
    passesCap: MAX_PASSES,
    nodes: records.length,
    patched: records.filter((r) => r.status === "patched").length,
    unresolved: records.filter((r) => r.status === "unresolved").length,
    records,
  };
  return { spec: finalSpec, art: ArtDirectionSchema.parse(fixedArt), report };
}
