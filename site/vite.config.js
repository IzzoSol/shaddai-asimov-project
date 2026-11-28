import { defineConfig } from 'vite';
// Relative base so the build works from any subpath (GitHub Pages, Render static, a file server).
export default defineConfig({ base: './', build: { chunkSizeWarningLimit: 700 } });
