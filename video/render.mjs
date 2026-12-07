// 把一个 HTML 场景逐帧截图，再通过 FFmpeg 编码成 MP4。
//
// 用法：
//   node render.mjs <scene.html> <out.mp4> [--fps 30] [--audio music.mp3]
//                   [--param key=value ...] [--width 1920 --height 1080]
//
// 场景页面需要提供 window.__duration（秒）和 window.__seek(t)。
import { createRequire } from 'node:module';
import { spawn } from 'node:child_process';
import { mkdirSync } from 'node:fs';
import path from 'node:path';
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';

// 用 require 加载，这样全局安装的 playwright 也能找到
const { chromium } = createRequire(import.meta.url)('playwright');

function parseArgs(argv) {
  const opts = { fps: 30, width: 1920, height: 1080, audio: null, params: [] };
  const pos = [];
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === '--fps') opts.fps = Number(argv[++i]);
    else if (a === '--width') opts.width = Number(argv[++i]);
    else if (a === '--height') opts.height = Number(argv[++i]);
    else if (a === '--audio') opts.audio = argv[++i];
    else if (a === '--param') opts.params.push(argv[++i]);
    else pos.push(a);
  }
  if (pos.length < 2) {
    console.error('用法: node render.mjs <scene.html> <out.mp4> [--fps 30] [--audio file] [--param k=v]');
    process.exit(1);
  }
  [opts.scene, opts.out] = pos;
  return opts;
}

const opts = parseArgs(process.argv.slice(2));

// 用本地 HTTP 服务提供页面（ES 模块，如 three.js，不能从 file:// 加载）。
// 服务根目录为当前工作目录，场景路径相对于它。
const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.mjs': 'text/javascript',
  '.css': 'text/css', '.json': 'application/json', '.png': 'image/png', '.jpg': 'image/jpeg', '.svg': 'image/svg+xml' };
const root = process.cwd();
const server = createServer(async (req, res) => {
  const p = path.join(root, decodeURIComponent(new URL(req.url, 'http://x').pathname));
  if (!p.startsWith(root)) { res.writeHead(403).end(); return; }
  try {
    const body = await readFile(p);
    res.writeHead(200, { 'Content-Type': MIME[path.extname(p)] || 'application/octet-stream' }).end(body);
  } catch { res.writeHead(404).end(); }
});
await new Promise((r) => server.listen(0, '127.0.0.1', r));
const rel = path.relative(root, path.resolve(opts.scene)).split(path.sep).join('/');
const url = new URL(`http://127.0.0.1:${server.address().port}/${rel}`);
url.searchParams.set('render', '1');
for (const p of opts.params) {
  const i = p.indexOf('=');
  url.searchParams.set(p.slice(0, i), p.slice(i + 1));
}

mkdirSync(path.dirname(path.resolve(opts.out)), { recursive: true });

const browser = await chromium.launch();
const page = await browser.newPage({
  viewport: { width: opts.width, height: opts.height },
  deviceScaleFactor: 1,
});
await page.goto(url.href);
await page.waitForFunction(() => window.__ready !== false && typeof window.__seek === 'function');
await page.evaluate(() => document.fonts.ready);
const duration = await page.evaluate(() => window.__duration);
if (!duration) throw new Error('场景没有定义 window.__duration');

const total = Math.round(duration * opts.fps);

// FFmpeg 从 stdin 读取 PNG 帧序列
const ffArgs = ['-y', '-loglevel', 'error',
  '-f', 'image2pipe', '-framerate', String(opts.fps), '-i', '-'];
if (opts.audio) ffArgs.push('-i', opts.audio);
ffArgs.push('-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '18',
  '-preset', 'medium', '-movflags', '+faststart');
if (opts.audio) ffArgs.push('-c:a', 'aac', '-b:a', '192k', '-shortest');
ffArgs.push(opts.out);

const ff = spawn('ffmpeg', ffArgs, { stdio: ['pipe', 'inherit', 'inherit'] });
const ffDone = new Promise((res, rej) =>
  ff.on('close', (code) => (code === 0 ? res() : rej(new Error(`ffmpeg 退出码 ${code}`)))));

const t0 = Date.now();
for (let f = 0; f < total; f++) {
  await page.evaluate((t) => window.__seek(t), f / opts.fps);
  const buf = await page.screenshot({ type: 'png' });
  if (!ff.stdin.write(buf)) await new Promise((r) => ff.stdin.once('drain', r));
  if (f % opts.fps === 0 || f === total - 1) {
    process.stdout.write(`\r渲染帧 ${f + 1}/${total}`);
  }
}
ff.stdin.end();
await ffDone;
await browser.close();
server.close();
console.log(`\n完成: ${opts.out}  (${duration}s, ${opts.fps}fps, ${((Date.now() - t0) / 1000).toFixed(1)}s 用时)`);
