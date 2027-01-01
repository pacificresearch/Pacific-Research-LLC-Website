import { blocksOf } from "@wsb/schema";
import { CtaRow, Heading, Paragraphs, SectionShell, plain, type SectionComponentProps } from "../primitives/index.js";

/** Closing band: one strong ask, quiet navigation, honest small print. */
export function MinimalFooterCTA({ section, art }: SectionComponentProps) {
  const [heading] = blocksOf(section.children, "heading");
  const texts = blocksOf(section.children, "text");
  const ctas = blocksOf(section.children, "cta");
  const links = blocksOf(section.children, "link");
  const year = new Date().getFullYear();
  return (
    <SectionShell section={section} art={art} innerClassName="pt-[clamp(5rem,12vw,10rem)] pb-10">
      <div
        aria-hidden
        className="pointer-events-none absolute inset-x-0 top-0 -z-10 h-[70%]"
        style={{
          background:
            "radial-gradient(60% 80% at 50% 0%, rgb(var(--c-glow) / 0.22), transparent 70%), radial-gradient(40% 50% at 85% 10%, rgb(var(--c-accent2) / 0.16), transparent 70%)",
        }}
      />
      <footer className="flex flex-col gap-[clamp(4rem,10vw,8rem)]">
        <div className="max-w-4xl">
          {heading ? <Heading block={heading} /> : null}
          <div className="mt-6 max-w-measure space-y-4">
            <Paragraphs blocks={texts} />
          </div>
          <CtaRow blocks={ctas} className="mt-10" />
        </div>
        <div className="flex flex-col gap-6 border-t border-tone-line pt-8 text-sm text-tone-muted md:flex-row md:items-center md:justify-between">
          <p className="font-display text-base text-tone-fg">{plain(art.name)}</p>
          {links.length ? (
            <nav aria-label="Footer">
              <ul className="flex flex-wrap gap-x-6 gap-y-3">
                {links.map((l) => (
                  <li key={l.id}>
                    <a className="transition-colors hover:text-tone-accent" href={l.props.href}>
                      {l.props.label}
                    </a>
                  </li>
                ))}
              </ul>
            </nav>
          ) : null}
          <p>© {year} {plain(art.name)}</p>
        </div>
      </footer>
    </SectionShell>
  );
}
