#!/usr/bin/env node
/**
 * pnpm generate -- --site=<name> --direction="<art direction>"
 */
import { spawnSync } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { CliError, HELP, parseArgs } from "./args.js";
import { generateSite } from "./generate.js";
import { PathGuardError } from "./guard.js";

const repoRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../..");

function main(): number {
  let opts;
  try {
    opts = parseArgs(process.argv.slice(2), (p) => readFileSync(path.resolve(process.cwd(), p), "utf8"));
  } catch (e) {
    if (e instanceof CliError) {
      console.error(`✖ ${e.message}`);
      return 2;
    }
    throw e;
  }
  if (opts.help) {
    console.log(HELP);
    return 0;
  }

  console.log(`▸ site       sites/${opts.site}/`);
  console.log(`▸ direction  ${opts.direction.length > 110 ? opts.direction.slice(0, 107) + "…" : opts.direction}`);

  const res = generateSite({ repoRoot, ...opts });
  const { report, art, spec } = res;

  console.log(`\nPass 1 — plan & expand`);
  console.log(`  art: ${art.scheme} · ${art.graphics.shader} shader · ${art.graphics.model} model · ${art.typography.voice} · motion ${art.motion.intensity}`);
  console.log(`  mood: ${art.mood.join(", ")}`);
  const blocks = spec.pages.reduce((n, p) => n + p.sections.reduce((m, s) => m + s.children.length, 0), 0);
  const sections = spec.pages.reduce((n, p) => n + p.sections.length, 0);
  console.log(`  tree: ${spec.pages.length} page${spec.pages.length === 1 ? "" : "s"} (${spec.pages.map((p) => p.slug).join(" ")}) · ${sections} sections · ${blocks} blocks${spec.nav ? ` · nav ${spec.nav.length}` : ""}`);

  console.log(`\nPass 2 — critique & patch (cap ${report.passesCap} passes/node)`);
  console.log(`  audited ${report.nodes} nodes · ${report.nodes - report.patched - report.unresolved} clean · ${report.patched} patched · ${report.unresolved} unresolved`);
  for (const r of report.records.filter((x) => x.status !== "pass")) {
    console.log(`  ${r.status === "patched" ? "✔" : "✖"} ${r.path} (${r.passes} pass${r.passes === 1 ? "" : "es"}): ${r.issues.map((i) => `[${i.family}] ${i.message}`).join(" | ")}`);
  }

  const rel = (p: string) => p.replace(/^sites\//, "  sites/");
  console.log(`\n${opts.dryRun ? "Would write" : "Wrote"} ${res.written.length} file(s):\n${res.written.map(rel).join("\n")}`);
  if (res.skipped.length) console.log(`Kept ${res.skipped.length} existing file(s) (use --force-scaffold to rewrite entry files).`);

  if (!opts.dryRun && opts.install && (res.isNewSite || !existsSync(path.join(res.siteDir, "node_modules")))) {
    console.log(`\nLinking sites/${opts.site} into the workspace (pnpm install)…`);
    const r = spawnSync("pnpm", ["install", "--prefer-offline"], { cwd: repoRoot, stdio: "inherit", shell: process.platform === "win32" });
    if (r.status !== 0) {
      console.error("✖ pnpm install failed — run it manually from the repo root.");
      return 1;
    }
  }

  console.log(`\nNext:\n  pnpm --filter ./sites/${opts.site} dev\n  pnpm --filter ./sites/${opts.site} build`);
  return report.unresolved > 0 ? 3 : 0;
}

try {
  process.exitCode = main();
} catch (e) {
  if (e instanceof PathGuardError) {
    console.error(`✖ path guard: ${e.message}`);
    process.exitCode = 4;
  } else {
    console.error(e instanceof Error ? e.message : e);
    process.exitCode = 1;
  }
}
