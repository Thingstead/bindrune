import { defineConfig } from 'astro/config';
import { unified } from '@astrojs/markdown-remark';
import starlight from '@astrojs/starlight';

export default defineConfig({
  site: 'https://bindrune.thingstead.io',
  base: '/docs',
  trailingSlash: 'always',
  outDir: './dist/docs',
  markdown: { processor: unified() },
  integrations: [starlight({
    title: 'Bindrune',
    favicon: '/bindrune-app.svg',
    logo: { src: '../website/bindrune-app.svg', alt: '' },
    components: { Hero: './src/Hero.astro' },
    customCss: ['./src/theme.css'],
    head: [{ tag: 'meta', attrs: { name: 'robots', content: 'noindex, nofollow' } }],
    sidebar: [
      { label: 'Use Bindrune', items: ['start', 'workspaces', 'verification'] },
      { label: 'Understand the design', items: ['architecture', 'roadmap'] },
      { label: 'Interactive demo', link: '/' },
    ],
  })],
});
