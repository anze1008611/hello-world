"""参数化 L 型安装支架（CadQuery / OpenCascade 内核，与 FreeCAD 同内核）。

坐标：X = 宽度方向，Y = 底板长度方向，Z = 竖直向上。单位 mm。
运行：cadpython l_bracket.py  ->  输出 l_bracket.step / l_bracket.stl
（cadpython 由"开源软件"云端环境的启动脚本安装；本地可 pip install cadquery 后用 python 运行）
改尺寸：只改下面 PARAMS 里的数，重新运行即可。
"""
from pathlib import Path

import cadquery as cq

PARAMS = dict(
    width=30.0,          # 支架宽度 (X)
    base_len=40.0,       # 底板长度 (Y)
    wall_h=40.0,         # 立板高度 (Z)
    t=4.0,               # 板厚
    inner_fillet=3.0,    # 内角圆角
    edge_fillet=0.8,     # 外边倒圆
    hole_d=4.5,          # M4 通孔（中等配合）
    csk_d=9.0,           # M4 沉头直径（适配 ISO 10642 / DIN 7991 沉头螺钉）
    csk_angle=90.0,      # 沉头角度
    hole_dx=8.0,         # 孔距中心线的横向偏移（两孔间距 = 2*hole_dx = 16）
    base_hole_y=30.0,    # 底板孔位置（距立板外侧）
    wall_hole_z=29.0,    # 立板孔高度（距底板底面）
    gusset=True,         # 中间加强筋
    gusset_t=3.0,        # 加强筋厚度
    gusset_size=17.0,    # 加强筋直角边长
)


def build(p=PARAMS):
    w, L, H, t = p["width"], p["base_len"], p["wall_h"], p["t"]

    # L 形截面在 YZ 平面拉伸成宽度 w
    profile = (
        cq.Workplane("YZ")
        .polyline([(0, 0), (L, 0), (L, t), (t, t), (t, H), (0, H)])
        .close()
        .extrude(w / 2, both=True)
    )
    # 内角圆角：选在 y=t, z=t 处那条平行于 X 的边
    body = profile.edges("|X").edges(
        cq.selectors.NearestToPointSelector((0, t, t))
    ).fillet(p["inner_fillet"])

    # 外露边倒圆
    if p["edge_fillet"] > 0:
        body = body.edges("|Z or |Y").fillet(p["edge_fillet"])

    # 加强筋（三角形，位于 X=0 中心）
    if p["gusset"]:
        g = p["gusset_size"]
        rib = (
            cq.Workplane("YZ")
            .polyline([(t, t), (t + g, t), (t, t + g)])
            .close()
            .extrude(p["gusset_t"] / 2, both=True)
        )
        body = body.union(rib)

    pts = [(-p["hole_dx"], 0), (p["hole_dx"], 0)]
    # 底板沉头孔（从顶面向下）
    body = (
        body.faces(">Z[-2]")  # 底板上表面（z = t）
        .workplane(origin=(0, p["base_hole_y"], t))
        .pushPoints(pts)
        .cskHole(p["hole_d"], p["csk_d"], p["csk_angle"])
    )
    # 立板沉头孔（从内侧 +Y 面向墙面方向）
    body = (
        body.faces(">Y[-2]")  # 立板内表面（y = t）
        .workplane(origin=(0, t, p["wall_hole_z"]))
        .pushPoints(pts)
        .cskHole(p["hole_d"], p["csk_d"], p["csk_angle"])
    )
    return body


if __name__ == "__main__":
    out = Path(__file__).parent
    part = build()
    cq.exporters.export(part, str(out / "l_bracket.step"))
    cq.exporters.export(part, str(out / "l_bracket.stl"), tolerance=0.02, angularTolerance=0.1)
    s = part.val()
    bb = s.BoundingBox()
    print(f"valid={s.isValid()}  volume={s.Volume():.1f} mm^3  "
          f"bbox={bb.xlen:.1f} x {bb.ylen:.1f} x {bb.zlen:.1f} mm  "
          f"mass(Al 2.7g/cm3)={s.Volume()*2.7e-3:.1f} g")
