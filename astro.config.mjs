import { defineConfig } from 'astro/config';
import tailwindcss from '@tailwindcss/vite';

export default defineConfig({
  site: 'https://cherokee-project.com',
  output: 'static',
  build: { format: 'file' },
  trailingSlash: 'ignore',
  vite: {
    plugins: [tailwindcss()],
  },
});
