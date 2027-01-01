import { useRef } from "react";
import { blocksOf } from "@wsb/schema";
import { useReducedMotion, useScrollFrame } from "../hooks.js";
import { Heading, RichText, SectionShell, cx, type SectionComponentProps } from "../primitives/index.js";

/**
 * Kinetic typography band: two counter-running marquee rows whose offset is
 * also scroll-linked, then a row of numbered highlights. The first copy of
 * each row is real, readable text; the loop duplicate is aria-hidden.
 * Overflow is clipped inside the band, so the page never scrolls sideways.
 */
export function MotionFeatureStrip({ section, art }: SectionComponentProps) {
  const band = useRef<HTMLDivElement>(null);
  const rowA = useRef<HTMLDivElement>(null);
  const rowB = useRef<HTMLDivElement>(null);
  const reduced = useReducedMotion();
  const [heading] = blocksOf(section.children, "heading");
  const phrases = blocksOf(section.children, "phrase").map((b) => b.props.text);
  const features = blocksOf(section.children, "feature");
  const half = Math.ceil(phrases.length / 2);
  const rows = [phrases.slice(0, half), phrases.slice(half).length ? phrases.slice(half) : phrases.slice(0, half)];
  const k = art.motion.intensity;

  useScrollFrame(
    band,
    (p) => {
      const shift = Math.round((p - 0.5) * 240 * k);
      if (rowA.current) rowA.current.style.transform = `translate3d(${-shift}px,0,0)`;
      if (rowB.current) rowB.current.style.transform = `translate3d(${shift}px,0,0)`;
    },
    !reduced,
  );

  const duration = `${Math.round(70 - 40 * k)}s`;

  return (
    <SectionShell section={section} art={art} full className="py-[clamp(4rem,10vw,8rem)]">
      <div className="mx-auto w-full max-w-shell px-5 sm:px-8 lg:px-12">
        {heading ? <Heading block={heading} className="max-w-4xl" /> : null}
      </div>
      <div ref={band} className="mt-[clamp(2rem,5vw,4rem)] space-y-2 overflow-hidden border-y border-tone-line py-6">
        {rows.map((row, r) => (
          <div key={r} ref={r === 0 ? rowA : rowB} className="will-change-transform">
            {reduced ? (
              <p className="flex flex-wrap gap-x-8 px-5 font-display text-kinetic tracking-display sm:px-8 lg:px-12">
                {row.map((t, i) => (
                  <span key={i} className={cx(r === 1 && "text-transparent [-webkit-text-stroke:1px_rgb(var(--t-fg))]")}>
                    <RichText text={t} />
                  </span>
                ))}
              </p>
            ) : (
              <div
                className="wsb-marquee-track flex w-max whitespace-nowrap"
                data-dir={r === 1 ? "rev" : undefined}
                style={{ ["--wsb-marquee-duration" as string]: duration }}
              >
                {[0, 1].map((copy) => (
                  <p
                    key={copy}
                    aria-hidden={copy === 1 ? true : undefined}
                    className="flex shrink-0 items-center font-display text-kinetic tracking-display"
                  >
                    {row.map((t, i) => (
                      <span key={i} className="flex items-center">
                        <span
                          className={cx(
                            "px-[0.35em]",
                            r === 1 && "text-transparent [-webkit-text-stroke:1px_rgb(var(--t-fg)/0.85)]",
                          )}
                        >
                          <RichText text={t} />
                        </span>
                        <span aria-hidden className="text-[0.4em] text-tone-accent">
                          ✦
                        </span>
                      </span>
                    ))}
                  </p>
                ))}
              </div>
            )}
          </div>
        ))}
      </div>
      {features.length ? (
        <div className="mx-auto mt-[clamp(2.5rem,6vw,4.5rem)] grid w-full max-w-shell gap-8 px-5 sm:grid-cols-2 sm:px-8 lg:grid-cols-4 lg:px-12">
          {features.map((f, i) => (
            <div key={f.id} className="min-w-0">
              <p className="font-mono text-eyebrow text-tone-accent">{String(i + 1).padStart(2, "0")}</p>
              <h3 className="mt-3 font-display text-h3 tracking-display">{f.props.title}</h3>
              <p className="mt-3 leading-relaxed text-tone-muted">{f.props.body}</p>
            </div>
          ))}
        </div>
      ) : null}
    </SectionShell>
  );
}
