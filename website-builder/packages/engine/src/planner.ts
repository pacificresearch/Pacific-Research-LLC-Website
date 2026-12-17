/**
 * Pass 1b — recursive plan & expand.
 *
 * The planner works on *intents*: each intent knows how to expand itself into
 * a schema node plus child intents, which are expanded the same way until
 * only leaf blocks remain. Site → pages → sections → blocks → nested blocks.
 */
import {
  parseSiteSpec,
  type ArtDirection,
  type BlockKind,
  type BlockNode,
  type BlockPropsMap,
  type PageNode,
  type SectionComponent,
  type SectionNode,
  type SiteSpec,
} from "@wsb/schema";
import { writeCopy, type CopyDeck } from "./copy.js";
import { Rng } from "./rng.js";

export interface PlanContext {
  art: ArtDirection;
  copy: CopyDeck;
  rng: Rng;
  site: string;
}

export type Intent =
  | { level: "site" }
  | { level: "page"; slug: string }
  | { level: "section"; id: string; component: SectionComponent; tone: SectionNode["tone"]; variant: SectionNode["variant"] }
  | { level: "block"; id: string; kind: BlockKind; props: BlockPropsMap[BlockKind]; children?: Intent[] };

type Expanded = SiteSpec | PageNode | SectionNode | BlockNode;

/** Recursive expansion: every intent expands its children with the same function. */
export function expand(intent: Intent, ctx: PlanContext, depth = 0): Expanded {
  if (depth > 8) throw new Error("Planner recursion limit exceeded");
  switch (intent.level) {
    case "site":
      return {
        version: 1,
        site: ctx.site,
        title: ctx.art.name.slice(0, 70),
        generatedAt: new Date().toISOString(),
        pages: [expand({ level: "page", slug: "/" }, ctx, depth + 1) as PageNode],
      };
    case "page":
      return {
        type: "page",
        id: "home",
        slug: intent.slug,
        title: `${ctx.art.name} — ${stripMarks(ctx.copy.hero.title)}`.slice(0, 70),
        description: stripMarks(ctx.copy.hero.lead).slice(0, 170),
        sections: sectionIntents(ctx).map((s) => expand(s, ctx, depth + 1) as SectionNode),
      };
    case "section":
      return {
        type: "section",
        id: intent.id,
        component: intent.component,
        tone: intent.tone,
        variant: intent.variant,
        scrim: intent.component === "ShaderHeroStage" ? (ctx.art.scheme === "light" ? 0.3 : 0.4) : 0.35,
        children: blockIntents(intent, ctx).map((b) => expand(b, ctx, depth + 1) as BlockNode),
      };
    case "block": {
      const node = { type: "block", id: intent.id, kind: intent.kind, props: intent.props } as BlockNode;
      if (intent.children?.length) node.children = intent.children.map((c) => expand(c, ctx, depth + 1) as BlockNode);
      return node;
    }
  }
}

export const stripMarks = (s: string) => s.replace(/\*/g, "");

/** Section rhythm. Tones alternate so adjacent bands always separate visually. */
function sectionIntents(ctx: PlanContext): Intent[] {
  const light = ctx.art.scheme === "light";
  const kineticTone: SectionNode["tone"] = ctx.art.motion.intensity > 0.6 ? "accent" : "inverse";
  return [
    { level: "section", id: "hero", component: "ShaderHeroStage", tone: "base", variant: ctx.rng.next() > 0.7 ? "centered" : "default" },
    { level: "section", id: "approach", component: "EditorialSplitBand", tone: "surface", variant: "default" },
    { level: "section", id: "capabilities", component: "BentoShowcaseGrid", tone: "base", variant: "default" },
    { level: "section", id: "principles", component: "MotionFeatureStrip", tone: light ? "inverse" : kineticTone, variant: "default" },
    { level: "section", id: "focus", component: "InteractiveSpotlightStage", tone: "surface", variant: "default" },
    { level: "section", id: "contact", component: "MinimalFooterCTA", tone: "base", variant: "default" },
  ];
}

let counter = new Map<string, number>();
function bid(section: string, kind: BlockKind): string {
  const key = `${section}-${kind}`;
  const n = (counter.get(key) ?? 0) + 1;
  counter.set(key, n);
  return `${key}-${n}`;
}

function block<K extends BlockKind>(section: string, kind: K, props: BlockPropsMap[K], children?: Intent[]): Intent {
  return { level: "block", id: bid(section, kind), kind, props, ...(children ? { children } : {}) };
}

