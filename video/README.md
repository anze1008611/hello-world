# 视频制作流程：GSAP + Playwright + FFmpeg

用 HTML 写画面，GSAP 控制时间轴，Playwright 逐帧截图，FFmpeg 编码成 MP4。

用这套流程做的毕业论文开题汇报（视频、旁白版、阳明公园三维模型、交互式 PPT）见 [`thesis/`](thesis/README.md)。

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

## 数据动画

`scenes/bars.html` 是横向柱状图动画：柱子依次生长、数值滚动、右上角合计。数据在 `scenes/data.js`，改 `items` 即可，柱子会自动排序、刻度自动缩放。`sample: true` 时画面会标注“示例数据”，换成真实数据后改为 `false`。

## 拼成完整视频

`storyboard.json` 是分镜表，按顺序列出要渲染的场景和参数（同一个场景可以用不同参数重复使用，比如片头和片尾）：

```bash
npm run build           # 依次渲染每段到 out/parts/，再拼接成 out/full.mp4
```

各段编码参数一致，拼接时不重新编码。要加配乐，把 `storyboard.json` 里的 `"audio"` 设为音频文件路径。
