"""图片批处理（相当于 Photoshop 动作 + 批量导出）：
透明背景渲染图 -> 自动裁边 -> 电商白底主图 / 渐变背景图 / 缩略图 / 水印图 / 拼图。
运行：/opt/mediaenv/bin/python make_images.py
"""
import os
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
SRC = Path(os.environ.get("SRC", HERE / "renders"))
DST = HERE / "out" / "images"
DST.mkdir(parents=True, exist_ok=True)
FONT = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
FONT_R = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
VIEWS = {"hero": "主视角", "front": "正面", "top": "俯视"}


def font(size, bold=False):
    return ImageFont.truetype(FONT if bold else FONT_R, size, index=2)  # index 2 = 简体中文 SC


def trim(im, pad=0.16):
    """按零件本体（不透明像素）裁切，四周留 pad 比例给阴影；阴影柔化并在边缘渐隐，避免出现矩形硬边。"""
    a = im.getchannel("A")
    body = a.point(lambda v: 255 if v > 230 else 0)
    x0, y0, x1, y1 = body.getbbox()
    p = int(max(x1 - x0, y1 - y0) * pad)
    box = (max(0, x0 - p), max(0, y0 - p), min(im.width, x1 + p), min(im.height, y1 + p))
    im = im.crop(box)
    a, body = im.getchannel("A"), body.crop(box)
    soft = a.filter(ImageFilter.GaussianBlur(4))  # 阴影去颗粒
    a = Image.composite(a, soft, body.filter(ImageFilter.MaxFilter(3)))
    # 边缘渐隐：离画布边越近阴影越淡
    w, h = im.size
    ramp = max(1, p)
    fade = Image.new("L", (w, h))
    fade.putdata([min(255, int(255 * min(x, y, w - 1 - x, h - 1 - y) / ramp))
                  for y in range(h) for x in range(w)])
    a = ImageChops.multiply(a, fade)
    im.putalpha(a)
    return im


def place(fg, size, bg, fill=0.82):
    """把产品等比放进 size×size 画布中央，占 fill 比例。"""
    canvas = bg.copy() if isinstance(bg, Image.Image) else Image.new("RGBA", (size, size), bg)
    s = fill * size / max(fg.size)
    fg = fg.resize((round(fg.width * s), round(fg.height * s)), Image.LANCZOS)
    canvas.alpha_composite(fg, ((size - fg.width) // 2, (size - fg.height) // 2))
    return canvas


def gradient(size, top=(250, 252, 255), bottom=(214, 222, 232)):
    g = Image.new("RGBA", (1, size))
    for y in range(size):
        k = y / (size - 1)
        g.putpixel((0, y), tuple(round(top[i] + (bottom[i] - top[i]) * k) for i in range(3)) + (255,))
    return g.resize((size, size))


def watermark(im, text="样品图 · 仅供参考", alpha=34):
    layer = Image.new("RGBA", (im.width * 2, im.height * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    f = font(max(24, im.width // 26))
    step_x, step_y = im.width // 2.4, im.height // 5
    y, row = 0, 0
    while y < layer.height:
        x = -step_x / 2 if row % 2 else 0
        while x < layer.width:
            d.text((x, y), text, font=f, fill=(40, 60, 90, alpha))
            x += step_x
        y += step_y
        row += 1
    layer = layer.rotate(28, resample=Image.BICUBIC)
    l, t = (layer.width - im.width) // 2, (layer.height - im.height) // 2
    out = im.copy()
    out.alpha_composite(layer.crop((l, t, l + im.width, t + im.height)))
    return out


def badge(im, text):
    d = ImageDraw.Draw(im)
    f = font(im.width // 30, bold=True)
    w = d.textlength(text, font=f)
    m = im.width // 32
    h = f.size * 1.9
    d.rounded_rectangle((m, m, m + w + f.size * 1.4, m + h), radius=h / 2, fill=(47, 109, 181, 235))
    d.text((m + f.size * 0.7, m + h / 2), text, font=f, fill="white", anchor="lm")
    return im


made = []
cut = {k: trim(Image.open(SRC / f"{k}.png").convert("RGBA")) for k in VIEWS}
for k, fg in cut.items():
    fg.save(DST / f"{k}_cutout.png")  # 透明背景抠图
    white = place(fg, 800, (255, 255, 255, 255))
    if k == "hero":
        badge(white, "M4 沉头 · 铝合金 6061")
    white.convert("RGB").save(DST / f"{k}_main_800.jpg", quality=92)  # 电商白底主图
    grad = place(fg, 1200, gradient(1200), fill=0.78)
    grad.convert("RGB").save(DST / f"{k}_1200.jpg", quality=92)
    watermark(grad).convert("RGB").save(DST / f"{k}_1200_watermark.jpg", quality=90)
    place(fg, 240, (255, 255, 255, 255), 0.88).convert("RGB").save(DST / f"{k}_thumb.webp", quality=85)
    made += [f"{k}_cutout.png", f"{k}_main_800.jpg", f"{k}_1200.jpg", f"{k}_1200_watermark.jpg", f"{k}_thumb.webp"]

# 三视角拼图（带标题）
cell, head, gap = 600, 90, 24
sheet = Image.new("RGBA", (3 * cell + 4 * gap, cell + head + 70), (255, 255, 255, 255))
d = ImageDraw.Draw(sheet)
d.text((gap, 30), "L 型安装角码 LB-3040-M4", font=font(40, True), fill=(29, 39, 51))
for i, (k, name) in enumerate(VIEWS.items()):
    x = gap + i * (cell + gap)
    tile = place(cut[k], cell, gradient(cell), 0.8)
    sheet.alpha_composite(tile, (x, head))
    d.text((x + cell / 2, head + cell + 34), name, font=font(28), fill=(91, 104, 120), anchor="mm")
sheet.convert("RGB").save(DST / "contact_sheet.jpg", quality=92)
made.append("contact_sheet.jpg")
print(f"{len(made)} files ->", DST)
