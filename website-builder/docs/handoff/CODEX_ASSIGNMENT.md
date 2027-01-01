# Codex assignment: C1 CI → C2 QA matrix → C3 graphics performance

Repo `pacificresearch/Pacific-Research-LLC-Website`. All paths below are relative to
`website-builder/` unless they start with `.github/`.

## Ground rules (all tasks)

- **Base branch:** `claude/eloquent-babbage-0xb94g` (the integration branch). Before
  starting each task, and before each PR update, run `git fetch origin` and rebase your
  branch on `origin/claude/eloquent-babbage-0xb94g`.
- **Your branches:** `codex/wsb-ci`, `codex/wsb-matrix`, `codex/wsb-perf`, one per task.
- **PRs:** target `claude/eloquent-babbage-0xb94g`, **never `main`**. Title prefix `[codex]`.
  Open as draft and mark ready when the acceptance criteria pass. Claude reviews and merges.
  Never merge your own PR, never push to `claude/*` or `main`, never force-push anything but
  your own `codex/*` branch.
- **Ownership:** follow the table in `AGENT_HANDOFF.md`.
  - **Never edit:** `packages/schema/**`, `packages/blocks/**`, `packages/engine/**`,
    `sites/demo/**`, `AGENT_HANDOFF.md`, `README.md`, root `package.json`,
    `pnpm-workspace.yaml`, `pnpm-lock.yaml`, `tsconfig.base.json`, `.gitignore`, and any
    workflow other than `.github/workflows/website-builder.yml`.
  - If you need a change in one of those files, describe the exact change in the PR
    description under **"Requests for Claude"**.
  - Anything outside `website-builder/` (the PRG website `site/`, `capture/`, `intl/`,
    `sbir/`, `property/`, Python scripts) is off-limits.
- **No new npm dependencies** in any workspace package. Tooling scripts may use Node
  built-ins plus `playwright`, resolved the way `tools/verify/verify-site.mjs` already does.
- **Report:** update `docs/handoff/CODEX_STATUS.md` in every PR. Record the task state, the
  head you verified, the results, and "Findings for Claude". Give each finding a one-line
  repro command, the expected vs actual result, and the file you suspect.
  - **Do not fix bugs in Claude-owned packages. Report them.**
- **Regression gate for every PR** (from `website-builder/`), all green, with output pasted
  in the PR description:
  - `pnpm install --frozen-lockfile`
  - `pnpm typecheck`
  - `pnpm build`
  - `pnpm test:engine`
  - `pnpm verify -- --site=demo --no-build`
- `git status` must be clean after your scripts run. No stray files, and no lockfile drift.

---

## C1: CI for website-builder (`codex/wsb-ci`), do first

**Why:** right now regressions are only caught by hand. CI makes every push from either
agent self-checking, and the PR status tells Claude when something breaks.

**Files you may create or edit:** `.github/workflows/website-builder.yml` (new),
`docs/handoff/CODEX_STATUS.md`, and `docs/VERIFY.md` (a CI section).

**Spec:**
- Triggers:
  - `pull_request` and `push` on branches `claude/**`, `codex/**` and `main`, filtered to
    paths `website-builder/**` and `.github/workflows/website-builder.yml`;
  - `workflow_dispatch`.
- `permissions: contents: read`. A `concurrency` group per ref with cancel-in-progress.
  `timeout-minutes: 25`.
- `ubuntu-latest`, Node 22, pnpm 10.28.0 (`pnpm/action-setup`), pnpm store cache keyed on
  `website-builder/pnpm-lock.yaml`. `defaults.run.working-directory: website-builder`.
- Steps:
  1. `pnpm install --frozen-lockfile`
  2. `pnpm typecheck`
  3. `pnpm test:engine`
  4. `pnpm build`
  5. Install Playwright **1.63.0** globally (`npm i -g playwright@1.63.0`) and run
     `npx -y playwright@1.63.0 install --with-deps chromium`.
  6. `pnpm verify -- --site=demo --no-build`
  7. Upload `tools/verify/out/` as an artifact with `if: always()`.
  8. Add a job summary with the verify table: append the harness's stdout table to
     `$GITHUB_STEP_SUMMARY`.
