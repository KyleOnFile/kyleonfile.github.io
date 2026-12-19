import { defineConfig } from 'astro/config';

// Static site. Pages build to /udot.html etc. so the addresses stay exactly
// as they were on the old site (kyleonfile.com/udot, no trailing slash).
export default defineConfig({
  site: 'https://kyleonfile.com',
  trailingSlash: 'never',
  build: { format: 'file' },
});
