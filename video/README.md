# 视频制作流程：GSAP + Playwright + FFmpeg

用 HTML 写画面，GSAP 控制时间轴，Playwright 逐帧截图，FFmpeg 编码成 MP4。

## 快速开始

```bash
npm install
npm run render          # 输出 out/title.mp4（1920×1080, 30fps, 8 秒）
```

## 自定义文字 / 参数

```bash
node render.mjs scenes/title.html out/my.mp4 \
  --param title=我的频道 --param subtitle=每周一更 --param tag=@me
```

其他选项：`--fps 60`、`--width 1080 --height 1920`（竖屏需同时调整场景 CSS）、`--audio bgm.mp3`（配乐，按视频长度截断）。

## 预览

直接在浏览器打开 `scenes/title.html` 会自动播放动画（不带 `?render=1` 时）。

## 写一个新场景

在 `scenes/` 下新建 HTML，只需满足两条约定：

- `window.__duration`：视频时长（秒）
- `window.__seek(t)`：把画面跳到第 t 秒（GSAP 用 `paused: true` 的 timeline 加 `tl.seek(t)` 即可）

渲染器按帧调用 `__seek`，所以输出是逐帧确定的，不会掉帧。
