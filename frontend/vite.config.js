import fs from "node:fs";
import path from "node:path";
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

function getGalleryImages() {
  const galleryDir = path.resolve(__dirname, "public", "gallery");
  if (!fs.existsSync(galleryDir)) return [];
  try {
    return fs
      .readdirSync(galleryDir)
      .filter((name) => /\.(png|jpe?g|webp|gif)$/i.test(name))
      .sort()
      .map((name) => `/gallery/${name}`);
  } catch {
    return [];
  }
}

export default defineConfig({
  plugins: [react()],
  define: {
    __GALLERY_IMAGES__: JSON.stringify(getGalleryImages()),
  },
  server: {
    port: 5173,
    strictPort: true,
  },
});
