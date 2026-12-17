import { blocksOf } from "@wsb/schema";
import { ModelStage } from "@wsb/graphics";
import { useInView } from "../hooks.js";
import { CtaRow, Heading, Paragraphs, SectionShell, StatRow, cx, type SectionComponentProps } from "../primitives/index.js";

/** Sharp editorial typography against a framed 3D/visual panel. `variant: "reverse"` mirrors it. */
export function EditorialSplitBand({ section, art, index = 0 }: SectionComponentProps) {
  const [ref, seen] = useInView<HTMLDivElement>();
  const [heading] = blocksOf(section.children, "heading");
  const texts = blocksOf(section.children, "text");
  const ctas = blocksOf(section.children, "cta");
  const stats = blocksOf(section.children, "stat");
  const [media] = blocksOf(section.children, "media");
  const reverse = section.variant === "reverse";

  return (
    <SectionShell section={section} art={art} innerClassName="py-[clamp(4.5rem,12vw,10rem)]">
      <div ref={ref} className="grid items-center gap-[clamp(2.5rem,6vw,6rem)] md:grid-cols-12">
        <div className={cx("min-w-0 md:col-span-7", reverse && "md:order-2", seen && "animate-wsb-rise")}>
          {heading ? <Heading block={heading} /> : null}
          <div className="mt-8 max-w-measure space-y-5">
            <Paragraphs blocks={texts} />
          </div>
          <StatRow blocks={stats} className="mt-10 max-w-xl sm:grid-cols-3" />
          <CtaRow blocks={ctas} className="mt-10" />
        </div>
        <figure className={cx("relative min-w-0 md:col-span-5", reverse && "md:order-1")}>
          <div
            className="relative aspect-[4/5] w-full overflow-hidden rounded-art-lg border border-tone-line bg-surface/40"
            style={{ boxShadow: "0 40px 120px -40px rgb(var(--c-glow) / 0.45)" }}
          >
            <ModelStage
              model={media?.props.visual ?? art.graphics.model}
              colors={art.graphics.shaderColors}
              accent={art.palette.accent}
              bloom={art.graphics.bloom}
              grain={art.graphics.grain}
              variantIndex={index}
              fallbackLabel={media?.props.alt}
            />
            <div aria-hidden className="pointer-events-none absolute inset-0 rounded-art-lg ring-1 ring-inset ring-white/5" />
          </div>
          {media?.props.caption ? (
            <figcaption className="mt-4 font-mono text-xs uppercase tracking-[0.16em] text-tone-muted">
              {media.props.caption}
            </figcaption>
          ) : null}
        </figure>
      </div>
    </SectionShell>
  );
}
