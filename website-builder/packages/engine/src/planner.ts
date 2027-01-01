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

export const PAGE_KINDS = ["home", "work", "about"] as const;
export type PageKind = (typeof PAGE_KINDS)[number];

export const PAGE_META: Record<PageKind, { slug: string; label: string }> = {
  home: { slug: "/", label: "Home" },
  work: { slug: "/work", label: "Work" },
  about: { slug: "/about", label: "About" },
};

export interface PlanContext {
  art: ArtDirection;
  copy: CopyDeck;
  rng: Rng;
  site: string;
  pages: readonly PageKind[];
}

const has = (ctx: PlanContext, k: PageKind) => ctx.pages.includes(k);
const multi = (ctx: PlanContext) => ctx.pages.length > 1;

export type Intent =
  | { level: "site" }
  | { level: "page"; kind: PageKind }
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
        ...(multi(ctx)
          ? {
              nav: [
                ...ctx.pages.map((k) => ({ label: PAGE_META[k].label, href: PAGE_META[k].slug })),
                { label: "Contact", href: "#contact" },
              ],
            }
          : {}),
        pages: ctx.pages.map((kind) => expand({ level: "page", kind }, ctx, depth + 1) as PageNode),
      };
    case "page": {
      const hero = intent.kind === "home" ? ctx.copy.hero : intent.kind === "work" ? ctx.copy.work.hero : ctx.copy.about.hero;
      return {
        type: "page",
        id: intent.kind,
        slug: PAGE_META[intent.kind].slug,
        title: (intent.kind === "home"
          ? `${ctx.art.name} — ${stripMarks(hero.title)}`
          : `${PAGE_META[intent.kind].label} — ${ctx.art.name}`
        ).slice(0, 70),
        description: stripMarks(hero.lead).slice(0, 170),
        sections: sectionIntents(intent.kind, ctx).map((s) => expand(s, ctx, depth + 1) as SectionNode),
      };
    }
    case "section":
      return {
        type: "section",
        id: intent.id,
        component: intent.component,
        tone: intent.tone,
        variant: intent.variant,
        scrim: intent.component === "ShaderHeroStage" ? (ctx.art.scheme === "light" ? 0.3 : 0.4) : 0.35,
        children: blockIntents(intent as SectionIntent, ctx).map((b) => expand(b, ctx, depth + 1) as BlockNode),
      };
    case "block": {
      const node = { type: "block", id: intent.id, kind: intent.kind, props: intent.props } as BlockNode;
      if (intent.children?.length) node.children = intent.children.map((c) => expand(c, ctx, depth + 1) as BlockNode);
      return node;
    }
  }
}

export const stripMarks = (s: string) => s.replace(/\*/g, "");

type SectionIntent = Extract<Intent, { level: "section" }> & { page: PageKind };

/** Section rhythm per page. Tones alternate so adjacent bands always separate visually. */
function sectionIntents(kind: PageKind, ctx: PlanContext): Intent[] {
  const light = ctx.art.scheme === "light";
  const kineticTone: SectionNode["tone"] = light ? "inverse" : ctx.art.motion.intensity > 0.6 ? "accent" : "inverse";
  const S = (id: string, component: SectionComponent, tone: SectionNode["tone"], variant: SectionNode["variant"] = "default"): SectionIntent => ({
    level: "section", id, component, tone, variant, page: kind,
  });
  switch (kind) {
    case "home":
      return [
        S("hero", "ShaderHeroStage", "base", ctx.rng.next() > 0.7 ? "centered" : "default"),
        S("approach", "EditorialSplitBand", "surface"),
        S("capabilities", "BentoShowcaseGrid", "base"),
        S("principles", "MotionFeatureStrip", kineticTone),
        S("focus", "InteractiveSpotlightStage", "surface"),
        S("contact", "MinimalFooterCTA", "base"),
      ];
    case "work":
      return [
        S("hero", "ShaderHeroStage", "base", "centered"),
        S("services", "BentoShowcaseGrid", "surface"),
        S("focus", "InteractiveSpotlightStage", "base"),
        S("contact", "MinimalFooterCTA", "surface"),
      ];
    case "about":
      return [
        S("hero", "ShaderHeroStage", "base"),
        S("story", "EditorialSplitBand", "surface"),
        S("principles", "MotionFeatureStrip", kineticTone),
        S("process", "EditorialSplitBand", "surface", "reverse"),
        S("contact", "MinimalFooterCTA", "base"),
      ];
  }
}

