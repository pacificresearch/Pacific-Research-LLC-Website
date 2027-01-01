/** Site Tailwind config: the shared preset + this site's files + the shared kit. */
module.exports = {
  presets: [require("@wsb/blocks/tailwind-preset")],
  content: [
    "./index.html",
    "./main.tsx",
    "./overrides/**/*.{ts,tsx}",
    "../../packages/blocks/src/**/*.{ts,tsx}",
    "../../packages/graphics/src/**/*.{ts,tsx}",
  ],
};
