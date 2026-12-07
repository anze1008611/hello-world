// 打包嘉应学院三维模型查看器：
//   1) esbuild 把 campus3d.js 打成 campus3d.bundle.js（three 取自 video/node_modules，先在 video/ 下 npm ci）
//   2) 把 viewer.html、脚本和 GLB 内联成单个文件 ../jiaying-campus-3d.html（双击即可打开）
// 用法：node models/jiaying_university/viewer/build_viewer.mjs
import { createRequire } from 'node:module';
import { readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const nodeModules = join(here, '..', '..', '..', 'video', 'node_modules');
const esbuild = createRequire(join(nodeModules, 'x.js'))('esbuild');
await esbuild.build({ entryPoints: [join(here, 'campus3d.js')], bundle: true, format: 'iife', globalName: 'Campus3D',
  minify: true, logLevel: 'warning', nodePaths: [nodeModules], outfile: join(here, 'campus3d.bundle.js') });

const read = (f) => readFileSync(join(here, f), 'utf8');
const inline = (src) => `<script>${src.replace(/<\/script/gi, '<\\/script')}</script>`;
const glb = readFileSync(join(here, '..', 'blender', 'jiaying-campus.glb'));
const glbUri = 'data:model/gltf-binary;base64,' + glb.toString('base64');
const html = read('viewer.html')
  .replace('<script src="campus3d.bundle.js"></script>', () =>
    inline(`window.CAMPUS_GLB = ${JSON.stringify(glbUri)};`) + '\n' + inline(read('campus3d.bundle.js')));
const out = join(here, '..', 'jiaying-campus-3d.html');
writeFileSync(out, html);
console.log('单文件查看器:', out, (html.length / 1e6).toFixed(1), 'MB');
