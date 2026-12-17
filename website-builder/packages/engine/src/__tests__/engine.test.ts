import assert from "node:assert/strict";
import { mkdtempSync, mkdirSync, readFileSync, symlinkSync, writeFileSync, existsSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { test } from "node:test";
import { parseSiteSpec } from "@wsb/schema";
import { CliError, parseArgs, sanitizeSiteName } from "../args.js";
import { bentoRows, critique, retileBento } from "../critic.js";
import { interpretDirection } from "../direction.js";
import { generateSite } from "../generate.js";
import { PathGuardError, SiteWriter } from "../guard.js";
import { planSite } from "../planner.js";

test("args: quoted, punctuated, = inside values, stray --", () => {
  const o = parseArgs(["--", "--site=My Site!!", '--direction=Neon "rain", 50% grain = mood; #ff00aa & más']);
  assert.equal(o.site, "my-site");
  assert.equal(o.direction, 'Neon "rain", 50% grain = mood; #ff00aa & más');
});

test("args: space-separated and unquoted multi-word direction", () => {
  const o = parseArgs(["--site", "x", "--direction", "calm", "ocean", "light"]);
  assert.equal(o.direction, "calm ocean light");
});

test("args: rejects unsafe or empty site names", () => {
  assert.equal(sanitizeSiteName("../../etc/passwd"), "etc-passwd");
  assert.equal(sanitizeSiteName("Café Ünïcode"), "cafe-unicode");
  assert.throws(() => sanitizeSiteName("///"), CliError);
  assert.throws(() => sanitizeSiteName("node_modules"), CliError);
  assert.throws(() => parseArgs(["--site=a"]), CliError);
});

test("guard: writes stay inside sites/<name>/", () => {
  const root = mkdtempSync(path.join(tmpdir(), "wsb-"));
  mkdirSync(path.join(root, "sites", "other"), { recursive: true });
  const w = new SiteWriter(root, "alpha");
  w.write("ok.txt", "1");
  assert.ok(existsSync(path.join(root, "sites", "alpha", "ok.txt")));
  assert.throws(() => w.write("../other/evil.txt", "x"), PathGuardError);
  assert.throws(() => w.write(path.join(root, "packages", "x.ts"), "x"), PathGuardError);
  assert.throws(() => new SiteWriter(root, "../x"), PathGuardError);
  // symlink escape
  symlinkSync(path.join(root, "sites", "other"), path.join(root, "sites", "alpha", "link"));
  assert.throws(() => w.write("link/evil.txt", "x"), PathGuardError);
  // packages/ only with explicit permission
  const shared = new SiteWriter(root, "alpha", { allowShared: true });
  shared.write(path.join(root, "packages", "fix.ts"), "ok");
  assert.ok(existsSync(path.join(root, "packages", "fix.ts")));
});

test("generate: never touches sibling sites; preserves overrides", () => {
  const root = mkdtempSync(path.join(tmpdir(), "wsb-"));
  const sib = path.join(root, "sites", "sibling");
  mkdirSync(sib, { recursive: true });
  writeFileSync(path.join(sib, "pageTree.json"), "SENTINEL");
  generateSite({ repoRoot: root, site: "fresh", direction: "brutalist swiss monochrome with signal red" });
  const ov = path.join(root, "sites", "fresh", "overrides", "ShaderHeroStage.tsx");
  writeFileSync(ov, "export default () => null;");
  generateSite({ repoRoot: root, site: "fresh", direction: "pastel dreamy soft daylight" });
  assert.equal(readFileSync(path.join(sib, "pageTree.json"), "utf8"), "SENTINEL");
  assert.equal(readFileSync(ov, "utf8"), "export default () => null;");
});

const DIRECTIONS = [
  "neon cyberpunk rave, electric magenta, holographic torus, kinetic and loud",
  "quiet luxury noir with gold, film grain, faceted crystal, editorial serif",
  "pastel dreamy daylight, soft round organic blobs, playful",
  "cosmic nebula starfield, celestial violet, technical mono type",
  "brutalist swiss monochrome, stark, sharp, #ff2200 signal",
  "verdant forest botanical, moss and ochre, calm aurora, terrain waves",
  "x",
];

for (const d of DIRECTIONS) {
  test(`plan+critique converges: ${d.slice(0, 40)}`, () => {
    const art = interpretDirection(d, "t");
    const { spec, report } = critique(planSite(art, "t"), art);
    parseSiteSpec(spec);
    assert.equal(report.unresolved, 0, JSON.stringify(report.records.filter((r) => r.status === "unresolved"), null, 1));
    for (const r of report.records) assert.ok(r.passes <= 2);
  });
}

test("critic patches weak nodes only, within 2 passes", () => {
  const art = interpretDirection("calm ocean", "t");
  const spec = planSite(art, "t");
  const page = spec.pages[0]!;
  const bento = page.sections.find((s) => s.component === "BentoShowcaseGrid")!;
  // four small cards → rows [2,2,2] + [2]: four empty desktop columns
  bento.children = bento.children
    .filter((b) => b.kind !== "card" || b.props.span !== "xl")
    .map((b) => (b.kind === "card" ? { ...b, props: { ...b.props, span: "sm" as const } } : b));
  const hero = page.sections[0]!;
  const h = hero.children.find((b) => b.kind === "heading")!;
  if (h.kind === "heading") h.props.text = "Supercalifragilisticexpialidocious *everything*";
  const badArt = { ...art, palette: { ...art.palette, inkMuted: art.palette.background } };
  const { report, spec: fixed } = critique(spec, badArt);
  assert.equal(report.unresolved, 0);
  const statuses = Object.fromEntries(report.records.map((r) => [r.path, r.status]));
  assert.equal(statuses.art, "patched");
  assert.equal(statuses["home/capabilities"], "patched");
  assert.equal(statuses["home/approach"], "pass");
  const cards = fixed.pages[0]!.sections.find((s) => s.component === "BentoShowcaseGrid")!.children.filter((b) => b.kind === "card");
  assert.equal(bentoRows(cards.map((c) => (c.kind === "card" ? c.props.span : "md"))).leftover, 0);
});

test("bento retile fills every row", () => {
  for (const spans of [["sm"], ["sm", "sm"], ["lg", "md"], ["md", "sm", "lg", "sm"]] as const) {
    assert.equal(bentoRows(retileBento([...spans])).leftover, 0, spans.join(","));
  }
});
