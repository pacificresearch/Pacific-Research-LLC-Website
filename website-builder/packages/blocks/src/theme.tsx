import { createContext, useContext, useEffect, useMemo, type CSSProperties, type ReactNode } from "react";
import { hexToRgb, toneColors, type ArtDirection, type SectionNode } from "@wsb/schema";

export { toneColors, type ToneColors } from "@wsb/schema";

const ArtCtx = createContext<ArtDirection | null>(null);

export function useArtDirection(): ArtDirection {
  const v = useContext(ArtCtx);
  if (!v) throw new Error("useArtDirection must be used inside <ArtDirectionProvider>");
  return v;
}

const triplet = (hex: string) => hexToRgb(hex).join(" ");

const RADIUS: Record<ArtDirection["radius"], string> = { none: "0px", soft: "10px", round: "22px" };

/** Root CSS variables for an art direction. */
export function artVariables(art: ArtDirection): CSSProperties {
  const p = art.palette;
  return {
    "--c-bg": triplet(p.background),
    "--c-surface": triplet(p.surface),
    "--c-ink": triplet(p.ink),
    "--c-muted": triplet(p.inkMuted),
    "--c-accent": triplet(p.accent),
    "--c-accent2": triplet(p.accent2),
    "--c-glow": triplet(p.glow),
    "--f-display": art.typography.display,
    "--f-body": art.typography.body,
    "--f-mono": art.typography.mono,
    "--radius": RADIUS[art.radius],
    "--display-tracking": `${art.typography.displayTracking}em`,
    ...toneVariables("base", art),
  } as CSSProperties;
}

export function toneVariables(tone: SectionNode["tone"], art: ArtDirection): CSSProperties {
  const t = toneColors(tone, art);
  return {
    "--t-bg": triplet(t.bg),
    "--t-fg": triplet(t.fg),
    "--t-muted": triplet(t.muted),
    "--t-accent": triplet(t.accent),
    "--t-line": triplet(t.line),
  } as CSSProperties;
}

export function ArtDirectionProvider({ art, children }: { art: ArtDirection; children: ReactNode }) {
  const vars = useMemo(() => artVariables(art), [art]);
  // Mirror the root tokens onto <html> so overscroll and body background match.
  useEffect(() => {
    const root = document.documentElement;
    const prev: Array<[string, string]> = [];
    for (const [k, val] of Object.entries(vars)) {
      prev.push([k, root.style.getPropertyValue(k)]);
      root.style.setProperty(k, String(val));
    }
    root.style.colorScheme = art.scheme;
    return () => {
      for (const [k, val] of prev) root.style.setProperty(k, val);
    };
  }, [vars, art.scheme]);
  return (
    <ArtCtx.Provider value={art}>
      <div style={vars} className="min-h-screen bg-bg font-body text-ink">
        {children}
      </div>
    </ArtCtx.Provider>
  );
}