- The workflow must not need any secrets.

**Acceptance:**
- A green run on your PR, linked in the description.
- Prove it can fail: on a throwaway branch that you do **not** open as a PR, break one
  thing (e.g. a TS error in a copy of a file under `tools/`, or a forced verify failure)
  and link the red run. Then delete that branch.
- Total runtime under 10 minutes on a warm cache. Report the time.

---

## C2: Art-direction QA matrix (`codex/wsb-matrix`)

**Why:** the generator has only been browser-tested on one dark "abyss" demo. Light
schemes, every palette family, explicit hex colours and hostile input have never been
built and checked in a browser. This task finds the bugs Claude fixes next.

**Files you may create or edit:**
- `tools/verify/matrix.mjs` (new)
- `tools/verify/directions.json` (new)
- `tools/verify/verify-site.mjs` (additive changes only; existing CLI flags and the
  report.json shape stay backward compatible)
- `docs/qa/MATRIX.md` (new), `docs/VERIFY.md`, `docs/handoff/CODEX_STATUS.md`
- `sites/qa-*` (generated, gitignored; never committed)

**Spec:**
- `node tools/verify/matrix.mjs [--only=<id>] [--keep]`
- `directions.json` must hold **at least 12** directions, each with an `id` and a
  `direction` string. Together they must cover:
  - every palette family the engine knows: abyss, ember, neon, forest, noir, mono, cosmic
    and daylight (the light scheme). Read the keyword lists in
    `packages/engine/src/direction.ts` (read-only for you) to target each one;
  - every shader preset (liquid, aurora, nebula, grain) and every model preset (orb,
    torus, crystal, waves);
  - all three type voices;
  - two or more explicit `#hex` colours;
  - one direction over 1,500 characters;
  - punctuation, quotes, emoji and non-Latin script;
  - a one-word direction;
  - a contradictory direction, e.g. "brutal pastel neon calm luxury".
- For each direction:
  1. Generate into one reused folder `sites/qa-matrix`:
     `pnpm generate -- --site=qa-matrix --force-scaffold --direction=...`.
     Pass the direction as a single argv element through `execFileSync`, never through a
     shell string. Record the CLI's exit code; exit 3 means the critic left a node
     unresolved, and that is a finding.
  2. Build it, run the verify checks into `tools/verify/out/matrix/<id>/`, and collect:
     - `report.json`;
     - the critic report at `sites/qa-matrix/.engine/report.json`;
     - the art summary (scheme, shader, model, voice).
  3. **Measure contrast over graphics.** This is the main new capability. For every
     element the harness marks `over-graphics: manual check` at 1440 and 360:
     - sample the pixels actually rendered behind the text;
     - one dependency-free approach: screenshot the element's box with its text made
       transparent, decode the PNG in a page via `<img>` + canvas `getImageData`, and
       compute the WCAG ratio of the text colour against the 10th-percentile worst
       background luminance;
     - wait ≥1.5 s after load, and sample at least 3 moments 1 s apart, because the
       shaders animate;
     - fail anything under 4.5:1 for p and under 3:1 for h1–h3.
- The first new site needs linking. Run `pnpm install` once.
  - It will modify `pnpm-lock.yaml`: snapshot the lockfile bytes before, and restore them
    in a `finally` block.
  - At the end, delete `sites/qa-matrix` unless `--keep` is set, and assert that
    `git status --porcelain` is empty.
- Write `docs/qa/MATRIX.md`, a committed, human-readable result. It needs one table row
  per direction with these columns:
  - id
  - scheme / shader / model / voice
  - critic patched / unresolved
  - verify result per viewport
  - worst measured over-graphics contrast and where it occurs
  - overflow offenders

  Below the table, list every failure in detail.
- Exit 1 if any direction hard-fails. The table must still be written.

**Acceptance:**
- All ≥12 directions run end to end in under 20 minutes locally.
- `docs/qa/MATRIX.md` is committed with real results, plus 3–6 representative screenshots
  linked from the PR description. Don't commit the screenshots themselves; attach them
  to the PR.
- Every failure appears in `CODEX_STATUS.md` → "Findings for Claude", with its
  repro command.
