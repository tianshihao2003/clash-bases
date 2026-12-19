// @ts-check
import { defineConfig } from 'astro/config';
import tailwind from '@astrojs/tailwind';
import sitemap from '@astrojs/sitemap';

export default defineConfig({
  // TODO: 部署后替换为真实域名（影响 sitemap 与 canonical/OG 链接）
  site: 'https://clash-bases.vercel.app',
  integrations: [tailwind(), sitemap()],
  output: 'static',
});