let counter = new Map<string, number>();
function bid(section: string, kind: BlockKind): string {
  const key = `${section}-${kind}`;
  // ids only need to be unique within a section; the counter keeps them stable per run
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
const BENTO_PATTERNS_6: Array<Array<"sm" | "md" | "lg" | "xl">> = [
  ["lg", "sm", "md", "md", "sm", "lg"],
  ["sm", "lg", "lg", "sm", "md", "md"],
  ["md", "md", "sm", "sm", "sm", "xl"],
];

function blockIntents(s: SectionIntent, ctx: PlanContext): Intent[] {
  const c = ctx.copy;
  const id = s.id;
  const page = s.page;
  // Where cross-page CTAs point when the page exists, else an on-page anchor.
  const workHref = has(ctx, "work") && page !== "work" ? "/work" : "#capabilities";
  const aboutHref = has(ctx, "about") && page !== "about" ? "/about" : "#principles";
  switch (s.component) {
    case "ShaderHeroStage": {
      const hero = page === "home" ? c.hero : page === "work" ? c.work.hero : c.about.hero;
      const secondary =
        page === "home"
          ? { label: c.hero.secondary, href: has(ctx, "work") ? "/work" : "#capabilities" }
          : page === "work"
            ? { label: "Our approach", href: has(ctx, "about") ? "/about" : "/" }
            : { label: "See the work", href: has(ctx, "work") ? "/work" : "/" };
      return [
        block(id, "heading", { text: hero.title, level: 1, eyebrow: hero.eyebrow }),
        block(id, "text", { text: hero.lead }),
        block(id, "cta", { label: c.hero.primary, href: "#contact", variant: "primary" }),
        block(id, "cta", { ...secondary, variant: "ghost" }),
        ...(page === "home" ? c.rhythm.steps.map(([label], i) => block(id, "stat", { value: String(i + 1).padStart(2, "0"), label })) : []),
      ];
    }
    case "EditorialSplitBand": {
      if (page === "about") {
        const src = s.id === "process" ? c.about.process : c.about.story;
        const caption = s.id === "process" ? undefined : c.about.story.caption;
        return [
          block(id, "heading", { text: src.title, level: 2, eyebrow: src.eyebrow }),
          block(id, "text", { text: src.paras[0] }),
          block(id, "text", { text: src.paras[1] }),
          block(id, "media", { visual: ctx.art.graphics.model, alt: src.alt, ...(caption ? { caption } : {}) }),
          ...(s.id === "process" ? [block(id, "cta", { label: "Start a project", href: "#contact", variant: "primary" })] : []),
        ];
      }
      return [
        block(id, "heading", { text: c.approach.title, level: 2, eyebrow: c.approach.eyebrow }),
        block(id, "text", { text: c.approach.paras[0] }),
        block(id, "text", { text: c.approach.paras[1] }),
        block(id, "media", { visual: ctx.art.graphics.model, caption: c.approach.caption, alt: c.approach.alt }),
        block(id, "cta", { label: c.approach.cta, href: aboutHref, variant: "ghost" }),
      ];
    }
    case "BentoShowcaseGrid": {
      const src = page === "work" ? c.work.showcase : c.showcase;
      const pattern = ctx.rng.pick(src.cards.length >= 6 ? BENTO_PATTERNS_6 : BENTO_PATTERNS);
      const emphasisAt = ctx.rng.pick([0, 1, 2]);
      return [
        block(id, "heading", { text: src.title, level: 2, eyebrow: src.eyebrow }),
        block(id, "text", { text: src.intro }),
        ...src.cards.slice(0, pattern.length).map((card, i) =>
          block(id, "card", { title: card.title, body: card.body, span: pattern[i] ?? "md", tag: card.tag, emphasis: i === emphasisAt }),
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
    case "MinimalFooterCTA": {
      const links = multi(ctx)
        ? ctx.pages.map((k) => block(id, "link", { label: PAGE_META[k].label, href: PAGE_META[k].slug }))
        : [
            block(id, "link", { label: "Approach", href: "#approach" }),
            block(id, "link", { label: "Capabilities", href: workHref }),
            block(id, "link", { label: "Principles", href: "#principles" }),
          ];
      return [
        block(id, "heading", { text: c.closing.title, level: 2, eyebrow: c.closing.eyebrow }),
        block(id, "text", { text: c.closing.body }),
        block(id, "cta", { label: c.closing.cta, href: "mailto:hello@example.com", variant: "primary" }),
        ...links,
        block(id, "link", { label: "Back to top", href: "#main" }),
      ];
    }
  }
}

/** The spotlight shows a complementary form so the two 3D stages differ. */
function spotlightModel(primary: ArtDirection["graphics"]["model"]): ArtDirection["graphics"]["model"] {
  const order = ["orb", "crystal", "torus", "waves"] as const;
  return order[(order.indexOf(primary) + 2) % order.length]!;
}

export function planSite(art: ArtDirection, site: string, pages: readonly PageKind[] = PAGE_KINDS): SiteSpec {
  counter = new Map();
  const ordered = PAGE_KINDS.filter((k) => k === "home" || pages.includes(k));
  const ctx: PlanContext = {
    art,
    copy: writeCopy(art, `${site}:${art.direction}`),
    rng: new Rng(`${site}:${art.direction}:plan`),
    site,
    pages: ordered,
  };
  return parseSiteSpec(expand({ level: "site" }, ctx));
}