- After a run, `git status` is clean and `pnpm-lock.yaml` is byte-identical.
- Add a `--quick` mode with 3 directions and only 1440 + no-webgl, under 4 minutes. It is
  intended for CI later. Don't wire it into CI in this PR; propose it under
  "Requests for Claude" / C1 follow-up.

---

## C3: Graphics performance hardening (`codex/wsb-perf`)

**Ownership transfer:** while C3 is open, `packages/graphics/**` is **Codex-owned**. Claude
will not edit it. Announce in `CODEX_STATUS.md` when you start and when the PR merges.

**Why:**
- The three.js chunk (684 kB / 176 kB gzip) loads eagerly before first paint.
- Three WebGL contexts render every frame even when offscreen or in a hidden tab.
- There's no adaptive quality, which is a battery and thermal risk on phones.

**Files you may create or edit:**
- `packages/graphics/src/**`
- `tools/verify/perf-site.mjs` (new)
- `docs/qa/PERF.md` (new)
- `docs/handoff/CODEX_STATUS.md`

**Frozen public API:** every export from `packages/graphics/src/index.ts` keeps its name,
its props and its default behaviour. Read `packages/blocks/src/sections/*.tsx` to see how
they're consumed. You may only **add** optional props with backward-compatible defaults.
If something truly needs a change in `packages/blocks`, describe it under
"Requests for Claude" and don't make it.

**Spec:**
1. **Code-split three/R3F inside graphics.**
   - `ShaderBackdrop` and `ModelStage` stay thin, statically imported shells. They lazily
     import the R3F scene (`React.lazy` + `Suspense`) and show `FallbackSurface` in the
     same box until it loads, with no layout shift.
   - The demo's entry HTML must no longer `modulepreload` the three or r3f chunks.
2. **Mount near the viewport.** Mount the canvas only when its box is within about one
   viewport height (IntersectionObserver with rootMargin), so the hero still mounts
   immediately. Unmounting after leaving is optional. If you add it, it must dispose
   correctly.
3. **Pause offscreen and in hidden tabs.** A canvas that is off-screen or in a hidden
   document renders **0 frames** (frameloop `never`/`demand`). It resumes when back.
   Reduced motion stays as it is today: time frozen, single render.
4. **Adaptive DPR.** Start at `[1, 2]` (or `[1, 1.5]` for the backdrop, as now). Step down
   toward 1 when sustained frame time is high, e.g. via drei `PerformanceMonitor`, which
   is already a dependency. Never go below 1.
5. **Leak check.**
   - Add an opt-in debug hook, active only when the URL has `?wsb-debug`, that exposes
     `window.__WSB_GRAPHICS__` with each live renderer's `info.memory` and `info.render`
     plus a live-context count.
   - With the flag absent, nothing is exposed and nothing extra is bundled into hot paths.
6. **`tools/verify/perf-site.mjs --site=<name>`.** It builds unless `--no-build` and
   reports:
   - JS bytes (raw and gzip) requested before first contentful paint;
   - time to first canvas;
   - the number of contexts rendering frames when scrolled to the footer (count frames
     via the debug hook);
   - geometries and textures after scrolling top↔bottom 10 times compared with after the
     first pass (must not grow);
   - a 10-second idle CPU or frame count with the tab hidden.

   Write the results to `tools/verify/out/perf/<site>.json`.

**Acceptance:**
- `docs/qa/PERF.md` shows before and after numbers on the demo:
  - initial JS before FCP down by **≥150 kB gzip**;
  - **0** frames from offscreen contexts;
  - hidden tab renders 0 frames;
  - geometry and texture counts flat across 10 scroll cycles.
- The regression gate is green, and `pnpm verify` still passes 4/4, including no-webgl
  with 0 visible canvases.
- No visual regression: attach before/after 1440 and 360 screenshots of the demo to the
  PR, taken after a 3 s settle.
- No console errors, including React `Suspense` or StrictMode double-mount warnings.

---

## Order and parallelism

Do C1 → C2 → C3. C2 and C3 touch disjoint files, so you may open C3 before C2 merges. Keep
each PR focused on its task. If you find a problem outside your scope, write it in
`CODEX_STATUS.md` and don't fix it.