/** Bento rows that always tile the 6-column grid. */
const BENTO_PATTERNS: Array<Array<"sm" | "md" | "lg" | "xl">> = [
  ["lg", "sm", "md", "md", "xl"],
  ["sm", "lg", "md", "md", "xl"],
  ["md", "md", "lg", "sm", "xl"],
  ["xl", "lg", "sm", "md", "md"],
];

function blockIntents(s: Extract<Intent, { level: "section" }>, ctx: PlanContext): Intent[] {
  const c = ctx.copy;
  const id = s.id;
  switch (s.component) {
    case "ShaderHeroStage":
      return [
        block(id, "heading", { text: c.hero.title, level: 1, eyebrow: c.hero.eyebrow }),
        block(id, "text", { text: c.hero.lead }),
        block(id, "cta", { label: c.hero.primary, href: "#contact", variant: "primary" }),
        block(id, "cta", { label: c.hero.secondary, href: "#capabilities", variant: "ghost" }),
        ...c.rhythm.steps.map(([label], i) => block(id, "stat", { value: String(i + 1).padStart(2, "0"), label })),
      ];
    case "EditorialSplitBand":
      return [
        block(id, "heading", { text: c.approach.title, level: 2, eyebrow: c.approach.eyebrow }),
        block(id, "text", { text: c.approach.paras[0] }),
        block(id, "text", { text: c.approach.paras[1] }),
        block(id, "media", { visual: ctx.art.graphics.model, caption: c.approach.caption, alt: c.approach.alt }),
        block(id, "cta", { label: c.approach.cta, href: "#principles", variant: "ghost" }),
      ];
    case "BentoShowcaseGrid": {
      const pattern = ctx.rng.pick(BENTO_PATTERNS);
      const emphasisAt = ctx.rng.pick([0, 1, 2]);
      return [
        block(id, "heading", { text: c.showcase.title, level: 2, eyebrow: c.showcase.eyebrow }),
        block(id, "text", { text: c.showcase.intro }),
        ...c.showcase.cards.map((card, i) =>
          block(id, "card", {
            title: card.title,
            body: card.body,
            span: pattern[i] ?? "md",
            tag: card.tag,
            emphasis: i === emphasisAt,
          }),
        ),
      ];
    }
    case "MotionFeatureStrip":
      return [
        block(id, "heading", { text: c.rhythm.title, level: 2, eyebrow: c.rhythm.eyebrow }),
        ...c.rhythm.phrases.map((p) => block(id, "phrase", { text: p })),
        ...c.rhythm.steps.map(([title, body]) => block(id, "feature", { title, body })),
      ];
    case "InteractiveSpotlightStage":
      return [
        block(id, "heading", { text: c.spotlight.title, level: 2, eyebrow: c.spotlight.eyebrow }),
        block(id, "text", { text: c.spotlight.intro }),
        ...c.spotlight.features.map(([title, body]) => block(id, "feature", { title, body })),
        block(id, "media", { visual: spotlightModel(ctx.art.graphics.model), alt: c.spotlight.alt }),
        block(id, "cta", { label: c.spotlight.cta, href: "#contact", variant: "primary" }),
      ];
    case "MinimalFooterCTA":
      return [
        block(id, "heading", { text: c.closing.title, level: 2, eyebrow: c.closing.eyebrow }),
        block(id, "text", { text: c.closing.body }),
        block(id, "cta", { label: c.closing.cta, href: "mailto:hello@example.com", variant: "primary" }),
        block(id, "link", { label: "Approach", href: "#approach" }),
        block(id, "link", { label: "Capabilities", href: "#capabilities" }),
        block(id, "link", { label: "Principles", href: "#principles" }),
        block(id, "link", { label: "Back to top", href: "#main" }),
      ];
  }
}

/** The spotlight shows a complementary form so the two 3D stages differ. */
function spotlightModel(primary: ArtDirection["graphics"]["model"]): ArtDirection["graphics"]["model"] {
  const order = ["orb", "crystal", "torus", "waves"] as const;
  return order[(order.indexOf(primary) + 2) % order.length]!;
}

export function planSite(art: ArtDirection, site: string): SiteSpec {
  counter = new Map();
  const ctx: PlanContext = { art, copy: writeCopy(art, `${site}:${art.direction}`), rng: new Rng(`${site}:${art.direction}:plan`), site };
  return parseSiteSpec(expand({ level: "site" }, ctx));
}
