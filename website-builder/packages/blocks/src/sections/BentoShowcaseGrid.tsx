import type { PointerEvent } from "react";
import { BENTO_SPAN_COLUMNS, blocksOf, type BlockNode } from "@wsb/schema";
import { Heading, Paragraphs, RichText, SectionShell, StatRow, cx, type SectionComponentProps } from "../primitives/index.js";

const SPAN: Record<keyof typeof BENTO_SPAN_COLUMNS, string> = {
  sm: "lg:col-span-2",
  md: "lg:col-span-3",
  lg: "lg:col-span-4",
  xl: "sm:col-span-2 lg:col-span-6",
};

function trackGlow(e: PointerEvent<HTMLElement>) {
  const el = e.currentTarget;
  const r = el.getBoundingClientRect();
  el.style.setProperty("--mx", `${((e.clientX - r.left) / r.width) * 100}%`);
  el.style.setProperty("--my", `${((e.clientY - r.top) / r.height) * 100}%`);
}

function Card({ block }: { block: Extract<BlockNode, { kind: "card" }> }) {
  const { title, body, span, tag, emphasis } = block.props;
  const stats = blocksOf(block.children, "stat");
  return (
    <article
      onPointerMove={trackGlow}
      className={cx(
        "group relative flex min-h-[15rem] min-w-0 flex-col justify-between overflow-hidden rounded-art-lg border p-6 sm:p-8",
        "transition-[transform,box-shadow,border-color] duration-500 ease-[cubic-bezier(.2,.7,.2,1)] hover:-translate-y-1",
        emphasis
          ? "border-transparent bg-accent text-bg shadow-[0_30px_80px_-30px_rgb(var(--c-accent)/0.8)]"
          : "border-tone-line bg-surface/60 shadow-[0_1px_0_0_rgb(var(--c-ink)/0.04)_inset] hover:border-tone-accent/50 hover:shadow-[0_30px_80px_-40px_rgb(var(--c-glow)/0.55)]",
        SPAN[span],
        span === "lg" || span === "xl" ? "lg:min-h-[20rem]" : "",
      )}
    >
      <div
        aria-hidden
        className="pointer-events-none absolute inset-0 opacity-0 transition-opacity duration-500 group-hover:opacity-100"
        style={{
          background:
            "radial-gradient(520px circle at var(--mx,50%) var(--my,50%), rgb(var(--c-glow) / 0.16), transparent 45%)",
        }}
      />
      <div className="relative">
        {tag ? (
          <p className={cx("mb-6 font-mono text-eyebrow uppercase", emphasis ? "text-bg/75" : "text-tone-accent")}>{tag}</p>
        ) : null}
        <h3 className={cx("font-display text-h3 tracking-display", emphasis ? "text-bg" : "text-tone-fg")}>
          <RichText text={title} />
        </h3>
      </div>
      <div className="relative mt-8">
        <p className={cx("max-w-measure leading-relaxed", emphasis ? "text-bg/85" : "text-tone-muted")}>{body}</p>
        {stats.length ? <StatRow blocks={stats} className="mt-6 sm:grid-cols-2" /> : null}
      </div>
    </article>
  );
}

/** Asymmetric modular showcase on a 6-column grid (1 col mobile, 2 tablet). */
export function BentoShowcaseGrid({ section, art }: SectionComponentProps) {
  const [heading] = blocksOf(section.children, "heading");
  const texts = blocksOf(section.children, "text");
  const cards = blocksOf(section.children, "card");
  return (
    <SectionShell section={section} art={art} innerClassName="py-[clamp(4.5rem,11vw,9rem)]">
      <div className="grid gap-8 md:grid-cols-12 md:items-end">
        <div className="min-w-0 md:col-span-7">{heading ? <Heading block={heading} /> : null}</div>
        <div className="min-w-0 space-y-4 md:col-span-5">
          <Paragraphs blocks={texts} />
        </div>
      </div>
      <div className="mt-[clamp(2.5rem,6vw,4.5rem)] grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-6 lg:gap-5">
        {cards.map((c) => (
          <Card key={c.id} block={c} />
        ))}
      </div>
    </SectionShell>
  );
}
