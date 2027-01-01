import { useEffect, useRef, type MutableRefObject, type RefObject } from "react";

const clamp01 = (v: number): number => (v < 0 ? 0 : v > 1 ? 1 : v);

/**
 * Window-level pointer position normalised to -1..1 (x right, y up).
 * Updated at most once per animation frame; consumers smooth it.
 */
export function usePointerParallax(): MutableRefObject<{ x: number; y: number }> {
  const ref = useRef<{ x: number; y: number }>({ x: 0, y: 0 });

  useEffect(() => {
    if (typeof window === "undefined") return;
    let frame = 0;
    let lastX = 0;
    let lastY = 0;

    const flush = (): void => {
      frame = 0;
      const w = window.innerWidth || 1;
      const h = window.innerHeight || 1;
      ref.current.x = Math.max(-1, Math.min(1, (lastX / w) * 2 - 1));
      ref.current.y = Math.max(-1, Math.min(1, -((lastY / h) * 2 - 1)));
    };

    const onMove = (event: PointerEvent): void => {
      lastX = event.clientX;
      lastY = event.clientY;
      if (!frame) frame = window.requestAnimationFrame(flush);
    };

    const onLeave = (): void => {
      lastX = window.innerWidth / 2;
      lastY = window.innerHeight / 2;
      if (!frame) frame = window.requestAnimationFrame(flush);
    };

    window.addEventListener("pointermove", onMove, { passive: true });
    document.documentElement.addEventListener("pointerleave", onLeave, { passive: true });
    return () => {
      window.removeEventListener("pointermove", onMove);
      document.documentElement.removeEventListener("pointerleave", onLeave);
      if (frame) window.cancelAnimationFrame(frame);
    };
  }, []);

  return ref;
}

/**
 * 0..1 progress of `target` travelling through the viewport (0 when its top
 * enters at the bottom, 1 when its bottom leaves at the top), or of the whole
 * page scroll when no target is given. rAF-throttled.
 */
export function useScrollProgress(target?: RefObject<HTMLElement>): MutableRefObject<number> {
  const ref = useRef(0);

  useEffect(() => {
    if (typeof window === "undefined") return;
    let frame = 0;

    const measure = (): void => {
      frame = 0;
      const vh = window.innerHeight || 1;
      const el = target?.current;
      if (el) {
        const rect = el.getBoundingClientRect();
        const total = vh + rect.height;
        ref.current = total > 0 ? clamp01((vh - rect.top) / total) : 0;
      } else {
        const doc = document.documentElement;
        const max = Math.max(1, (doc.scrollHeight || 0) - vh);
        ref.current = clamp01((window.scrollY || doc.scrollTop || 0) / max);
      }
    };

    const schedule = (): void => {
      if (!frame) frame = window.requestAnimationFrame(measure);
    };

    measure();
    window.addEventListener("scroll", schedule, { passive: true });
    window.addEventListener("resize", schedule, { passive: true });
    return () => {
      window.removeEventListener("scroll", schedule);
      window.removeEventListener("resize", schedule);
      if (frame) window.cancelAnimationFrame(frame);
    };
  }, [target]);

  return ref;
}
