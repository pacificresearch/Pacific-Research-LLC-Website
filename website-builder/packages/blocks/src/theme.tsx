import { createContext, useContext, useEffect, useMemo, type CSSProperties, type ReactNode } from "react";
import { contrastRatio, hexToRgb, mixHex, type ArtDirection, type SectionNode } from "@wsb/schema";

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

export interface ToneColors {
  bg: string;
  fg: string;
  muted: string;
  accent: string;
  line: string;
}

/** Pick whichever of the candidates reads best on `bg`. */
function bestInk(bg: string, ...candidates: string[]): string {
  let best = candidates[0] ?? "#ffffff";
  for (const c of candidates) if (contrastRatio(bg, c) > contrastRatio(bg, best)) best = c;
  return best;
}

export function toneColors(tone: SectionNode["tone"], art: ArtDirection): ToneColors {
  const p = art.palette;
  switch (tone) {
    case "surface":
      return { bg: p.surface, fg: p.ink, muted: p.inkMuted, accent: p.accent, line: mixHex(p.surface, p.ink, 0.14) };
    case "accent": {
      const fg = bestInk(p.accent, p.background, p.ink, "#0b0b0f", "#ffffff");
      return { bg: p.accent, fg, muted: mixHex(p.accent, fg, 0.78), accent: fg, line: mixHex(p.accent, fg, 0.25) };
    }
    case "inverse": {
      const fg = bestInk(p.ink, p.background, "#0b0b0f", "#ffffff");
      const accent = contrastRatio(p.ink, p.accent2) >= 3 ? p.accent2 : fg;
      return { bg: p.ink, fg, muted: mixHex(p.ink, fg, 0.72), accent, line: mixHex(p.ink, fg, 0.18) };
    }
    case "base":
    default:
      return { bg: p.background, fg: p.ink, muted: p.inkMuted, accent: p.accent, line: mixHex(p.background, p.ink, 0.14) };
  }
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
