import { useRef } from "react";
import { blocksOf } from "@wsb/schema";
import { ShaderBackdrop } from "@wsb/graphics";
import { useReducedMotion, useScrollFrame } from "../hooks.js";
import { CtaRow, Heading, Paragraphs, SectionShell, StatRow, cx, type SectionComponentProps } from "../primitives/index.js";

/**
 * Full-bleed reactive shader hero. Layers (back → front):
 *   GLSL backdrop (or styled 2D fallback) → contrast scrim → crisp DOM type.
 * The shader reacts to pointer + scroll; the type layer drifts on scroll only,
 * so text stays pixel-aligned and selectable.
 */
export function ShaderHeroStage({ section, art }: SectionComponentProps) {
  const ref = useRef<HTMLDivElement>(null);
  const copy = useRef<HTMLDivElement>(null);
  const reduced = useReducedMotion();
  const [heading] = blocksOf(section.children, "heading");
  const texts = blocksOf(section.children, "text");
  const ctas = blocksOf(section.children, "cta");
  const stats = blocksOf(section.children, "stat");
  const centered = section.variant === "centered";

  useScrollFrame(
    ref,
    (p) => {
      const el = copy.current;
      if (!el) return;
      // Only drift once the hero starts leaving; snap to whole px for crisp glyphs.
      const leave = Math.max(0, p - 0.5) * 2;
      el.style.transform = `translate3d(0, ${Math.round(leave * -80 * art.motion.intensity)}px, 0)`;
      el.style.opacity = String(1 - leave * 0.6);
    },
    !reduced,
  );

  const scrim = section.scrim;
  return (
    <SectionShell section={section} art={art} full label={heading ? undefined : "Introduction"}>
      <div ref={ref} className="relative flex min-h-[100svh] w-full items-end">
        <ShaderBackdrop
          preset={art.graphics.shader}
          colors={art.graphics.shaderColors}
          intensity={art.motion.intensity}
          speed={art.motion.speed}
          grain={art.graphics.grain}
        />
        {/* Contrast scrim: a directional wash plus a floor gradient behind the copy. */}
        <div
          aria-hidden
          className="pointer-events-none absolute inset-0"
          style={{
            background: `linear-gradient(${centered ? "180deg" : "100deg"}, rgb(var(--t-bg) / ${Math.min(
              0.92,
              scrim + 0.25,
            )}) 0%, rgb(var(--t-bg) / ${scrim * 0.55}) ${centered ? "50%" : "58%"}, rgb(var(--t-bg) / ${scrim * 0.2}) 100%),
            linear-gradient(0deg, rgb(var(--t-bg)) 0%, rgb(var(--t-bg) / 0) 38%)`,
          }}
        />
        <div
          ref={copy}
          className={cx(
            "wsb-legible relative z-10 mx-auto w-full max-w-shell px-5 pb-[clamp(3rem,8vh,7rem)] pt-[clamp(7rem,18vh,12rem)] will-change-transform sm:px-8 lg:px-12",
            centered && "text-center",
          )}
        >
          <div className={cx("max-w-[60rem] animate-wsb-rise", centered && "mx-auto")}>
            {heading ? <Heading block={heading} as="h1" /> : null}
            <div className={cx("mt-7 max-w-measure space-y-4", centered && "mx-auto")}>
              <Paragraphs blocks={texts} />
            </div>
            <CtaRow blocks={ctas} className={cx("mt-9", centered && "justify-center")} />
          </div>
          <StatRow blocks={stats} className="mt-[clamp(3rem,9vh,6rem)] max-w-4xl" />
        </div>
      </div>
    </SectionShell>
  );
}
