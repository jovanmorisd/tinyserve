import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// `npm run dev` serves the page and passes API calls on to a running tinyserve.
const server = "http://127.0.0.1:8000";
export default defineConfig({
  plugins: [react()],
  base: "./", // so the page works in a subfolder too, as on GitHub Pages
  // Allows reading ../benchmarks/results/summary.json while developing.
  server: { fs: { allow: [".."] }, proxy: { "/v1": server, "/metrics": server } },
});
