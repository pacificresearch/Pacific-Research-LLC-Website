/**
 * Shared Tailwind preset. Every colour/font is a CSS variable written by
 * <ArtDirectionProvider>, so one preset serves every site's art direction.
 * Sites add `content` globs for their own files plus packages/blocks/src.
 */
const v = (name) => `rgb(var(${name}) / <alpha-value>)`;

/** @type {import('tailwindcss').Config} */
module.exports = {
  theme: {
    extend: {
      colors: {
        bg: v("--c-bg"),
        surface: v("--c-surface"),
        ink: v("--c-ink"),
        muted: v("--c-muted"),
        accent: v("--c-accent"),
        accent2: v("--c-accent2"),
        glow: v("--c-glow"),
        tone: {
          DEFAULT: v("--t-bg"),
          fg: v("--t-fg"),
          muted: v("--t-muted"),
          accent: v("--t-accent"),
          line: v("--t-line"),
        },
      },
      fontFamily: {
        display: "var(--f-display)",
        body: "var(--f-body)",
        mono: "var(--f-mono)",
      },
      fontSize: {
        // Fluid clamp() scale: min @ 360px viewport, max @ ~1440px.
        display: ["clamp(2.5rem, 1.05rem + 6.4vw, 7rem)", { lineHeight: "0.98" }],
        kinetic: ["clamp(2.25rem, 0.9rem + 6.8vw, 7.5rem)", { lineHeight: "1" }],
        h2: ["clamp(1.9rem, 1.2rem + 3.1vw, 4rem)", { lineHeight: "1.05" }],
        h3: ["clamp(1.2rem, 1rem + 0.9vw, 1.7rem)", { lineHeight: "1.2" }],
        lead: ["clamp(1.05rem, 0.95rem + 0.55vw, 1.375rem)", { lineHeight: "1.55" }],
        eyebrow: ["clamp(0.7rem, 0.66rem + 0.18vw, 0.8rem)", { lineHeight: "1.3", letterSpacing: "0.18em" }],
      },
      borderRadius: {
        art: "var(--radius)",
        "art-lg": "calc(var(--radius) * 1.6)",
      },
      letterSpacing: { display: "var(--display-tracking)" },
      maxWidth: { shell: "88rem", measure: "40rem" },
      keyframes: {
        "wsb-marquee": { from: { transform: "translate3d(0,0,0)" }, to: { transform: "translate3d(-50%,0,0)" } },
        "wsb-rise": { from: { opacity: "0", transform: "translate3d(0,14px,0)" }, to: { opacity: "1", transform: "none" } },
      },
      animation: {
        "wsb-rise": "wsb-rise 900ms cubic-bezier(.2,.7,.2,1) both",
      },
    },
  },
};
