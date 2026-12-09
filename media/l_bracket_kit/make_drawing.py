"""生成带尺寸标注的零件示意图（矢量 SVG，相当于 Illustrator 的工作）。
尺寸取自 cad/l_bracket/l_bracket.py 的 PARAMS，改了零件参数后重新运行即可同步。
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "cad" / "l_bracket"))
from l_bracket import PARAMS as P  # noqa: E402

S = 5.0  # 1 mm = 5 px
INK, DIM, HID, CEN = "#1d2733", "#2f6db5", "#8a95a3", "#c0392b"
FONT = "Noto Sans CJK SC, sans-serif"

w, L, H, t = P["width"], P["base_len"], P["wall_h"], P["t"]
g, gt, r_in = P["gusset_size"], P["gusset_t"], P["inner_fillet"]
hd, cd, dx = P["hole_d"], P["csk_d"], P["hole_dx"]
by, wz = P["base_hole_y"], P["wall_hole_z"]

out = []


def line(x1, y1, x2, y2, c=INK, sw=1.6, dash=None):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    out.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{c}" stroke-width="{sw}"{d}/>')


def text(x, y, s, size=13, c=DIM, anchor="middle", rot=0):
    tr = f' transform="rotate({rot} {x:.1f} {y:.1f})"' if rot else ""
    out.append(f'<text x="{x:.1f}" y="{y:.1f}" font-family="{FONT}" font-size="{size}" fill="{c}" '
               f'text-anchor="{anchor}"{tr}>{s}</text>')


def arrow(x, y, ang):
    import math
    a = math.radians(ang)
    p = [(x, y)]
    for da in (155, -155):
        b = a + math.radians(da)
        p.append((x + 9 * math.cos(b), y + 9 * math.sin(b)))
    out.append('<polygon points="' + " ".join(f"{px:.1f},{py:.1f}" for px, py in p) + f'" fill="{DIM}"/>')


def hdim(x1, x2, y, ref_y, label):
    """水平尺寸：在 y 高度标 x1..x2，延伸线连到 ref_y。"""
    for x in (x1, x2):
        line(x, ref_y, x, y + (6 if y > ref_y else -6), DIM, 0.8)
    line(x1, y, x2, y, DIM, 1)
    arrow(x1, y, 180)
    arrow(x2, y, 0)
    text((x1 + x2) / 2, y - 5, label)


def vdim(y1, y2, x, ref_x, label):
    for y in (y1, y2):
        line(ref_x, y, x + (6 if x > ref_x else -6), y, DIM, 0.8)
    line(x, y1, x, y2, DIM, 1)
    arrow(x, y1, -90)
    arrow(x, y2, 90)
    text(x - 6, (y1 + y2) / 2, label, rot=-90)


# ---------------- 侧视图（YZ 截面） ----------------
ox, oy = 90, 300  # 原点：立板外侧 / 底面
X = lambda y_mm: ox + y_mm * S  # noqa: E731
Y = lambda z_mm: oy - z_mm * S  # noqa: E731
path = (f"M{X(0)},{Y(0)} L{X(L)},{Y(0)} L{X(L)},{Y(t)} L{X(t + r_in)},{Y(t)} "
        f"A{r_in * S},{r_in * S} 0 0 0 {X(t)},{Y(t + r_in)} L{X(t)},{Y(H)} L{X(0)},{Y(H)} Z")
out.append(f'<path d="{path}" fill="#e9eef4" stroke="{INK}" stroke-width="1.8"/>')
out.append(f'<polygon points="{X(t)},{Y(t)} {X(t + g)},{Y(t)} {X(t)},{Y(t + g)}" fill="#dfe6ee" stroke="{INK}" stroke-width="1.2"/>')
# 孔（虚线）
for (a, b) in [(by - hd / 2, by + hd / 2)]:
    for v in (a, b):
        line(X(v), Y(0), X(v), Y(t), HID, 1, "4 3")
line(X(by), Y(-3), X(by), Y(t + 3), CEN, 0.8, "10 3 2 3")
for v in (wz - hd / 2, wz + hd / 2):
    line(X(0), Y(v), X(t), Y(v), HID, 1, "4 3")
line(X(-3), Y(wz), X(t + 3), Y(wz), CEN, 0.8, "10 3 2 3")
# 尺寸
hdim(X(0), X(L), Y(0) + 34, Y(0), f"{L:g}")
hdim(X(0), X(by), Y(0) + 62, Y(0), f"{by:g}")
vdim(Y(H), Y(0), X(0) - 34, X(0), f"{H:g}")
vdim(Y(wz), Y(0), X(0) - 62, X(0), f"{wz:g}")
vdim(Y(t), Y(0), X(L) + 30, X(L), f"{t:g}")
# 加强筋引线标注
gx, gy = X(t + g * 0.5), Y(t + g * 0.5)
line(gx, gy, gx + 40, gy - 40, INK, 0.8)
line(gx + 40, gy - 40, gx + 100, gy - 40, INK, 0.8)
text(gx + 44, gy - 45, f"加强筋 厚 {gt:g}", 12, INK, "start")
text(X(L / 2), Y(H) - 30, "侧视图", 15, INK)

# ---------------- 俯视图（XY） ----------------
ox2, oy2 = 470, 300  # 原点：立板外侧，宽度中心在 ox2
X2 = lambda x_mm: ox2 + (x_mm + w / 2) * S  # noqa: E731
Y2 = lambda y_mm: oy2 - y_mm * S  # noqa: E731
out.append(f'<rect x="{X2(-w / 2)}" y="{Y2(L)}" width="{w * S}" height="{L * S}" fill="#e9eef4" stroke="{INK}" stroke-width="1.8"/>')
line(X2(-w / 2), Y2(t), X2(w / 2), Y2(t), INK, 1.2)
out.append(f'<rect x="{X2(-gt / 2)}" y="{Y2(t + g)}" width="{gt * S}" height="{g * S}" fill="#dfe6ee" stroke="{INK}" stroke-width="1.2"/>')
for sx in (-dx, dx):
    cx, cy = X2(sx), Y2(by)
    out.append(f'<circle cx="{cx}" cy="{cy}" r="{cd / 2 * S}" fill="none" stroke="{INK}" stroke-width="1.3"/>')
    out.append(f'<circle cx="{cx}" cy="{cy}" r="{hd / 2 * S}" fill="#fff" stroke="{INK}" stroke-width="1.3"/>')
    line(cx - 30, cy, cx + 30, cy, CEN, 0.8, "10 3 2 3")
    line(cx, cy - 30, cx, cy + 30, CEN, 0.8, "10 3 2 3")
hdim(X2(-w / 2), X2(w / 2), Y2(0) + 34, Y2(0), f"{w:g}")
hdim(X2(-dx), X2(dx), Y2(L) - 34, Y2(by) - cd / 2 * S, f"{2 * dx:g}")
# 孔引线标注（从右孔沉头边缘引出到零件右侧）
import math
lx, ly = X2(dx) + cd / 2 * S * math.cos(math.radians(40)), Y2(by) + cd / 2 * S * math.sin(math.radians(40))
tx = X2(w / 2) + 18
line(lx, ly, tx, ly + 34, INK, 0.8)
line(tx, ly + 34, tx + 120, ly + 34, INK, 0.8)
text(tx + 2, ly + 29, f"4×Φ{hd:g} 通孔", 12, INK, "start")
text(tx + 2, ly + 50, f"沉头 Φ{cd:g}×{P['csk_angle']:g}°", 12, INK, "start")
text(X2(0), Y2(L) - 62, "俯视图", 15, INK)

text(30, 392, "单位：mm　　示意图，非正式工程图；加工以 STEP 模型为准", 12, HID, "start")
svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 400" width="760" height="400">'
       f'<rect width="760" height="400" fill="#fff"/>' + "".join(out) + "</svg>")
dst = Path(__file__).parent / "out" / "drawing.svg"
dst.parent.mkdir(exist_ok=True)
dst.write_text(svg, encoding="utf-8")
print("wrote", dst)
