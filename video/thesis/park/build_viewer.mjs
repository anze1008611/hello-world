// 打包阳明公园三维模型：
//   1) esbuild 把 park3d.js 打成 park3d.bundle.js
//   2) 把 viewer.html、数据、脚本、纹理内联成单个文件 yangming-park-3d.html（双击即可打开）
//   3) 用 Playwright 在无头浏览器中导出 yangming-park.glb
// 用法（在 video/ 目录下）：node thesis/park/build_viewer.mjs
import { execFileSync } from 'node:child_process';
import { readFileSync, writeFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { dirname, join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const video = join(here, '..', '..');
execFileSync(join(video, 'node_modules/.bin/esbuild'), [join(here, 'park3d.js'), '--bundle', '--format=iife',
  '--global-name=Park3D', '--minify', '--log-level=warning', '--outfile=' + join(here, 'park3d.bundle.js')], { stdio: 'inherit' });

const read = (f) => readFileSync(join(here, f), 'utf8');
const uri = (f) => 'data:image/jpeg;base64,' + readFileSync(join(here, f)).toString('base64');
const inline = (src) => `<script>${src.replace(/<\/script/gi, '<\\/script')}</script>`;
let html = read('viewer.html')
  .replace('<script src="park-data.js"></script>', () => inline(read('park-data.js') +
    `\nwindow.PARK_TEX = ${JSON.stringify({ map: uri('park-map.jpg'), sat: uri('park-sat.jpg') })};`))
  .replace('<script src="park3d.bundle.js"></script>', () => inline(read('park3d.bundle.js')));
const outHtml = join(here, 'yangming-park-3d.html');
writeFileSync(outHtml, html);
console.log('单文件查看器:', outHtml, (html.length / 1e6).toFixed(1), 'MB');

const { chromium } = createRequire(import.meta.url)('playwright');
const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
const page = await browser.newPage();
await page.goto(pathToFileURL(outHtml).href);
await page.waitForFunction(() => window.viewer);
await page.waitForTimeout(1500);                       // 等纹理解码
const b64 = await page.evaluate(async () => {
  const buf = new Uint8Array(await window.viewer.exportGLB());
  let s = ''; for (let i = 0; i < buf.length; i += 0x8000) s += String.fromCharCode(...buf.subarray(i, i + 0x8000));
  return btoa(s);
});
await browser.close();
const glb = Buffer.from(b64, 'base64');
writeFileSync(join(here, 'yangming-park.glb'), glb);
console.log('GLB:', join(here, 'yangming-park.glb'), (glb.length / 1e6).toFixed(1), 'MB');
