// Actual documentation routes: text must remain readable inside its own diagram node.
// cd frontend && npm run build && node ../tests/template/diagram_readability.test.ts OUTPUT_DIR
import assert from 'node:assert/strict';
import test from 'node:test';
import { createRequire } from 'node:module';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { mkdir, writeFile } from 'node:fs/promises';
const frontend = resolve(dirname(fileURLToPath(import.meta.url)), '../../frontend');
const require = createRequire(join(frontend, 'package.json'));
const { chromium } = require('playwright');
const { servePages } = require('@fasl-work/caos-app-shell/serve');
test('adversarial: documentation diagrams retain readable labels inside their own nodes', async () => {
assert.ok(process.argv[2], 'provide an external capture directory');
const output = resolve(process.argv[2]);
await mkdir(output, { recursive: true });
const server = await servePages(join(frontend, 'dist'), '/', 0);
let browser;
const records = [];
try {
  browser = await chromium.launch({ headless: true, args: ['--no-proxy-server'] });
  for (const width of [390, 768, 1280, 2560]) for (const lang of ['en', 'es'])
    for (const theme of ['light', 'dark']) for (const wide of [false, true]) {
      const page = await browser.newPage({ viewport: { width, height: 900 } });
      const errors = [];
      page.on('pageerror', e => errors.push(e.message));
      await page.addInitScript(({ lang, theme }) => {
        localStorage.setItem('caos.lang', lang); localStorage.setItem('caos.theme', theme);
      }, { lang, theme });
      await page.goto(`${server.url.replace(/\/$/, '')}/implementation`, { waitUntil: 'networkidle' });
      if (wide) await page.addStyleTag({ content: ':root, :root[data-theme] { --font-sans: Verdana, "DejaVu Sans", sans-serif !important; }' });
      await page.evaluate(() => document.fonts.ready);
      const geometry = await page.evaluate(() => {
        // The legacy SVG is measured too, so the old implementation fails on actual tiny/escaped text.
        const figures = [...document.querySelectorAll('[data-flow-figure], svg.fig-svg')];
        return figures.map(figure => ({ label: figure.getAttribute('aria-label'), nodes:
          [...figure.querySelectorAll('[data-flow-node], g:has(> rect)')].map(node => {
            const box = (node.querySelector('rect') || node).getBoundingClientRect();
            const labels = [...node.querySelectorAll('[data-flow-label], text')].map(label => {
              const range = document.createRange(); range.selectNodeContents(label);
              const rects = [...range.getClientRects()];
              const font = Number.parseFloat(getComputedStyle(label).fontSize);
              const scale = label instanceof SVGGraphicsElement ? Math.hypot(label.getScreenCTM().a, label.getScreenCTM().b) : 1;
              const splitWords = [];
              if (!(label instanceof SVGGraphicsElement) && label.firstChild?.nodeType === Node.TEXT_NODE) {
                for (const word of label.textContent.matchAll(/\S+/g)) {
                  const token = document.createRange();
                  token.setStart(label.firstChild, word.index); token.setEnd(label.firstChild, word.index + word[0].length);
                  if (token.getClientRects().length > 1) splitWords.push(word[0]);
                }
              }
              return { text: label.textContent, font: getComputedStyle(label).fontFamily, px: font * scale, splitWords, inside: rects.every(r => r.left >= box.left - 1 && r.right <= box.right + 1 && r.top >= box.top - 1 && r.bottom <= box.bottom + 1) };
            });
            return { labels };
          }) }));
      });
      records.push({ width, lang, theme, wide, geometry, errors });
      await writeFile(join(output, 'measurements.json'), JSON.stringify(records, null, 2));
      assert.ok(geometry.length, 'actual architecture diagram is present');
      assert.equal(geometry[0].nodes.length, 5, 'all five architecture stages remain visible');
      for (const figure of geometry) for (const node of figure.nodes) {
        assert.ok(node.labels.length, 'each node retains its actual label');
        for (const label of node.labels) {
          assert.ok(label.px >= 13 - .01, `readable effective CSS text: ${JSON.stringify({ width, lang, theme, wide, label })}`);
          assert.ok(label.inside, `label fits its own node: ${JSON.stringify({ width, lang, theme, wide, label })}`);
          assert.deepEqual(label.splitWords, [], `ordinary words remain intact: ${JSON.stringify({width,lang,theme,wide,label})}`);
          if (wide) assert.match(label.font, /Verdana/, 'official wider-font profile reaches the actual label');
        }
      }
      assert.deepEqual(errors, []);
      await page.screenshot({ path: join(output, `${width}-${lang}-${theme}-${wide ? 'wide' : 'regular'}.png`), fullPage: true });
      await page.close();
    }
  console.log(`Documentation diagrams: ${records.length} rendered language/theme/font/viewport contexts passed`);
} finally {
  await browser?.close(); await server.close();
}
});
