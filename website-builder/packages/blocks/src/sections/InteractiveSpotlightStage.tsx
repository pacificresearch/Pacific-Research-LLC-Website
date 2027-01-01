import { useEffect, useId, useRef, useState, type KeyboardEvent } from "react";
import { blocksOf } from "@wsb/schema";
import { ModelStage } from "@wsb/graphics";
import { CtaRow, Heading, Paragraphs, SectionShell, cx, type SectionComponentProps } from "../primitives/index.js";

/**
 * Focusable inspection module: an accessible tablist of features drives a
 * drag-to-rotate 3D stage. Arrow/Home/End keys move between tabs; the stage
 * pulses into a "focused" state on each change.
 */
export function InteractiveSpotlightStage({ section, art }: SectionComponentProps) {
  const uid = useId();
  const [heading] = blocksOf(section.children, "heading");
  const texts = blocksOf(section.children, "text");
  const ctas = blocksOf(section.children, "cta");
  const features = blocksOf(section.children, "feature");
  const [media] = blocksOf(section.children, "media");
  const [active, setActive] = useState(0);
  const [focus, setFocus] = useState(0);
  const tabs = useRef<Array<HTMLButtonElement | null>>([]);

  useEffect(() => {
    setFocus(1);
    const t = window.setTimeout(() => setFocus(0.35), 650);
    return () => window.clearTimeout(t);
  }, [active]);

  const select = (i: number, moveFocus: boolean) => {
    const n = features.length;
    if (n === 0) return;
    const next = ((i % n) + n) % n;
    setActive(next);
    if (moveFocus) tabs.current[next]?.focus();
  };

  const onKey = (e: KeyboardEvent<HTMLDivElement>) => {
    const keys: Record<string, () => void> = {
      ArrowDown: () => select(active + 1, true),
      ArrowRight: () => select(active + 1, true),
      ArrowUp: () => select(active - 1, true),
      ArrowLeft: () => select(active - 1, true),
      Home: () => select(0, true),
      End: () => select(features.length - 1, true),
    };
    const fn = keys[e.key];
    if (fn) {
      e.preventDefault();
      fn();
    }
  };

  const current = features[active];

  return (
    <SectionShell section={section} art={art} innerClassName="py-[clamp(4.5rem,11vw,9rem)]">
      <div className="grid gap-[clamp(2rem,5vw,5rem)] lg:grid-cols-12">
        <div className="min-w-0 lg:col-span-5">
          {heading ? <Heading block={heading} /> : null}
          <div className="mt-6 max-w-measure space-y-4">
            <Paragraphs blocks={texts} />
          </div>
          <div role="tablist" aria-orientation="vertical" aria-label="Features" onKeyDown={onKey} className="mt-10 flex flex-col">
            {features.map((f, i) => {
              const selected = i === active;
              return (
                <button
                  key={f.id}
                  ref={(el) => {
                    tabs.current[i] = el;
                  }}
                  role="tab"
                  id={`${uid}-tab-${i}`}
                  aria-selected={selected}
                  aria-controls={`${uid}-panel`}
                  tabIndex={selected ? 0 : -1}
                  onClick={() => select(i, false)}
                  className={cx(
                    "group flex min-h-[48px] items-baseline gap-4 border-t border-tone-line py-4 text-left transition-colors duration-300",
                    selected ? "text-tone-fg" : "text-tone-muted hover:text-tone-fg",
                  )}
                >
                  <span className={cx("font-mono text-xs transition-colors", selected ? "text-tone-accent" : "")}>
                    {String(i + 1).padStart(2, "0")}
                  </span>
                  <span className="font-display text-h3 tracking-display">{f.props.title}</span>
                </button>
              );
            })}
          </div>
          <CtaRow blocks={ctas} className="mt-10" />
        </div>
        <div className="min-w-0 lg:col-span-7">
          <div
            className="relative aspect-square w-full overflow-hidden rounded-art-lg border border-tone-line bg-surface/40 sm:aspect-[5/4]"
            style={{ boxShadow: "0 50px 140px -50px rgb(var(--c-glow) / 0.5)" }}
          >
            <ModelStage
              model={media?.props.visual ?? art.graphics.model}
              colors={art.graphics.shaderColors}
              accent={art.palette.accent2}
              bloom={art.graphics.bloom}
              grain={art.graphics.grain}
              interactive
              focus={focus}
              variantIndex={active}
              fallbackLabel={media?.props.alt}
            />
            <p className="pointer-events-none absolute left-4 top-4 rounded-full border border-tone-line bg-tone/70 px-3 py-1 font-mono text-[0.7rem] uppercase tracking-[0.16em] text-tone-muted backdrop-blur">
              Drag to inspect
            </p>
            <div
              id={`${uid}-panel`}
              role="tabpanel"
              aria-labelledby={`${uid}-tab-${active}`}
              aria-live="polite"
              className="absolute inset-x-3 bottom-3 rounded-art border border-tone-line bg-tone/80 p-5 backdrop-blur-md sm:inset-x-5 sm:bottom-5 sm:p-6"
            >
              {current ? (
                <>
                  <p className="font-display text-h3 tracking-display text-tone-fg">{current.props.title}</p>
                  <p className="mt-2 max-w-measure leading-relaxed text-tone-muted">{current.props.body}</p>
                </>
              ) : null}
            </div>
          </div>
        </div>
      </div>
    </SectionShell>
  );
}
