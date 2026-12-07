// 端到端测试（Playwright，headless Chromium + SwiftShader）：先 node build_game.mjs 生成单文件游戏。
// 用法：OUT=/tmp/shots node test/e2e.mjs   截图写到 OUT（默认系统临时目录）
import { createRequire } from 'node:module';
import { mkdirSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import assert from 'node:assert/strict';
const { chromium, devices } = createRequire(import.meta.url)('playwright');

const here = dirname(fileURLToPath(import.meta.url));
const URL = 'file://' + join(here, '..', '..', 'jiaying-campus-game.html') + '?debug=1';
const OUT = process.env.OUT || join(tmpdir(), 'jiayuan-e2e'); mkdirSync(OUT, { recursive: true });
const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
const results = [];
const check = async (name, fn) => { try { await fn(); results.push(['✓', name]); } catch (e) { results.push(['✗', name + '：' + e.message]); } };

async function open(ctxOpts) {
  const ctx = await browser.newContext(ctxOpts);
  const page = await ctx.newPage();
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
  await page.goto(URL);
  await page.waitForFunction(() => window.__game?.ready, null, { timeout: 120000 });
  return { ctx, page, errors };
}
const S = (page) => page.evaluate(() => window.__game.state());
const hold = async (page, key, ms) => { await page.keyboard.down(key); await page.waitForTimeout(ms); await page.keyboard.up(key); };
const insideBuilding = (page) => page.evaluate(() => {
  const s = window.__game.state(), pip = (x, y, r) => { let c = false; for (let i = 0, j = r.length - 1; i < r.length; j = i++) { const [xi, yi] = r[i], [xj, yj] = r[j]; if ((yi > y) !== (yj > y) && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) c = !c; } return c; };
  const b = window.__game.buildings.find((b) => pip(s.x, s.y, b.rings[0])); return b ? b.name || b.id : null;
});

// ------------------------------------------------------------------ 桌面端
{
  const { ctx, page, errors } = await open({ viewport: { width: 1280, height: 800 }, deviceScaleFactor: 1 });
  await page.screenshot({ path: join(OUT, '01-title.png') });
  await check('桌面：点击开始进入游戏', async () => { await page.click('#start'); await page.waitForTimeout(800); assert.equal((await S(page)).state, 'play'); });

  await check('用 F 键上车', async () => {
    const pos = await page.evaluate(() => { const g = window.__game; const pk = window.GAME_DATA.world.parking[3]; g.teleport(pk[0] + Math.sin(pk[2]) * 2.2, pk[1] - Math.cos(pk[2]) * 2.2, pk[2]); return pk; });
    await page.waitForTimeout(300);
    await page.keyboard.press('KeyF'); await page.waitForTimeout(300);
    const s = await S(page);
    assert.equal(s.mode, 'drive', '没有上车（停车点 ' + pos + '）');
  });

  await check('开车撞楼不穿模', async () => {
    const info = await page.evaluate(() => {
      const g = window.__game, p = g.places['百年纪念大楼'];
      g.teleport(p.door[0], p.door[1], Math.atan2(p.y - p.door[1], p.x - p.door[0])); return p;
    });
    await hold(page, 'KeyW', 3500);
    assert.equal(await insideBuilding(page), null);
    const s = await S(page);
    assert.ok(Math.hypot(s.x - info.door[0], s.y - info.door[1]) > 3, '车没有往前开');
    await page.screenshot({ path: join(OUT, '02-wall.png') });
  });

  await check('开上运动场会加星，然后保安出动', async () => {
    const pitch = await page.evaluate(() => {
      const ps = window.GAME_DATA.world.pitches.map((p) => { const r = p.rings[0]; let a = 0; for (let i = 0; i < r.length; i++) { const [x1, y1] = r[i], [x2, y2] = r[(i + 1) % r.length]; a += x1 * y2 - x2 * y1; } return { p, a: Math.abs(a / 2) }; }).sort((a, b) => b.a - a.a);
      const ok = ps.find(({ p }) => { const r = p.rings[0]; let sx = 0, sy = 0; for (const [x, y] of r) { sx += x; sy += y; } return window.__game.collider.onPitch(sx / r.length, sy / r.length); });
      const r = ok.p.rings[0]; let sx = 0, sy = 0; for (const [x, y] of r) { sx += x; sy += y; }
      window.__game.teleport(sx / r.length, sy / r.length, 0); return [sx / r.length, sy / r.length];
    });
    await page.keyboard.down('KeyW'); await page.keyboard.down('KeyA');
    await page.waitForTimeout(4500);
    await page.keyboard.up('KeyW'); await page.keyboard.up('KeyA');
    let s = await S(page);
    assert.ok(s.stars >= 1, '没有加星（运动场中心 ' + pitch.map((v) => v.toFixed(0)) + '）');
    await page.waitForTimeout(3500);
    s = await S(page);
    assert.ok(s.patrols >= 1, '没有巡逻车');
    await page.screenshot({ path: join(OUT, '03-wanted.png') });
  });

  await check('停车不动会被保安抓住（请去保卫处喝茶）', async () => {
    await page.evaluate(() => window.__game.setStars(1));
    await page.waitForFunction(() => window.__game.state().stars === 0, null, { timeout: 90000, polling: 500 });
    assert.ok((await page.textContent('#banner')).includes('保卫处'), '星级清零但不是被保安拦下');
    const s = await S(page);
    assert.equal(s.patrols, 0);
  });

  await check('任务 1「报到第一天」能按步骤完成', async () => {
    await page.evaluate(() => window.__game.startMission('m1'));
    await page.waitForTimeout(500);
    let s = await S(page); assert.equal(s.mission, 'm1'); assert.equal(s.mode, 'foot');
    await page.evaluate(() => { const t = window.__game.target(); window.__game.teleport(t.x, t.y); });
    await page.waitForTimeout(400);
    s = await S(page); assert.equal(s.step, 1, '步行到中2 没有完成');
    await page.evaluate(() => { const v = window.__game.nearestVehicle(); window.__game.teleport(v.x + 1.8, v.y + 1.8); });
    await page.waitForTimeout(200);
    await page.keyboard.press('KeyF'); await page.waitForTimeout(400);
    s = await S(page); assert.equal(s.step, 2, '上车步骤没有完成');
    await page.evaluate(() => { const t = window.__game.target(); window.__game.teleport(t.x, t.y); });
    await page.waitForTimeout(500);
    s = await S(page); assert.equal(s.mission, null); assert.ok(s.done.includes('m1')); assert.ok(s.money >= 200);
    await page.screenshot({ path: join(OUT, '04-mission-done.png') });
  });

  await check('驾驶视角截图（车贴地、HUD 中文）', async () => {
    await page.waitForTimeout(3000);
    await page.evaluate(() => { const p = window.__game.places['田家炳图书馆'].door; window.__game.teleport(p[0], p[1], 0); });
    await hold(page, 'KeyW', 2500);
    await page.screenshot({ path: join(OUT, '05-drive.png') });
    const s = await S(page);
    assert.ok(s.z > -5 && s.z < 120);
  });

  await check('地图与暂停菜单', async () => {
    await page.keyboard.press('KeyM'); await page.waitForTimeout(300);
    await page.screenshot({ path: join(OUT, '06-map.png') });
    await page.keyboard.press('KeyM');
    await page.keyboard.press('Escape'); await page.waitForTimeout(300);
    assert.equal((await S(page)).state, 'pause');
    assert.ok((await page.textContent('#mlist')).includes('外卖速递'));
    await page.screenshot({ path: join(OUT, '07-pause.png') });
    await page.keyboard.press('Escape');
  });
  await check('桌面：控制台没有错误', async () => assert.deepEqual(errors, []));
  const s = await S(page); console.log('桌面 draw calls', s.calls, '三角面', s.tris);
  await ctx.close();
}

// ------------------------------------------------------------------ 手机端
{
  const { ctx, page, errors } = await open({ ...devices['iPhone 13'] });
  await check('手机：显示触屏控件', async () => {
    await page.tap('#start'); await page.waitForTimeout(800);
    assert.ok(await page.isVisible('#touch .stick'));
    assert.ok(await page.isVisible('#touch [data-act="use"]'));
  });
  await check('手机：拖动摇杆角色会移动', async () => {
    const before = await S(page);
    const box = await page.locator('#touch .stick').boundingBox();
    const cdp = await ctx.newCDPSession(page);
    const cx = box.x + box.width / 2, cy = box.y + box.height / 2;
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x: cx, y: cy }] });
    for (let k = 1; k <= 5; k++) await cdp.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x: cx, y: cy - k * 10 }] });
    await page.waitForTimeout(2000);
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
    const after = await S(page);
    assert.ok(Math.hypot(after.x - before.x, after.y - before.y) > 2, '角色没有移动');
    await page.screenshot({ path: join(OUT, '08-mobile.png') });
  });
  await check('手机：draw call 少于 150', async () => { const s = await S(page); console.log('手机 draw calls', s.calls, '三角面', s.tris); assert.ok(s.calls < 150, 'draw calls ' + s.calls); });
  await check('手机：控制台没有错误', async () => assert.deepEqual(errors, []));
  await ctx.close();
}
await browser.close();
for (const [ok, name] of results) console.log(ok, name);
console.log('截图目录：', OUT);
if (results.some(([ok]) => ok === '✗')) process.exit(1);
