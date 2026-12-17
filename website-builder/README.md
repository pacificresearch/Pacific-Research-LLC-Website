# Recursive High-Graphics Website Builder

One shared skeleton, many isolated sites. A single art-direction sentence becomes a
validated page tree, an art-direction module, and a ready-to-run Vite site under
`sites/<name>/`. Shared code lives in `packages/`; a generation run can only write
inside its own site folder.

## Repo map

```
website-builder/
├─ packages/
│  ├─ schema/    Zod contracts: SiteSpec → PageNode → SectionNode → BlockNode (recursive),
│  │             ArtDirection, colour/contrast maths, tone tokens, bento span table
│  ├─ graphics/  R3F stages: ShaderBackdrop (4 GLSL presets), ModelStage (4 models),
│  │             SafeCanvas (WebGL check + error boundary + context-loss fallback),
│  │             FallbackSurface, Lighting presets, PostFX, disposal helpers, motion hooks
│  ├─ blocks/    The Kit of Parts: ShaderHeroStage, EditorialSplitBand, BentoShowcaseGrid,
│  │             MotionFeatureStrip, InteractiveSpotlightStage, MinimalFooterCTA;
│  │             SiteRenderer + override resolution; Tailwind preset; base CSS
│  └─ engine/    CLI, path guard, direction interpreter, copywriter,
│                recursive planner (Pass 1), recursive critic/patcher (Pass 2), tests
└─ sites/
   └─ demo/      artDirection.ts · pageTree.json · index.html · main.tsx · vite.config.ts
                 tailwind/postcss config · overrides/ · assets/ · .engine/report.json
```

## Commands (run from `website-builder/`)

```bash
pnpm install
```

```bash
pnpm generate -- --site=aurora --direction="Neon synthwave, electric magenta and cyan, holographic torus, kinetic, film grain"
```

```bash
pnpm --filter ./sites/aurora dev
```

```bash
pnpm --filter ./sites/aurora build
```

```bash
pnpm typecheck
```

```bash
pnpm build
```

```bash
pnpm test:engine
```

```bash
pnpm verify -- --site=demo
```

`verify` builds the site and checks it in headless Chromium at 360/768/1440 px plus a
WebGL-disabled run: overflow, page/console errors, section rendering, WCAG contrast,
screenshots. See `docs/VERIFY.md`.

`pnpm dev` alone serves `sites/demo` (set `SITE=<name>` to pick another on macOS/Linux).

Generator options: `--pages=home,work,about` (default all three, with a header nav and
client-side routing; `--pages=home` gives a single page with no header), `--name="Brand"`, `--direction-file=path.txt`, `--dry-run` (plan +
critique, write nothing), `--force-scaffold` (rewrite entry files), `--no-install`,
`--allow-shared` (lets the writer touch `packages/` — only for an explicitly requested
shared fix). Exit codes: 0 ok · 2 bad arguments · 3 critic left a node unresolved ·
4 path-guard refusal.

## How generation works

**Pass 1 — plan & expand.** `direction.ts` reads the sentence into an `ArtDirection`
(palette family, explicit hex/colour words, shader and model preset, type voice,
motion energy, grain, radius, mood). `planner.ts` expands intents recursively
(site → page → sections → blocks → nested blocks) with seeded, deterministic copy.

**Pass 2 — critique & patch.** `critic.ts` walks every node bottom-up and runs five
check families: structure, schema/props, contrast/readability (WCAG ratios,
including hero copy against each shader colour seen through the scrim),
responsive-overflow risk (longest word against a 360px column at each heading's
minimum `clamp()` size, bento rows tiling the 6-column grid, phrase length), and
art-direction alignment. A failing node is patched and re-checked at most twice,
then stops early once clean. Healthy nodes are never touched. The full trace
goes to `sites/<name>/.engine/report.json`.

**Isolation.** Every write goes through `SiteWriter` (`packages/engine/src/guard.ts`).
It resolves symlinks and refuses anything outside `sites/<name>/`. On regeneration,
`pageTree.json`, `artDirection.ts` and `index.html` are rewritten. The other entry
files are created once and then kept, and `overrides/` and `assets/` are never
touched.

**Pages and routing.** Multi-page sites get a fixed header (`SiteHeader`, mobile
disclosure menu) and a small client-side router. It handles same-origin links to known page
slugs, history, scroll restore, focus on page change, and native `#anchor` links. The
critic resolves every link site-wide (`/work#focus` must name a real page and section),
and a site-level node checks the nav reaches every page. `public/_redirects` gives
Netlify an SPA fallback so deep links load. Other static hosts need their own
"rewrite everything to index.html" rule.

**Overrides.** `sites/<name>/overrides/<SectionComponent>.tsx` (default export) wins
over the shared component for that site only; see `overrides/README.md` in a site.

## Pinned versions and assumptions

React 18.3.1 · three 0.169.0 · @react-three/fiber 8.18.0 · drei 9.122.0 ·
@react-three/postprocessing 2.19.1 (postprocessing 6.37.8) · Vite 5.4.21 ·
@vitejs/plugin-react 4.3.4 · Tailwind 3.4.17 · Zod 3.23.8 · TypeScript 5.6.3 ·
pnpm 10 · Node ≥ 20. The packages ship as TypeScript source. Each site's Vite
compiles them, so there's no package build step (`build` in packages = typecheck).
three/R3F are dependencies of `@wsb/graphics` only, and sites dedupe React alone.
Fonts are system stacks (no network). Environment lighting is built from Lightformers
only (no HDRI fetch).

The generator is rule-based and deterministic, not an LLM call: the same direction
always yields the same site. Copy is a starting point, and the footer CTA mails a
placeholder `hello@example.com`. Edit `pageTree.json` before publishing.
