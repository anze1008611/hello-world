// 生成交互式 PPT 的单文件版本：讲稿（narration.json）、数据、脚本、图片全部内联，双击即可打开。
// 用法（在 video/ 目录下）：node thesis/ppt/build_ppt.mjs   （需先运行 thesis/park/build_viewer.mjs 生成 park3d.bundle.js）
import { readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url)), thesis = join(here, '..');
const notes = JSON.parse(readFileSync(join(thesis, 'narration.json'), 'utf8')).scenes;
const notesJs = '// 由 build_ppt.mjs 从 narration.json 生成\nwindow.NOTES = ' + JSON.stringify(notes, null, 1) + ';\n';
writeFileSync(join(here, 'notes.js'), notesJs);                 // 直接打开 slides.html 时使用

const read = (f) => readFileSync(join(here, f), 'utf8');
const uri = (f) => 'data:image/jpeg;base64,' + readFileSync(join(here, f)).toString('base64');
const inline = (src) => `<script>${src.replace(/<\/script/gi, '<\\/script')}</script>`;
const assets = { cover: uri('../assets/texture.jpg'), map: uri('../park/park-map.jpg'), sat: uri('../park/park-sat.jpg') };
const glbUri = 'data:model/gltf-binary;base64,' + readFileSync(join(thesis, 'park/blender/yangming-park-detail.glb')).toString('base64');
let html = read('slides.html');
for (const f of ['../assets/terrain.js', '../park/park-data.js', '../park/park3d.bundle.js', 'notes.js']) {
  const tag = `<script src="${f}"></script>`;
  if (!html.includes(tag)) throw new Error('找不到 ' + tag);
  html = html.replace(tag, () => inline(read(f) + (f === 'notes.js' ? `\nwindow.PPT_ASSETS = ${JSON.stringify(assets)};\nwindow.PARK_GLB = ${JSON.stringify(glbUri)};` : '')));
}
const out = join(here, 'thesis-proposal-interactive.html');
writeFileSync(out, html);
console.log(out, (html.length / 1e6).toFixed(1), 'MB');
