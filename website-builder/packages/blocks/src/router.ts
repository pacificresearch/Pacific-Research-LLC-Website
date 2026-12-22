import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { normalizePath } from "@wsb/schema";

const isBrowser = typeof window !== "undefined";

function scrollToHash(hash: string, smooth: boolean) {
  const id = decodeURIComponent(hash.replace(/^#/, ""));
  const el = id ? document.getElementById(id) : null;
  if (el) el.scrollIntoView({ behavior: smooth ? "smooth" : "instant", block: "start" });
  else window.scrollTo({ top: 0, behavior: "instant" });
}

/**
 * Minimal client-side router for generated sites. Intercepts same-origin
 * clicks on <a href="/page[#anchor]"> whose path is a known page, updates
 * history, and restores scroll (top, or the anchor). Unknown paths, external
 * links, modified clicks, downloads and target=_blank fall through to the
 * browser. Pure same-page "#anchor" links stay native.
 */
export function useSitePath(knownPaths: readonly string[], fixed?: string): string {
  const [path, setPath] = useState(() => normalizePath(fixed ?? (isBrowser ? window.location.pathname : "/")));
  const pendingHash = useRef<string | null>(isBrowser ? window.location.hash || null : null);
  const known = useRef(new Set(knownPaths.map(normalizePath)));
  known.current = new Set(knownPaths.map(normalizePath));

  const go = useCallback((url: URL, push: boolean) => {
    if (push) window.history.pushState(null, "", url.pathname + url.search + url.hash);
    pendingHash.current = url.hash || "";
    setPath(normalizePath(url.pathname));
  }, []);

  useEffect(() => {
    if (fixed !== undefined || !isBrowser) return;
    const onClick = (e: MouseEvent) => {
      if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
      const a = (e.target as Element | null)?.closest?.("a");
      if (!a || a.hasAttribute("download") || (a.target && a.target !== "_self")) return;
      const raw = a.getAttribute("href");
      if (!raw || raw.startsWith("#")) return;
      const url = new URL(a.href, window.location.href);
      if (url.origin !== window.location.origin || !known.current.has(normalizePath(url.pathname))) return;
      e.preventDefault();
      if (normalizePath(url.pathname) === normalizePath(window.location.pathname) && url.hash) {
        window.history.pushState(null, "", url.hash);
        scrollToHash(url.hash, true);
        return;
      }
      go(url, true);
    };
    const onPop = () => go(new URL(window.location.href), false);
    document.addEventListener("click", onClick);
    window.addEventListener("popstate", onPop);
    return () => {
      document.removeEventListener("click", onClick);
      window.removeEventListener("popstate", onPop);
    };
  }, [fixed, go]);

  // After a page swap, land at the anchor (or the top) before paint.
  useLayoutEffect(() => {
    if (!isBrowser || pendingHash.current === null) return;
    const hash = pendingHash.current;
    pendingHash.current = null;
    scrollToHash(hash, false);
    // Move focus to the new page for screen-reader and keyboard users.
    if (!hash) document.getElementById("main")?.focus({ preventScroll: true });
  }, [path]);

  return path;
}
