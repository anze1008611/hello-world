// 打包《嘉园飞驰》为单个 HTML（双击即玩）：
//   1) esbuild 把 src/main.js 打成 game.bundle.js（three 取自 video/node_modules，先在 video/ 下 npm ci）
//   2) 把 index.html、脚本、校园 GLB、资产 GLB 与 world.json 内联到 ../jiaying-campus-game.html
// 用法：node models/jiaying_university/game/build_game.mjs
import { createRequire } from 'node:module';
import { readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const nodeModules = join(here, '..', '..', '..', 'video', 'node_modules');
const esbuild = createRequire(join(nodeModules, 'x.js'))('esbuild');
await esbuild.build({ entryPoints: [join(here, 'src', 'main.js')], bundle: true, format: 'iife', minify: true,
  logLevel: 'warning', nodePaths: [nodeModules], outfile: join(here, 'game.bundle.js'), target: ['es2020'] });

const uri = (f, mime) => `data:${mime};base64,` + readFileSync(f).toString('base64');
const data = {
  world: JSON.parse(readFileSync(join(here, 'data', 'world.json'), 'utf8')),
  campusGLB: uri(join(here, '..', 'blender', 'jiaying-campus.glb'), 'model/gltf-binary'),
  assetsGLB: uri(join(here, 'assets', 'game-assets.glb'), 'model/gltf-binary'),
};
const inline = (src) => `<script>${src.replace(/<\/script/gi, '<\\/script')}</script>`;
const html = readFileSync(join(here, 'index.html'), 'utf8').replace('<script src="game.bundle.js"></script>', () =>
  inline(`window.GAME_DATA = ${JSON.stringify(data)};`) + '\n' + inline(readFileSync(join(here, 'game.bundle.js'), 'utf8')));
const out = join(here, '..', 'jiaying-campus-game.html');
writeFileSync(out, html);
console.log('单文件游戏:', out, (Buffer.byteLength(html) / 1e6).toFixed(1), 'MB');
