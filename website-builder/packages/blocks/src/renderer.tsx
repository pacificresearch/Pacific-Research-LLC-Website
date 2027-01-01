import { Component, useEffect, useMemo, type ComponentType, type ErrorInfo, type ReactNode } from "react";
import {
  SECTION_COMPONENTS,
  parseArtDirection,
  normalizePath,
  parseSiteSpec,
  type ArtDirection,
  type PageNode,
  type SectionComponent,
  type SiteSpec,
} from "@wsb/schema";
import type { SectionComponentProps } from "./primitives/index.js";
import { ArtDirectionProvider } from "./theme.js";
import { useSitePath } from "./router.js";
import { SiteHeader } from "./primitives/SiteHeader.js";
import { ShaderHeroStage } from "./sections/ShaderHeroStage.js";
import { EditorialSplitBand } from "./sections/EditorialSplitBand.js";
import { BentoShowcaseGrid } from "./sections/BentoShowcaseGrid.js";
import { MotionFeatureStrip } from "./sections/MotionFeatureStrip.js";
import { InteractiveSpotlightStage } from "./sections/InteractiveSpotlightStage.js";
import { MinimalFooterCTA } from "./sections/MinimalFooterCTA.js";

export type SectionRenderer = ComponentType<SectionComponentProps>;

/** The shared Kit of Parts. Sites never mutate this; they override per name. */
export const SECTION_REGISTRY: Readonly<Record<SectionComponent, SectionRenderer>> = Object.freeze({
  ShaderHeroStage,
  EditorialSplitBand,
  BentoShowcaseGrid,
  MotionFeatureStrip,
  InteractiveSpotlightStage,
  MinimalFooterCTA,
});

export type OverrideMap = Partial<Record<SectionComponent, SectionRenderer>>;

/**
 * Turn the result of `import.meta.glob("./overrides/*.tsx", { eager: true })`
 * into an override map. A file `overrides/BentoShowcaseGrid.tsx` whose default
 * (or same-named) export is a component replaces that section for this site
 * only. Unknown names and malformed modules are ignored with a warning.
 */
export function collectOverrides(modules: Record<string, unknown>): OverrideMap {
  const out: OverrideMap = {};
  for (const [path, mod] of Object.entries(modules)) {
    const name = path.split("/").pop()?.replace(/\.(t|j)sx?$/, "") ?? "";
    if (!(SECTION_COMPONENTS as readonly string[]).includes(name)) {
      console.warn(`[wsb] overrides/${name}: not a known section component — ignored.`);
      continue;
    }
    const m = (mod ?? {}) as Record<string, unknown>;
    const candidate = m.default ?? m[name];
    if (typeof candidate === "function" || (typeof candidate === "object" && candidate !== null)) {
      out[name as SectionComponent] = candidate as SectionRenderer;
    } else {
      console.warn(`[wsb] overrides/${name}: no default export — falling back to the shared component.`);
    }
  }
  return out;
}

/** Local override first, shared registry second. */
export function resolveSection(name: SectionComponent, overrides: OverrideMap = {}): SectionRenderer {
  return overrides[name] ?? SECTION_REGISTRY[name];
}

/** Any section that throws is replaced by a quiet band instead of taking the page down. */
class SectionBoundary extends Component<{ name: string; children: ReactNode }, { failed: boolean }> {
  override state = { failed: false };
  static getDerivedStateFromError() {
    return { failed: true };
  }
  override componentDidCatch(error: Error, info: ErrorInfo) {
    console.error(`[wsb] section ${this.props.name} failed to render`, error, info.componentStack);
  }
  override render() {
    if (this.state.failed) return <div role="presentation" className="h-24 w-full bg-bg" />;
    return this.props.children;
  }
}

function pickPage(spec: SiteSpec, path: string): PageNode {
  return spec.pages.find((p) => normalizePath(p.slug) === path) ?? spec.pages[0]!;
}

export interface SiteRendererProps {
  /** Raw pageTree.json — validated here, so a malformed tree fails fast. */
  spec: unknown;
  /** Raw art direction — validated here as well. */
  art: unknown;
  overrides?: OverrideMap;
  /** Pin the rendered path (tests, SSR). Omit to follow the URL with client-side routing. */
  path?: string;
}

export function SiteRenderer({ spec, art, overrides = {}, path }: SiteRendererProps) {
  const site = useMemo(() => parseSiteSpec(spec), [spec]);
  const direction: ArtDirection = useMemo(() => parseArtDirection(art), [art]);
  const slugs = useMemo(() => site.pages.map((p) => p.slug), [site]);
  const current = useSitePath(slugs, path);
  const page = pickPage(site, current);

  useEffect(() => {
    document.title = page.title;
    let meta = document.querySelector<HTMLMetaElement>('meta[name="description"]');
    if (!meta) {
      meta = document.createElement("meta");
      meta.name = "description";
      document.head.appendChild(meta);
    }
    meta.content = page.description;
  }, [page]);

  return (
    <ArtDirectionProvider art={direction}>
      <a className="wsb-skip" href="#main">
        Skip to content
      </a>
      {site.nav ? <SiteHeader brand={direction.name} nav={site.nav} path={normalizePath(page.slug)} /> : null}
      <main id="main" tabIndex={-1} className="w-full overflow-x-clip outline-none">
        {page.sections.map((section, i) => {
          const Section = resolveSection(section.component, overrides);
          return (
            <SectionBoundary key={`${page.id}/${section.id}`} name={section.component}>
              <Section section={section} art={direction} index={i} />
            </SectionBoundary>
          );
        })}
      </main>
    </ArtDirectionProvider>
  );
}
