// 按 storyboard.json 依次渲染每个场景，再用 FFmpeg 无损拼接成一个完整视频。
// 用法: node build.mjs [storyboard.json]
import { execFileSync } from 'node:child_process';
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs';
import path from 'node:path';

const sbPath = process.argv[2] || 'storyboard.json';
const sb = JSON.parse(readFileSync(sbPath, 'utf8'));
const fps = sb.fps || 30;
const partsDir = path.join('out', 'parts-' + path.basename(sb.output || 'full.mp4', '.mp4'));
mkdirSync(partsDir, { recursive: true });

const parts = sb.scenes.map((s, i) => {
  const out = path.join(partsDir, `${String(i + 1).padStart(2, '0')}-${path.basename(s.file, '.html')}.mp4`);
  const args = ['render.mjs', s.file, out, '--fps', String(fps)];
  for (const [k, v] of Object.entries(s.params || {})) args.push('--param', `${k}=${v}`);
  console.log(`\n[${i + 1}/${sb.scenes.length}] ${s.file}`);
  execFileSync('node', args, { stdio: 'inherit' });
  return out;
});

// 各段编码参数相同，用 concat demuxer 直接拼接，不重新编码
const list = path.join(partsDir, 'list.txt');
writeFileSync(list, parts.map((p) => `file '${path.resolve(p)}'`).join('\n'));
const output = sb.output || 'out/full.mp4';
const ff = ['-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', list];
if (sb.audio) ff.push('-i', sb.audio, '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-shortest');
else ff.push('-c', 'copy');
ff.push('-movflags', '+faststart', output);
execFileSync('ffmpeg', ff, { stdio: 'inherit' });
console.log(`\n完整视频: ${output}`);
