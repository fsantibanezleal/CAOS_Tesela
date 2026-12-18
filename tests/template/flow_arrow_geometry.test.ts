// cd frontend && node ../tests/template/flow_arrow_geometry.test.ts OUTPUT_DIR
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

test('adversarial: rate-encoded flow arrows keep their actual marker geometry away from labels', async () => {
  assert.ok(process.argv[2], 'provide an external capture directory');
  const output = resolve(process.argv[2]);
  await mkdir(output, { recursive: true });
  const server = await servePages(join(frontend, 'dist'), '/', 0);
  let browser;
  let currentPage;
  const failures = [];
  const records = [];
  try {
    browser = await chromium.launch({ headless: true, args: ['--no-proxy-server'] });
    for (const width of [1280, 1600, 2560]) for (const lang of ['en', 'es']) for (const theme of ['light', 'dark']) {
      const page = await browser.newPage({ viewport: { width, height: 900 } });
      currentPage = page;
      const errors = [];
      page.on('pageerror', error => errors.push(error.message));
      page.on('requestfailed', request => failures.push({url: request.url(), error: request.failure()}));
      await page.addInitScript(({lang,theme}) => { localStorage.setItem('caos.lang',lang); localStorage.setItem('caos.theme',theme); }, {lang,theme});
      await page.goto(`${server.url.replace(/\/$/, '')}/story/context?case=EX02_epidemic`, { waitUntil: 'domcontentloaded' });
      await page.locator('[data-system-diagram][data-layout="desktop"]').waitFor();
      await page.evaluate(() => document.fonts.ready);
      const measure = () => page.evaluate(() => {
        const svg = document.querySelector('[data-system-diagram]');
        const text = [...svg.querySelectorAll('text')].map(el => ({text: el.textContent, box: el.getBoundingClientRect().toJSON()}));
        return [...svg.querySelectorAll('path[marker-end]')].map(path => {
          const id = path.getAttribute('marker-end').match(/#([^)]*)/)[1];
          const marker = svg.querySelector(`#${id}`);
          const shape = marker.querySelector('path').getBBox();
          const length = path.getTotalLength(), end = path.getPointAtLength(length), prev = path.getPointAtLength(Math.max(0,length-.01));
          const angle = Math.atan2(end.y-prev.y,end.x-prev.x);
          const scale = marker.getAttribute('markerUnits') === 'userSpaceOnUse' ? 1 : Number.parseFloat(getComputedStyle(path).strokeWidth);
          const points = [[shape.x,shape.y],[shape.x+shape.width,shape.y],[shape.x,shape.y+shape.height],[shape.x+shape.width,shape.y+shape.height]].map(([x,y]) => {
            const dx=(x-marker.refX.baseVal.value)*scale,dy=(y-marker.refY.baseVal.value)*scale;
            return new DOMPoint(end.x+dx*Math.cos(angle)-dy*Math.sin(angle),end.y+dx*Math.sin(angle)+dy*Math.cos(angle)).matrixTransform(path.getScreenCTM());
          });
          const box={left:Math.min(...points.map(p=>p.x)),right:Math.max(...points.map(p=>p.x)),top:Math.min(...points.map(p=>p.y)),bottom:Math.max(...points.map(p=>p.y))};
          return {id,units:marker.getAttribute('markerUnits'),stroke:Number.parseFloat(getComputedStyle(path).strokeWidth),box,collisions:text.filter(t => box.left<t.box.right && box.right>t.box.left && box.top<t.box.bottom && box.bottom>t.box.top).map(t=>t.text)};
        });
      });
      const geometry=await measure();
      records.push({width,lang,theme,geometry});
      await writeFile(join(output,'measurements.json'),JSON.stringify(records,null,2));
      assert.equal(geometry.length,2,'both equation-derived transitions are drawn');
      for(const arrow of geometry) assert.deepEqual(arrow.collisions,[],`marker-label keep-out ${JSON.stringify({width,lang,theme,arrow})}`);
      // Restore the original rate-scaled marker behavior: this must reproduce the defect.
      await page.locator('[data-system-diagram] marker').evaluateAll(markers => markers.forEach(marker => marker.removeAttribute('markerUnits')));
      const negative=await measure();
      assert.ok(negative.some(arrow=>arrow.collisions.length),'legacy marker-scaling negative control must fail');
      await page.locator('[data-system-diagram] marker').evaluateAll(markers => markers.forEach(marker => marker.setAttribute('markerUnits','userSpaceOnUse')));
      assert.deepEqual(errors, [], 'actual route has no page errors');
      await page.screenshot({path:join(output,`${width}-${lang}-${theme}.png`)});
      await page.close();
    }
    console.log(`Flow arrow geometry: ${records.length} actual story contexts and legacy negative controls passed`);
  } catch (error) {
    await writeFile(join(output, 'failure.json'), JSON.stringify({message: String(error), failures}, null, 2));
    if (currentPage && !currentPage.isClosed()) {
      await currentPage.screenshot({path:join(output,'failure.png'),timeout:5000}).catch(() => {});
      await currentPage.content().then(html => writeFile(join(output,'failure.html'),html)).catch(() => {});
    }
    throw error;
  } finally { await browser?.close(); await server.close(); }
});
