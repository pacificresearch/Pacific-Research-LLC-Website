# Browser verification

Run from `website-builder/` with Node 22, pnpm 10, the workspace dependencies and an existing generated site. Playwright must be resolvable from the current directory or installed globally with npm or pnpm. Provision the matching Playwright Chromium browser beforehand. The harness never installs browsers or substitutes a system browser.

```sh
node tools/verify/verify-site.mjs --site=demo
node tools/verify/verify-site.mjs --site=demo --no-build --out=./tools/verify/out/review
```

Replace `demo` with the site directory name. The harness rejects names outside `[a-z0-9-]+` and missing sites. It runs `pnpm --filter ./sites/demo build` unless you specify `--no-build`, which reuses the existing `dist/`. A temporary loopback server serves that directory on a free port and returns `index.html` for client-side routes.

## Checks

Each page has a 60-second budget. Chromium loads the root page, waits for fonts, scrolls down in steps of 75% of the viewport and pauses for 1.5 seconds at the bottom before measuring. Full-page screenshots use one pixel per CSS pixel.

At 360×780, 768×1024 and 1440×900, a run fails on any of the following conditions.

- **Overflow** — The document is more than one pixel wider than the viewport, or an element's right edge extends more than one pixel past it without an ancestor using horizontal overflow `hidden` or `clip`. Intentionally translated elements can trigger this check.
- **Browser errors** — An uncaught page error or an error-level console message occurs, including during scrolling.
- **Sections** — No `section[data-component]` exists or any such section has zero height.
- **Contrast** — A paragraph inside a section scores below 4.5:1 or an h1, h2 or h3 scores below 3:1. The harness uses WCAG relative luminance, computed text color and the nearest nontransparent ancestor background. It blends translucent text over a solid background. A canvas in the section, a background image or gradient before a solid color, a translucent background or no resolvable color produces `over-graphics: manual check`. These entries do not fail the run. Inspect the screenshots for overlays, shadows, animation states and other effects that computed colors cannot capture.

The **no-webgl** run starts another Chromium process at 1440×900 with `--disable-webgl` and `--disable-3d-apis`. It checks browser errors and section heights again, compares component names and counts with the desktop run, and fails if any canvas remains visible. Overflow and contrast measurements are informational in this run. Compare the two desktop screenshots to confirm the intended 2D surfaces appear. An empty area can pass the height check.

## Read the results

The default directory is `tools/verify/out/<site>/`. A relative `--out` is resolved from the working directory. Each run replaces files of the same name. Use a fresh directory to keep a baseline.

- `report.json` contains `site`, overall `pass`, an optional setup or browser `error`, and `runs`. Exit code 0 means all four passed. A failure or invalid invocation exits 1.
- Start with each run's `name`, `failures` and `screenshot`. The images are `360x780.png`, `768x1024.png`, `1440x900.png` and `no-webgl.png`. A timeout or launch failure may leave partial results. Only trust images referenced by the current report.
- Compare `scrollWidth` with `innerWidth`. Each entry in `offenders` includes the tag, ID, class, `data-component` and right edge in CSS pixels. Check `sections` for heights and `visibleCanvases` for remaining surfaces.
- Review `pageErrors` and `consoleErrors` separately. In `contrast`, use the section and text excerpt to find the element, then compare `ratio` with `minimum` or inspect manual entries visually. The table's **Manual** column counts these entries.
