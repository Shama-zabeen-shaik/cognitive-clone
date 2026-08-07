import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// Local Windows ARM64 preview: the Cloudflare workerd binary is x64-only.
// Production builds continue to use vite.config.ts with the Cloudflare plugin.
export default defineConfig({
  root: "local-preview",
  publicDir: "../public",
  plugins: [react()],
  server: {
    host: "127.0.0.1",
    port: 4177,
  },
});
