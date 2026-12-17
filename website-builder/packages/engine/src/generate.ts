import { existsSync } from "node:fs";
import path from "node:path";
import type { ArtDirection, SiteSpec } from "@wsb/schema";
import { critique, type CritiqueReport } from "./critic.js";
import { interpretDirection } from "./direction.js";
import { SiteWriter } from "./guard.js";
import { planSite } from "./planner.js";
import * as T from "./scaffold.js";

export interface GenerateOptions {
  repoRoot: string;
  site: string;
  direction: string;
  name?: string | undefined;
  /** Page kinds to generate; home is always included. Default: all. */
  pages?: readonly ("home" | "work" | "about")[];
  forceScaffold?: boolean;
  allowShared?: boolean;
  dryRun?: boolean;
}

export interface GenerateResult {
  siteDir: string;
  spec: SiteSpec;
  art: ArtDirection;
  report: CritiqueReport;
  written: string[];
  skipped: string[];
  isNewSite: boolean;
}

/** Plan → critique → write. Every byte goes through the SiteWriter path guard. */
export function generateSite(opts: GenerateOptions): GenerateResult {
  const writer = new SiteWriter(opts.repoRoot, opts.site, { allowShared: opts.allowShared ?? false, dryRun: opts.dryRun ?? false });
  const isNewSite = !existsSync(path.join(writer.siteDir, "package.json"));

  // Pass 1 — plan & expand
  const art0 = interpretDirection(opts.direction, opts.site, opts.name);
  const spec0 = planSite(art0, opts.site, opts.pages);

  // Pass 2 — critique & patch (≤2 passes per node, early exit)
  const { spec, art, report } = critique(spec0, art0);

  // Generated content: always regenerated.
  writer.write("pageTree.json", JSON.stringify(spec, null, 2) + "\n");
  writer.write("artDirection.ts", T.artDirectionTs(art));
  writer.write(".engine/report.json", JSON.stringify({ direction: opts.direction, ...report }, null, 2) + "\n");

  // Entry points: created once, preserved on regeneration unless --force-scaffold.
  const scaffoldMode = opts.forceScaffold ? "overwrite" : "create-only";
  writer.write("package.json", T.packageJson(opts.site), scaffoldMode);
  writer.write("index.html", T.indexHtml(spec, art), "overwrite"); // carries title/meta/theme colour
  writer.write("main.tsx", T.MAIN_TSX, scaffoldMode);
  writer.write("vite.config.ts", T.VITE_CONFIG, scaffoldMode);
  writer.write("tsconfig.json", T.TSCONFIG, scaffoldMode);
  writer.write("tailwind.config.cjs", T.TAILWIND_CONFIG, scaffoldMode);
  writer.write("postcss.config.cjs", T.POSTCSS_CONFIG, scaffoldMode);
  writer.write("styles.css", T.STYLES_CSS, scaffoldMode);
  // Overrides and assets are the site owner's: never overwritten.
  writer.ensureDir("overrides");
  writer.ensureDir("assets");
  writer.write("overrides/README.md", T.OVERRIDES_README, "create-only");
  writer.write("assets/.gitkeep", "", "create-only");
  // SPA fallback so deep links (/work, /about) load on static hosts. Netlify reads
  // public/_redirects; Vite copies public/ into dist/ verbatim.
  writer.write("public/_redirects", "/*    /index.html   200\n", scaffoldMode);

  return { siteDir: writer.siteDir, spec, art, report, written: writer.written, skipped: writer.skipped, isNewSite };
}
