import { useEffect, useState } from "react";

let cachedAvailability: boolean | undefined;

/**
 * Detects whether the browser can create a WebGL context. The result is
 * memoised for the lifetime of the page. Returns false during SSR (without
 * caching, so a hydrated client still performs the real check).
 */
export function isWebGLAvailable(): boolean {
  if (typeof window === "undefined" || typeof document === "undefined") return false;
  if (cachedAvailability !== undefined) return cachedAvailability;

  let available = false;
  try {
    const canvas = document.createElement("canvas");
    const ctx =
      (canvas.getContext("webgl2") as WebGL2RenderingContext | null) ??
      (canvas.getContext("webgl") as WebGLRenderingContext | null) ??
      (canvas.getContext("experimental-webgl") as WebGLRenderingContext | null);
    if (ctx) {
      available = typeof window.WebGLRenderingContext !== "undefined";
      const lose = ctx.getExtension("WEBGL_lose_context");
      if (lose) lose.loseContext();
    }
    canvas.width = 0;
    canvas.height = 0;
  } catch {
    available = false;
  }
  cachedAvailability = available;
  return available;
}

/** `null` until checked on mount, then the memoised availability. */
export function useWebGLAvailable(): boolean | null {
  const [available, setAvailable] = useState<boolean | null>(null);
  useEffect(() => {
    setAvailable(isWebGLAvailable());
  }, []);
  return available;
}

const REDUCED_MOTION_QUERY = "(prefers-reduced-motion: reduce)";

/** Live `prefers-reduced-motion: reduce` media query state (false during SSR). */
export function usePrefersReducedMotion(): boolean {
  const [reduced, setReduced] = useState<boolean>(() =>
    typeof window !== "undefined" && typeof window.matchMedia === "function"
      ? window.matchMedia(REDUCED_MOTION_QUERY).matches
      : false,
  );

  useEffect(() => {
    if (typeof window === "undefined" || typeof window.matchMedia !== "function") return;
    const mql = window.matchMedia(REDUCED_MOTION_QUERY);
    const update = (): void => setReduced(mql.matches);
    update();
    if (typeof mql.addEventListener === "function") {
      mql.addEventListener("change", update);
      return () => mql.removeEventListener("change", update);
    }
    // Safari < 14 only supports the deprecated listener API.
    mql.addListener(update);
    return () => mql.removeListener(update);
  }, []);

  return reduced;
}
