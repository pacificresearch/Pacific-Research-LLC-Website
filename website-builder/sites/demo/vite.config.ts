import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  resolve: {
    // One React across the site and the shared packages. three.js and R3F are
    // owned by @wsb/graphics alone, so pnpm already guarantees a single copy.
    dedupe: ["react", "react-dom"],
  },
  build: {
    target: "es2020",
    sourcemap: false,
    chunkSizeWarningLimit: 1600,
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (!id.includes("node_modules")) return undefined;
          if (/[\/]three[\/]/.test(id)) return "three";
          if (/@react-three|postprocessing|three-stdlib|maath|n8ao/.test(id)) return "r3f";
          if (/[\/](react|react-dom|scheduler)[\/]/.test(id)) return "react";
          return "vendor";
        },
      },
    },
  },
  server: { host: true },
});
