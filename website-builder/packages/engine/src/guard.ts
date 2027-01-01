import { existsSync, mkdirSync, realpathSync, writeFileSync } from "node:fs";
import path from "node:path";

export class PathGuardError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "PathGuardError";
  }
}

function isInside(parent: string, child: string): boolean {
  const rel = path.relative(parent, child);
  return rel === "" || (!rel.startsWith("..") && !path.isAbsolute(rel));
}

/** Resolve symlinks on the deepest existing ancestor so a link can't smuggle a write out. */
function realResolve(target: string): string {
  let probe = target;
  const tail: string[] = [];
  while (!existsSync(probe)) {
    tail.unshift(path.basename(probe));
    const up = path.dirname(probe);
    if (up === probe) break;
    probe = up;
  }
  return path.join(realpathSync(probe), ...tail);
}

/**
 * The only way the engine touches disk. Every write is checked against the
 * allow-list: `sites/<site>/` always; `packages/` only when explicitly allowed.
 * Anything else — including sibling sites — throws before a byte is written.
 */
export class SiteWriter {
  readonly siteDir: string;
  private readonly roots: string[];
  readonly written: string[] = [];
  readonly skipped: string[] = [];

  constructor(
    readonly repoRoot: string,
    readonly site: string,
    opts: { allowShared?: boolean; dryRun?: boolean } = {},
  ) {
    if (!/^[a-z0-9][a-z0-9-]{0,47}$/.test(site)) throw new PathGuardError(`Unsafe site name "${site}".`);
    const sitesDir = path.join(repoRoot, "sites");
    mkdirSync(sitesDir, { recursive: true });
    this.siteDir = path.join(realpathSync(sitesDir), site);
    this.roots = [this.siteDir];
    if (opts.allowShared) this.roots.push(path.join(realpathSync(repoRoot), "packages"));
    this.dryRun = opts.dryRun ?? false;
  }

  private readonly dryRun: boolean;

  /** Throws unless `target` is inside an allowed root. Returns the absolute path. */
  assertWritable(target: string): string {
    const abs = path.resolve(this.siteDir, target);
    const real = realResolve(abs);
    if (!this.roots.some((r) => isInside(r, real) && isInside(r, abs))) {
      throw new PathGuardError(
        `Refusing to write ${path.relative(this.repoRoot, abs) || abs}: generation for "${this.site}" may only write inside sites/${this.site}/.`,
      );
    }
    return abs;
  }

  write(relOrAbs: string, content: string, mode: "overwrite" | "create-only" = "overwrite"): void {
    const abs = this.assertWritable(relOrAbs);
    const rel = path.relative(this.repoRoot, abs);
    if (mode === "create-only" && existsSync(abs)) {
      this.skipped.push(rel);
      return;
    }
    this.written.push(rel);
    if (this.dryRun) return;
    mkdirSync(path.dirname(abs), { recursive: true });
    writeFileSync(abs, content, "utf8");
  }

  ensureDir(rel: string): void {
    const abs = this.assertWritable(rel);
    if (!this.dryRun) mkdirSync(abs, { recursive: true });
  }
}
