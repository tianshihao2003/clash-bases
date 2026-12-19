// @ts-check
import { defineConfig } from 'astro/config';
import tailwind from '@astrojs/tailwind';
import sitemap from '@astrojs/sitemap';

export default defineConfig({
  site: 'https://coc.tsh520.cn',
  integrations: [tailwind(), sitemap()],
  output: 'static',
});
