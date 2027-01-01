import { useEffect, useId, useState } from "react";
import { normalizePath, splitHref, type NavItem } from "@wsb/schema";
import { cx, plain } from "./index.js";

function isCurrent(href: string, path: string): boolean {
  const { path: p } = splitHref(href);
  return p !== null && normalizePath(p) === path;
}

/**
 * Fixed, minimal header. Transparent over the hero, frosted once the page
 * scrolls. Below md the links collapse into an accessible disclosure menu
 * (Escape or a link click closes it). Never wider than the viewport.
 */
export function SiteHeader({ brand, nav, path }: { brand: string; nav: readonly NavItem[]; path: string }) {
  const [scrolled, setScrolled] = useState(false);
  const [open, setOpen] = useState(false);
  const menuId = useId();

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 24);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  useEffect(() => setOpen(false), [path]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open]);

  const link = (item: NavItem, mobile: boolean) => {
    const current = isCurrent(item.href, path);
    return (
      <a
        href={item.href}
        aria-current={current ? "page" : undefined}
        onClick={() => setOpen(false)}
        className={cx(
          "transition-colors duration-300",
          mobile ? "block py-3 font-display text-h3 tracking-display" : "text-sm",
          current ? "text-accent" : "text-ink/80 hover:text-ink",
        )}
      >
        {item.label}
      </a>
    );
  };

  return (
    <header
      className={cx(
        "fixed inset-x-0 top-0 z-50 w-full transition-[background-color,box-shadow,backdrop-filter] duration-500",
        scrolled || open ? "bg-bg/75 shadow-[0_1px_0_0_rgb(var(--c-ink)/0.08)] backdrop-blur-md" : "bg-transparent",
      )}
    >
      <div className="mx-auto flex h-16 w-full max-w-shell items-center justify-between gap-6 px-5 sm:px-8 lg:px-12">
        <a href="/" className="min-w-0 truncate font-display text-lg tracking-display text-ink">
          {plain(brand)}
        </a>
        <nav aria-label="Primary" className="hidden md:block">
          <ul className="flex items-center gap-8">
            {nav.map((item) => (
              <li key={item.href}>{link(item, false)}</li>
            ))}
          </ul>
        </nav>
        <button
          type="button"
          className="-mr-2 inline-flex h-11 w-11 items-center justify-center rounded-full text-ink md:hidden"
          aria-expanded={open}
          aria-controls={menuId}
          onClick={() => setOpen((v) => !v)}
        >
          <span className="sr-only">{open ? "Close menu" : "Open menu"}</span>
          <span aria-hidden className="relative block h-3 w-5">
            <span className={cx("absolute left-0 top-0 h-px w-5 bg-current transition-transform duration-300", open && "translate-y-1.5 rotate-45")} />
            <span className={cx("absolute bottom-0 left-0 h-px w-5 bg-current transition-transform duration-300", open && "-translate-y-1.5 -rotate-45")} />
          </span>
        </button>
      </div>
      <nav id={menuId} aria-label="Primary" hidden={!open} className="border-t border-ink/10 px-5 pb-6 sm:px-8 md:hidden">
        <ul>
          {nav.map((item) => (
            <li key={item.href} className="border-b border-ink/10 last:border-0">
              {link(item, true)}
            </li>
          ))}
        </ul>
      </nav>
    </header>
  );
}
