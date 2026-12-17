/**
 * Robust CLI parsing for:
 *   pnpm generate -- --site=<name> --direction="<art direction>"
 *
 * Handles: `--k=v` (value may itself contain `=`), `--k v`, a stray `--`
 * forwarded by pnpm/npm, quoted multi-word values, and an unquoted
 * multi-word direction (trailing bare words are folded back into it).
 */
export const PAGE_CHOICES = ["home", "work", "about"] as const;
export type PageChoice = (typeof PAGE_CHOICES)[number];

export interface CliOptions {
  site: string;
  pages: PageChoice[];
  direction: string;
  name?: string | undefined;
  install: boolean;
  forceScaffold: boolean;
  allowShared: boolean;
  dryRun: boolean;
  help: boolean;
}

export class CliError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "CliError";
  }
}

const FLAG_KEYS = new Set(["site", "direction", "name", "direction-file", "pages"]);
const BOOL_KEYS = new Set(["no-install", "force-scaffold", "allow-shared", "dry-run", "help", "h"]);

export function parseArgs(argv: readonly string[], readFile?: (p: string) => string): CliOptions {
  const values: Record<string, string> = {};
  const bools = new Set<string>();
  const loose: string[] = [];
  let lastValueKey: string | null = null;

  for (let i = 0; i < argv.length; i++) {
    const raw = argv[i]!;
    if (raw === "--") continue;
    const m = /^--?([A-Za-z][\w-]*)(?:=([\s\S]*))?$/.exec(raw);
    if (!m) {
      // A bare word: continuation of the last free-text value (unquoted direction).
      if (lastValueKey === "direction") values.direction = `${values.direction} ${raw}`.trim();
      else loose.push(raw);
      continue;
    }
    const key = m[1]!.toLowerCase();
    if (BOOL_KEYS.has(key)) {
      bools.add(key);
      lastValueKey = null;
      continue;
    }
    if (!FLAG_KEYS.has(key)) throw new CliError(`Unknown option --${key}. Run with --help.`);
    let value = m[2];
    if (value === undefined) {
      const next = argv[i + 1];
      if (next === undefined || /^--[A-Za-z]/.test(next)) throw new CliError(`--${key} needs a value.`);
      value = next;
      i++;
    }
    values[key] = value;
    lastValueKey = key;
  }

  if (bools.has("help") || bools.has("h")) {
    return { site: "", pages: [...PAGE_CHOICES], direction: "", install: false, forceScaffold: false, allowShared: false, dryRun: false, help: true };
  }

  if (values["direction-file"]) {
    if (!readFile) throw new CliError("--direction-file is not supported here.");
    values.direction = readFile(values["direction-file"]);
  }
  if (!values.site && loose.length) values.site = loose.shift()!;
  if (!values.direction && loose.length) values.direction = loose.join(" ");

  if (!values.site) throw new CliError('Missing --site=<name>. Example: pnpm generate -- --site=aurora --direction="..."');
  const direction = normalizeDirection(values.direction ?? "");
  if (!direction) throw new CliError('Missing --direction="<art direction>".');

  return {
    site: sanitizeSiteName(values.site),
    pages: parsePages(values.pages),
    direction,
    name: values.name?.trim() || undefined,
    install: !bools.has("no-install"),
    forceScaffold: bools.has("force-scaffold"),
    allowShared: bools.has("allow-shared"),
    dryRun: bools.has("dry-run"),
    help: false,
  };
}

/** "home,work" → ["home","work"]; "all" or absent → every page; home is always included. */
export function parsePages(input: string | undefined): PageChoice[] {
  if (input === undefined || input.trim() === "" || input.trim().toLowerCase() === "all") return [...PAGE_CHOICES];
  const wanted = input.toLowerCase().split(/[\s,]+/).filter(Boolean);
  for (const w of wanted)
    if (!(PAGE_CHOICES as readonly string[]).includes(w)) throw new CliError(`Unknown page "${w}". Choose from: ${PAGE_CHOICES.join(", ")} (or "all").`);
  return PAGE_CHOICES.filter((p) => p === "home" || wanted.includes(p));
}

/** Collapse whitespace, strip control chars and wrapping quotes left by odd shells. */
export function normalizeDirection(input: string): string {
  let s = input.replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F\u007F]/g, "").replace(/\s+/g, " ").trim();
  for (const q of ['"', "'", "`", "“", "‘"]) {
    const close = q === "“" ? "”" : q === "‘" ? "’" : q;
    if (s.length >= 2 && s.startsWith(q) && s.endsWith(close)) s = s.slice(1, -1).trim();
  }
  return s.slice(0, 4000);
}

const RESERVED = new Set(["node_modules", "node-modules", "packages", "sites", "con", "prn", "aux", "nul", "dist"]);

/** Lowercase kebab-case, ASCII only, ≤ 48 chars, never a path. */
export function sanitizeSiteName(input: string): string {
  const s = input
    .normalize("NFKD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 48)
    .replace(/-+$/g, "");
  if (!s) throw new CliError(`"${input}" is not a usable site name (use letters, digits and dashes).`);
  if (RESERVED.has(s)) throw new CliError(`"${s}" is a reserved name.`);
  return s;
}

export const HELP = `Recursive website generator

  pnpm generate -- --site=<name> --direction="<art direction>" [options]

Options
  --site=<name>            Target folder sites/<name>/ (sanitised to kebab-case)
  --direction="<text>"     Art / graphic direction, any length or punctuation
  --direction-file=<path>  Read the direction from a file instead
  --pages=home,work,about  Pages to generate (default: all three; "home" = single page, no header)
  --name="<Brand>"         Display name (default: derived from the direction or site)
  --force-scaffold         Also rewrite entry files (index.html, main.tsx, vite/tailwind config)
  --no-install             Skip linking the new site into the workspace (pnpm install)
  --dry-run                Plan + critique only; print the report, write nothing
  --allow-shared           Permit writes to packages/ (only for an explicitly requested shared fix)
`;
