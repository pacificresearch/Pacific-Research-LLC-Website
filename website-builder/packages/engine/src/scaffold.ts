/** Entry-point templates for a generated site. Pure functions → strings. */
import type { ArtDirection, SiteSpec } from "@wsb/schema";

export const VERSIONS = {
  react: "18.3.1",
  reactDom: "18.3.1",
  vite: "5.4.21",
  pluginReact: "4.3.4",
  tailwind: "3.4.17",
  postcss: "8.4.49",
  autoprefixer: "10.4.20",
  typescript: "5.6.3",
  typesReact: "18.3.18",
  typesReactDom: "18.3.5",
} as const;

const esc = (s: string) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

export function packageJson(site: string): string {
  return (
    JSON.stringify(
      {
        name: `@sites/${site}`,
        private: true,
        version: "0.0.0",
        type: "module",
        scripts: {
          dev: "vite",
          build: "tsc -p tsconfig.json && vite build",
          preview: "vite preview",
          typecheck: "tsc -p tsconfig.json",
        },
        dependencies: {
          "@wsb/blocks": "workspace:*",
          "@wsb/graphics": "workspace:*",
          "@wsb/schema": "workspace:*",
          react: VERSIONS.react,
          "react-dom": VERSIONS.reactDom,
        },
        devDependencies: {
          "@types/react": VERSIONS.typesReact,
          "@types/react-dom": VERSIONS.typesReactDom,
          "@vitejs/plugin-react": VERSIONS.pluginReact,
          autoprefixer: VERSIONS.autoprefixer,
          postcss: VERSIONS.postcss,
          tailwindcss: VERSIONS.tailwind,
          typescript: VERSIONS.typescript,
          vite: VERSIONS.vite,
        },
      },
      null,
      2,
    ) + "\n"
  );
}

export function indexHtml(spec: SiteSpec, art: ArtDirection): string {
  const page = spec.pages[0]!;
  return `<!doctype html>
<html lang="en" style="background:${art.palette.background};color-scheme:${art.scheme}">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover" />
    <meta name="theme-color" content="${art.palette.background}" />
    <title>${esc(page.title)}</title>
    <meta name="description" content="${esc(page.description)}" />
    <meta property="og:title" content="${esc(page.title)}" />
    <meta property="og:description" content="${esc(page.description)}" />
    <link rel="icon" href="data:image/svg+xml,${encodeURIComponent(
      `<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'><rect width='32' height='32' rx='8' fill='${art.palette.background}'/><circle cx='16' cy='16' r='8' fill='${art.palette.accent}'/></svg>`,
    )}" />
  </head>
  <body>
    <div id="root"></div>
    <noscript>
      <main style="font-family:system-ui,sans-serif;max-width:40rem;margin:4rem auto;padding:0 1.25rem;color:${art.palette.ink}">
        <h1>${esc(art.name)}</h1>
        <p>${esc(page.description)}</p>
      </main>
    </noscript>
    <script type="module" src="/main.tsx"></script>
  </body>
</html>
`;
}

export const MAIN_TSX = `import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { SiteRenderer, collectOverrides } from "@wsb/blocks";
import "./styles.css";
import "@wsb/blocks/styles.css";
import pageTree from "./pageTree.json";
import { artDirection } from "./artDirection";

// Local overrides win: sites/<name>/overrides/<SectionComponent>.tsx
const overrides = collectOverrides(import.meta.glob("./overrides/*.tsx", { eager: true }));

const root = document.getElementById("root");
if (!root) throw new Error("#root missing from index.html");

createRoot(root).render(
  <StrictMode>
    <SiteRenderer spec={pageTree} art={artDirection} overrides={overrides} />
  </StrictMode>,
);
`;

export const VITE_CONFIG = `import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  resolve: {
    // One React across the site and the shared packages. three.js and R3F are
    // owned by @wsb/graphics alone, so pnpm already guarantees a single copy.
    dedupe: ["react", "react-dom"],
  },
  build: {
    target: "es2020",
    sourcemap: false,
    chunkSizeWarningLimit: 1600,
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (!id.includes("node_modules")) return undefined;
          if (/[\\/]three[\\/]/.test(id)) return "three";
          if (/@react-three|postprocessing|three-stdlib|maath|n8ao/.test(id)) return "r3f";
          if (/[\\/](react|react-dom|scheduler)[\\/]/.test(id)) return "react";
          return "vendor";
        },
      },
    },
  },
  server: { host: true },
});
`;

export const TSCONFIG = `{
  "extends": "../../tsconfig.base.json",
  "compilerOptions": { "types": ["vite/client"] },
  "include": ["main.tsx", "artDirection.ts", "vite.config.ts", "overrides/**/*.ts", "overrides/**/*.tsx"]
}
`;

export const TAILWIND_CONFIG = `/** Site Tailwind config: the shared preset + this site's files + the shared kit. */
module.exports = {
  presets: [require("@wsb/blocks/tailwind-preset")],
  content: [
    "./index.html",
    "./main.tsx",
    "./overrides/**/*.{ts,tsx}",
    "../../packages/blocks/src/**/*.{ts,tsx}",
    "../../packages/graphics/src/**/*.{ts,tsx}",
  ],
};
`;

export const POSTCSS_CONFIG = `module.exports = { plugins: { tailwindcss: {}, autoprefixer: {} } };
`;

export const STYLES_CSS = `@tailwind base;
@tailwind components;
@tailwind utilities;
`;

export const OVERRIDES_README = `# Local overrides

Drop a file here named after a shared section component to replace it for
this site only, e.g. \`BentoShowcaseGrid.tsx\`. Default-export a component
that accepts \`SectionComponentProps\` from \`@wsb/blocks\`:

\`\`\`tsx
import type { SectionComponentProps } from "@wsb/blocks";
import { BentoShowcaseGrid } from "@wsb/blocks";

export default function MyBento(props: SectionComponentProps) {
  return <BentoShowcaseGrid {...props} />; // wrap, restyle or replace
}
\`\`\`

Known names: ShaderHeroStage, EditorialSplitBand, BentoShowcaseGrid,
MotionFeatureStrip, InteractiveSpotlightStage, MinimalFooterCTA.
Anything else is ignored with a console warning. Nothing in packages/ changes.
`;

export function artDirectionTs(art: ArtDirection): string {
  return `/**
 * Art direction for this site — generated by @wsb/engine, safe to hand-edit.
 * Validated against the ArtDirection schema at runtime by <SiteRenderer>.
 *
 * Source direction:
 *   ${art.direction.replace(/\*\//g, "* /").replace(/\n/g, " ")}
 */
import type { ArtDirection } from "@wsb/schema";

export const artDirection = ${JSON.stringify(art, null, 2)} satisfies ArtDirection;

export default artDirection;
`;
}
