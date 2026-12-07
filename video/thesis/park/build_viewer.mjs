// 打包阳明公园三维模型：
//   1) esbuild 把 park3d.js 打成 park3d.bundle.js
//   2) 把 viewer.html、脚本和精细模型 GLB 内联成单个文件 yangming-park-3d.html（双击即可打开）
// 用法（在 video/ 目录下）：node thesis/park/build_viewer.mjs
import { execFileSync } from 'node:child_process';
import { readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const video = join(here, '..', '..');
execFileSync(join(video, 'node_modules/.bin/esbuild'), [join(here, 'park3d.js'), '--bundle', '--format=iife',
  '--global-name=Park3D', '--minify', '--log-level=warning', '--outfile=' + join(here, 'park3d.bundle.js')], { stdio: 'inherit' });

const read = (f) => readFileSync(join(here, f), 'utf8');
const inline = (src) => `<script>${src.replace(/<\/script/gi, '<\\/script')}</script>`;
// 精细模型由 blender/build_park.py 生成；这里把 GLB 以 data URI 内联
const glb = readFileSync(join(here, 'blender/yangming-park-detail.glb'));
const glbUri = 'data:model/gltf-binary;base64,' + glb.toString('base64');
let html = read('viewer.html')
  .replace('<script src="park3d.bundle.js"></script>', () =>
    inline(`window.PARK_GLB = ${JSON.stringify(glbUri)};`) + '\n' + inline(read('park3d.bundle.js')));
const outHtml = join(here, 'yangming-park-3d.html');
writeFileSync(outHtml, html);
console.log('单文件查看器:', outHtml, (html.length / 1e6).toFixed(1), 'MB');
