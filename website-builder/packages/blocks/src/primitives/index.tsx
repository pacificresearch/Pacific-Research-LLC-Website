import { Fragment, type CSSProperties, type ReactNode } from "react";
import type { ArtDirection, BlockNode, SectionNode } from "@wsb/schema";
import { toneVariables } from "../theme.js";

/** Shared props every section component receives. Optional props carry defaults. */
export interface SectionComponentProps {
  section: SectionNode;
  art: ArtDirection;
  /** Position on the page; 0 = first band. */
  index?: number;
}

export function cx(...parts: Array<string | false | null | undefined>): string {
  return parts.filter(Boolean).join(" ");
}

/** `*word*` → accent-italic emphasis. Everything else is plain, selectable text. */
export function RichText({ text }: { text: string }) {
  const parts = text.split(/(\*[^*]+\*)/g).filter((s) => s.length > 0);
  return (
    <>
      {parts.map((part, i) =>
        part.startsWith("*") && part.endsWith("*") && part.length > 2 ? (
          <em key={i} className="font-display italic text-tone-accent">
            {part.slice(1, -1)}
          </em>
        ) : (
          <Fragment key={i}>{part}</Fragment>
        ),
      )}
    </>
  );
}

export const plain = (text: string) => text.replace(/\*/g, "");

export function Eyebrow({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <p className={cx("font-mono text-eyebrow uppercase text-tone-accent", className)}>
      <span aria-hidden className="mr-3 inline-block h-px w-8 translate-y-[-0.3em] bg-current align-middle" />
      {children}
    </p>
  );
}

const SIZE: Record<1 | 2 | 3, string> = { 1: "text-display", 2: "text-h2", 3: "text-h3" };

export function Heading({
  block,
  as,
  className,
}: {
  block: Extract<BlockNode, { kind: "heading" }>;
  as?: "h1" | "h2" | "h3";
  className?: string;
}) {
  const { level, text, eyebrow } = block.props;
  const Tag = as ?? (`h${level}` as "h1" | "h2" | "h3");
  return (
    <div className="min-w-0">
      {eyebrow ? <Eyebrow className="mb-5">{eyebrow}</Eyebrow> : null}
      <Tag className={cx("font-display tracking-display text-tone-fg", SIZE[level], className)}>
        <RichText text={text} />
      </Tag>
    </div>
  );
}

export function Cta({
  block,
  className,
}: {
  block: Extract<BlockNode, { kind: "cta" }>;
  className?: string;
}) {
  const { label, href, variant } = block.props;
  const base =
    "group inline-flex min-h-[48px] items-center gap-3 rounded-full px-6 py-3 text-[0.95rem] font-medium tracking-wide transition-[transform,background-color,box-shadow,color] duration-300 ease-out hover:-translate-y-0.5 active:translate-y-0";
  const styles =
    variant === "ghost"
      ? "border border-tone-line text-tone-fg hover:border-tone-accent hover:text-tone-accent"
      : "bg-tone-accent text-tone shadow-[0_10px_40px_-12px_rgb(var(--t-accent)/0.7)] hover:shadow-[0_18px_50px_-12px_rgb(var(--t-accent)/0.9)]";
  return (
    <a href={href} className={cx(base, styles, className)}>
      <span>{label}</span>
      <span aria-hidden className="transition-transform duration-300 group-hover:translate-x-1">
        →
      </span>
    </a>
  );
}

export function CtaRow({ blocks, className }: { blocks: Array<Extract<BlockNode, { kind: "cta" }>>; className?: string }) {
  if (blocks.length === 0) return null;
  return (
    <div className={cx("flex flex-wrap items-center gap-3 sm:gap-4", className)}>
      {blocks.map((b) => (
        <Cta key={b.id} block={b} />
      ))}
    </div>
  );
}

export function StatRow({ blocks, className }: { blocks: Array<Extract<BlockNode, { kind: "stat" }>>; className?: string }) {
  if (blocks.length === 0) return null;
  return (
    <dl className={cx("grid grid-cols-2 gap-x-6 gap-y-6 sm:grid-cols-4", className)}>
      {blocks.map((b) => (
        <div key={b.id} className="min-w-0 border-t border-tone-line pt-4">
          <dt className="sr-only">{b.props.label}</dt>
          <dd className="font-display text-h3 tracking-display text-tone-fg">{b.props.value}</dd>
          <dd aria-hidden className="mt-1 text-sm text-tone-muted">
            {b.props.label}
          </dd>
        </div>
      ))}
    </dl>
  );
}

export function Paragraphs({ blocks, className }: { blocks: Array<Extract<BlockNode, { kind: "text" }>>; className?: string }) {
  return (
    <>
      {blocks.map((b, i) => (
        <p key={b.id} className={cx(i === 0 ? "text-lead text-tone-fg/90" : "text-base leading-relaxed text-tone-muted", className)}>
          <RichText text={b.props.text} />
        </p>
      ))}
    </>
  );
}

/** Band wrapper: tone tokens, anchor id, horizontal clipping, consistent gutters. */
export function SectionShell({
  section,
  art,
  className,
  innerClassName,
  children,
  style,
  full = false,
  label,
}: {
  section: SectionNode;
  art: ArtDirection;
  className?: string;
  innerClassName?: string;
  children: ReactNode;
  style?: CSSProperties;
  /** When true the inner shell is not width-constrained (full-bleed content). */
  full?: boolean;
  label?: string;
}) {
  return (
    <section
      id={section.id}
      aria-label={label}
      data-component={section.component}
      style={{ ...toneVariables(section.tone, art), ...style }}
      className={cx("relative isolate w-full overflow-hidden bg-tone text-tone-fg", className)}
    >
      {full ? (
        children
      ) : (
        <div className={cx("mx-auto w-full max-w-shell px-5 sm:px-8 lg:px-12", innerClassName)}>{children}</div>
      )}
    </section>
  );
}
