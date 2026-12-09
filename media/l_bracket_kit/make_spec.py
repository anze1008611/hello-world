"""排版 A4 产品规格书（相当于 InDesign 的工作）：HTML/CSS 排版 -> Chromium 打印成 PDF。
数据直接取自零件模型，改零件参数后重新运行即可同步。
运行：cadpython make_spec.py
"""
import subprocess
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "cad" / "l_bracket"))
from l_bracket import PARAMS as P, build  # noqa: E402

solid = build().val()
vol = solid.Volume()
mass_al = vol * 2.70e-3
mass_steel = vol * 7.85e-3
model = f"LB-{P['width']:g}{P['base_len']:g}-M{round(P['hole_d'] - 0.5)}"

rows = [
    ("外形尺寸（宽×长×高）", f"{P['width']:g} × {P['base_len']:g} × {P['wall_h']:g} mm"),
    ("板厚", f"{P['t']:g} mm"),
    ("安装孔", f"4 × Φ{P['hole_d']:g} 通孔，{P['csk_angle']:g}° 沉头 Φ{P['csk_d']:g}"),
    ("适配螺钉", f"M{round(P['hole_d'] - 0.5)} 内六角沉头螺钉（ISO 10642）"),
    ("孔间距", f"{2 * P['hole_dx']:g} mm"),
    ("底板孔位 / 立板孔位", f"{P['base_hole_y']:g} mm / {P['wall_hole_z']:g} mm"),
    ("内角圆角 / 外边倒圆", f"R{P['inner_fillet']:g} / R{P['edge_fillet']:g}"),
    ("加强筋", f"中置三角筋，厚 {P['gusset_t']:g} mm，边长 {P['gusset_size']:g} mm"),
    ("体积", f"{vol:,.0f} mm³"),
    ("重量（铝 6061 / 钢）", f"{mass_al:.1f} g / {mass_steel:.1f} g"),
    ("建议材料", "铝合金 6061-T6"),
    ("建议表面处理", "本色阳极氧化"),
    ("交付文件", "STEP（加工）、STL（3D 打印）"),
]
table = "\n".join(f"<tr><th>{k}</th><td>{v}</td></tr>" for k, v in rows)
drawing_svg = (HERE / "out" / "drawing.svg").read_text(encoding="utf-8")

html = f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><title>{model} 产品规格书</title>
<style>
@page {{ size: A4; margin: 0; }}
* {{ box-sizing: border-box; }}
body {{ margin: 0; font-family: "Noto Sans CJK SC", sans-serif; color: #1d2733; }}
.page {{ width: 210mm; height: 297mm; padding: 14mm 15mm 12mm; position: relative; }}
header {{ display: flex; justify-content: space-between; align-items: flex-end;
          border-bottom: 2.5px solid #2f6db5; padding-bottom: 4mm; }}
h1 {{ font-size: 21pt; margin: 0; letter-spacing: 1px; }}
.sub {{ font-size: 10pt; color: #5b6878; margin-top: 1.5mm; }}
.model {{ text-align: right; font-size: 9pt; color: #5b6878; }}
.model b {{ display: block; font-size: 15pt; color: #2f6db5; letter-spacing: 1px; }}
.hero {{ display: grid; grid-template-columns: 1.15fr 1fr; gap: 6mm; margin-top: 6mm; }}
.photo {{ background: radial-gradient(circle at 50% 40%, #ffffff 0%, #e8edf3 75%); border-radius: 3mm;
          height: 64mm; display: flex; align-items: center; justify-content: center; overflow: hidden; }}
.photo img {{ max-height: 92%; max-width: 92%; }}
.feat h2, section h2 {{ font-size: 11.5pt; margin: 0 0 2.5mm; color: #2f6db5; }}
.feat ul {{ margin: 0; padding-left: 4.5mm; font-size: 9.6pt; line-height: 1.75; }}
.kpi {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 2.5mm; margin-top: 4mm; }}
.kpi div {{ background: #f1f5f9; border-radius: 2mm; padding: 2.5mm; text-align: center; font-size: 8pt; color: #5b6878; }}
.kpi b {{ display: block; font-size: 13pt; color: #1d2733; }}
section {{ margin-top: 4.5mm; }}
.drawing svg {{ display: block; margin: 0 auto; width: auto; height: 57mm; border: 1px solid #dde3ea; border-radius: 2mm; }}
table {{ width: 100%; border-collapse: collapse; font-size: 8.3pt; }}
th, td {{ padding: 0.95mm 2.2mm; border-bottom: 1px solid #e3e8ee; text-align: left; }}
th {{ width: 42%; color: #5b6878; font-weight: normal; background: #f7f9fb; }}
.views {{ display: grid; grid-template-columns: 1fr 1fr; gap: 3mm; }}
.views {{ grid-template-columns: 1fr !important; }} .views img {{ width: 100%; height: 34mm; object-fit: contain; background: #f1f5f9; border-radius: 2mm; padding: 2mm; }}
footer {{ position: absolute; left: 15mm; right: 15mm; bottom: 9mm; font-size: 7.8pt; color: #8a95a3;
          display: flex; justify-content: space-between; border-top: 1px solid #e3e8ee; padding-top: 2mm; }}
</style></head><body>
<div class="page">
  <header>
    <div><h1>L 型安装角码</h1><div class="sub">铝合金 · 沉头安装 · 带加强筋</div></div>
    <div class="model">型号<b>{model}</b></div>
  </header>
  <div class="hero">
    <div class="photo"><img src="images/hero_cutout.png"></div>
    <div class="feat">
      <h2>产品特点</h2>
      <ul>
        <li>4 个 {P['csk_angle']:g}° 沉头孔，螺钉头与板面齐平</li>
        <li>中置三角加强筋，提高直角刚度</li>
        <li>内角 R{P['inner_fillet']:g} 圆角，减少应力集中</li>
        <li>外边全部倒圆，无锐边</li>
        <li>参数化设计，可按需改尺寸、孔径与孔位</li>
      </ul>
      <div class="kpi">
        <div><b>{P['width']:g}×{P['base_len']:g}×{P['wall_h']:g}</b>外形 mm</div>
        <div><b>M{round(P['hole_d'] - 0.5)}</b>适配螺钉</div>
        <div><b>{mass_al:.1f} g</b>铝合金重量</div>
      </div>
    </div>
  </div>
  <section class="drawing"><h2>尺寸示意</h2>{drawing_svg}</section>
  <section class="views-tbl" style="display:grid;grid-template-columns:1.25fr 1fr;gap:6mm;">
    <div><h2>技术参数</h2><table>{table}</table></div>
    <div><h2>其他视角</h2><div class="views">
      <img src="images/front_cutout.png"><img src="images/top_cutout.png"></div></div>
  </section>
  <footer><span>演示资料 · 由脚本根据 3D 模型自动生成</span><span>{date.today():%Y-%m-%d}</span></footer>
</div></body></html>"""

out_html = HERE / "out" / "spec.html"
out_html.write_text(html, encoding="utf-8")
pdf = HERE / "out" / "spec_sheet.pdf"
js = f"""const {{chromium}}=require('playwright');(async()=>{{const b=await chromium.launch();const p=await b.newPage();
await p.goto('file://{out_html}');await p.waitForLoadState('networkidle');
await p.pdf({{path:'{pdf}',format:'A4',printBackground:true,preferCSSPageSize:true}});
await p.setViewportSize({{width:794,height:1123}});await p.screenshot({{path:'{HERE / "out" / "spec_preview.png"}',fullPage:false}});
await b.close()}})()"""
subprocess.run(["node", "-e", js], check=True)
print("wrote", pdf)
