import { defineConfig } from 'vite';
// GitHub Pages serves this repo at /shaddai-asimov-project/.
export default defineConfig({
  base: '/shaddai-asimov-project/',
  build: { chunkSizeWarningLimit: 700 },
});
