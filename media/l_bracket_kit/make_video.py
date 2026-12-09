"""产品旋转展示短片（相当于 Premiere/AE 的剪辑 + 字幕 + 转场）：
片头标题 -> 旋转展示两圈（分段卖点字幕）-> 片尾，逐帧合成后用 ffmpeg 编码 H.264 MP4。
运行：/opt/mediaenv/bin/python make_video.py <旋转帧目录>
"""
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
FRAMES = Path(sys.argv[1] if len(sys.argv) > 1 else HERE / "frames")
OUT = HERE / "out" / "turntable_promo.mp4"
W, H, FPS = 1280, 720, 24
BLUE, INK, GREY = (47, 109, 181), (29, 39, 51), (91, 104, 120)


def font(size, bold=False):
    f = "/usr/share/fonts/opentype/noto/NotoSansCJK-" + ("Bold" if bold else "Regular") + ".ttc"
    return ImageFont.truetype(f, size, index=2)


def gradient():
    g = Image.new("RGBA", (1, H))
    for y in range(H):
        k = y / (H - 1)
        g.putpixel((0, y), (round(248 - 36 * k), round(250 - 30 * k), round(253 - 22 * k), 255))
    return g.resize((W, H))


BG = gradient()
spin = sorted(FRAMES.glob("f_*.png"))
assert spin, f"no frames in {FRAMES}"
spin = [Image.open(p).convert("RGBA") for p in spin]


def ease(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def title_card(alpha, sub_alpha):
    im = BG.copy()
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    a = int(255 * alpha)
    d.text((W / 2, H / 2 - 30), "L 型安装角码", font=font(76, True), fill=INK + (a,), anchor="mm")
    sa = int(255 * sub_alpha)
    d.rectangle((W / 2 - 60, H / 2 + 30, W / 2 + 60, H / 2 + 34), fill=BLUE + (sa,))
    d.text((W / 2, H / 2 + 75), "LB-3040-M4 · 铝合金 6061 · 沉头安装", font=font(28), fill=GREY + (sa,), anchor="mm")
    im.alpha_composite(layer)
    return im


def caption(im, text, alpha, slide):
    """左下角卖点字幕条，带淡入 + 轻微上滑。"""
    if alpha <= 0:
        return im
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    f = font(34, True)
    tw = d.textlength(text, font=f)
    x, y = 70, H - 120 + int(18 * (1 - slide))
    d.rectangle((x, y, x + 6, y + 56), fill=BLUE + (int(255 * alpha),))
    d.rounded_rectangle((x + 14, y, x + 14 + tw + 44, y + 56), radius=8, fill=(255, 255, 255, int(215 * alpha)))
    d.text((x + 36, y + 28), text, font=f, fill=INK + (int(255 * alpha),), anchor="lm")
    im.alpha_composite(layer)
    return im


CAPTIONS = [  # (开始秒, 结束秒, 文字) —— 相对旋转段
    (0.3, 2.9, "4 × M4 沉头孔，螺钉头与板面齐平"),
    (3.1, 5.4, "中置三角加强筋，直角更稳"),
    (5.6, 7.8, "铝合金 6061 · 单件 24.6 g"),
]
T_TITLE, T_SPIN, T_END = 2.0, 2 * len(spin) / FPS, 2.2

proc = subprocess.Popen(
    ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
     "-i", "-", "-c:v", "libx264", "-preset", "slow", "-crf", "20", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
     str(OUT)], stdin=subprocess.PIPE)
n = 0


def emit(im):
    global n
    proc.stdin.write(im.convert("RGB").tobytes())
    n += 1


# 片头：标题淡入，最后 0.4 s 交叉淡入到第一帧产品
for i in range(int(T_TITLE * FPS)):
    t = i / FPS
    card = title_card(ease(t / 0.7), ease((t - 0.4) / 0.7))
    if t > T_TITLE - 0.4:
        prod = BG.copy()
        prod.alpha_composite(spin[0])
        card = Image.blend(card, prod, ease((t - (T_TITLE - 0.4)) / 0.4))
    emit(card)

# 旋转两圈 + 字幕
for i in range(int(T_SPIN * FPS)):
    t = i / FPS
    im = BG.copy()
    im.alpha_composite(spin[i % len(spin)])
    for a, b, txt in CAPTIONS:
        if a <= t <= b:
            alpha = min(ease((t - a) / 0.35), ease((b - t) / 0.35))
            im = caption(im, txt, alpha, ease((t - a) / 0.35))
    emit(im)

# 片尾：产品淡出，文字淡入
last = BG.copy()
last.alpha_composite(spin[0])
for i in range(int(T_END * FPS)):
    t = i / FPS
    end = BG.copy()
    d = ImageDraw.Draw(end)
    d.text((W / 2, H / 2 - 20), "支持按需定制尺寸", font=font(52, True), fill=INK, anchor="mm")
    d.text((W / 2, H / 2 + 45), "提供 STEP / STL 模型文件", font=font(28), fill=GREY, anchor="mm")
    frame = Image.blend(last, end, ease(t / 0.6))
    if t > T_END - 0.5:  # 最后淡出到背景
        frame = Image.blend(frame, BG, ease((t - (T_END - 0.5)) / 0.5))
    emit(frame)

proc.stdin.close()
proc.wait()
print(f"{n} frames, {n / FPS:.1f} s ->", OUT)
