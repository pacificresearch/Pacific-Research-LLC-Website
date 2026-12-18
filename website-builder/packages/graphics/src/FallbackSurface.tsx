import type { CSSProperties } from "react";
import { hexToRgba } from "./color";
import type { ColorTriple } from "./types";

export interface FallbackSurfaceProps {
  colors: ColorTriple;
  className?: string;
  label?: string;
  variant?: "backdrop" | "object";
}

const STYLE_ID_CSS = `
@keyframes wsb-gfx-drift {
  0% { transform: translate3d(-4%, -3%, 0) scale(1); }
  50% { transform: translate3d(4%, 3%, 0) scale(1.08); }
  100% { transform: translate3d(-4%, -3%, 0) scale(1); }
}
@keyframes wsb-gfx-spin {
  from { transform: rotate(0deg); }
  to { transform: rotate(360deg); }
}
@keyframes wsb-gfx-breathe {
  0%, 100% { transform: translate(-50%, -50%) scale(1); }
  50% { transform: translate(-50%, -50%) scale(1.045); }
}
.wsb-gfx-drift { animation: wsb-gfx-drift 18s ease-in-out infinite; will-change: transform; }
.wsb-gfx-spin { animation: wsb-gfx-spin 40s linear infinite; will-change: transform; }
.wsb-gfx-breathe { animation: wsb-gfx-breathe 7s ease-in-out infinite; will-change: transform; }
@media (prefers-reduced-motion: reduce) {
  .wsb-gfx-drift, .wsb-gfx-spin, .wsb-gfx-breathe { animation: none !important; }
}
`;

const fill: CSSProperties = { position: "absolute", inset: 0 };

/** Styled 2D stand-in for WebGL scenes: layered gradients with gentle motion. */
export function FallbackSurface({
  colors,
  className,
  label,
  variant = "backdrop",
}: FallbackSurfaceProps): JSX.Element {
  const [dark, mid, light] = colors;
  const a11y = label
    ? ({ role: "img", "aria-label": label } as const)
    : ({ "aria-hidden": true } as const);

  const root: CSSProperties = {
    position: "absolute",
    inset: 0,
    overflow: "hidden",
    pointerEvents: "none",
    background:
      variant === "backdrop"
        ? `linear-gradient(160deg, ${dark} 0%, ${hexToRgba(mid, 0.85)} 55%, ${dark} 100%)`
        : "transparent",
  };

  if (variant === "object") {
    const orb: CSSProperties = {
      position: "absolute",
      left: "50%",
      top: "50%",
      width: "min(70%, 70vmin)",
      aspectRatio: "1 / 1",
      borderRadius: "50%",
      transform: "translate(-50%, -50%)",
      background: [
        `radial-gradient(circle at 32% 28%, ${hexToRgba(light, 0.95)} 0%, ${hexToRgba(light, 0)} 32%)`,
        `radial-gradient(circle at 70% 78%, ${hexToRgba(mid, 0.9)} 0%, ${hexToRgba(mid, 0)} 55%)`,
        `radial-gradient(circle at 50% 50%, ${mid} 0%, ${dark} 78%)`,
      ].join(", "),
      boxShadow: `0 0 80px 10px ${hexToRgba(light, 0.25)}, inset -20px -30px 60px ${hexToRgba(dark, 0.6)}`,
    };
    const sheen: CSSProperties = {
      position: "absolute",
      inset: "-10%",
      borderRadius: "50%",
      background: `conic-gradient(from 0deg, ${hexToRgba(light, 0)} 0deg, ${hexToRgba(light, 0.35)} 70deg, ${hexToRgba(light, 0)} 140deg, ${hexToRgba(mid, 0.3)} 230deg, ${hexToRgba(light, 0)} 360deg)`,
      mixBlendMode: "screen",
    };
    const glow: CSSProperties = {
      ...fill,
      background: `radial-gradient(circle at 50% 50%, ${hexToRgba(mid, 0.35)} 0%, ${hexToRgba(mid, 0)} 60%)`,
    };
    return (
      <div className={className} style={root} {...a11y}>
        <style>{STYLE_ID_CSS}</style>
        <div style={glow} />
        <div className="wsb-gfx-breathe" style={orb}>
          <div style={{ position: "absolute", inset: 0, borderRadius: "50%", overflow: "hidden" }}>
            <div className="wsb-gfx-spin" style={sheen} />
          </div>
        </div>
      </div>
    );
  }

  const blobs: CSSProperties = {
    position: "absolute",
    inset: "-20%",
    background: [
      `radial-gradient(ellipse 55% 45% at 22% 28%, ${hexToRgba(light, 0.55)} 0%, ${hexToRgba(light, 0)} 70%)`,
      `radial-gradient(ellipse 50% 60% at 78% 70%, ${hexToRgba(mid, 0.75)} 0%, ${hexToRgba(mid, 0)} 70%)`,
      `radial-gradient(ellipse 40% 40% at 60% 20%, ${hexToRgba(light, 0.3)} 0%, ${hexToRgba(light, 0)} 70%)`,
    ].join(", "),
    filter: "blur(20px)",
  };
  const conic: CSSProperties = {
    position: "absolute",
    left: "50%",
    top: "50%",
    width: "200vmax",
    height: "200vmax",
    marginLeft: "-100vmax",
    marginTop: "-100vmax",
    background: `conic-gradient(from 90deg at 50% 50%, ${hexToRgba(dark, 0)} 0deg, ${hexToRgba(mid, 0.25)} 90deg, ${hexToRgba(light, 0.18)} 180deg, ${hexToRgba(dark, 0)} 270deg, ${hexToRgba(dark, 0)} 360deg)`,
    mixBlendMode: "screen",
    opacity: 0.8,
  };
  const vignette: CSSProperties = {
    ...fill,
    background: `radial-gradient(ellipse at 50% 50%, ${hexToRgba(dark, 0)} 45%, ${hexToRgba(dark, 0.65)} 100%)`,
  };

  return (
    <div className={className} style={root} {...a11y}>
      <style>{STYLE_ID_CSS}</style>
      <div className="wsb-gfx-spin" style={conic} />
      <div className="wsb-gfx-drift" style={blobs} />
      <div style={vignette} />
    </div>
  );
}
