# L 型安装角码 · 产品资料包（用开源工具替代 Adobe 的演示）

全部由脚本从 3D 模型 `cad/l_bracket/l_bracket.stl` 自动生成。零件参数改了以后，运行 `bash build_all.sh` 就能重新生成整套资料。

| 对应 Adobe | 脚本 | 产出（`out/`） |
|---|---|---|
| Photoshop / Lightroom | `render_kit.py`（Blender 渲染）+ `make_images.py` | `images/`：透明背景抠图、800 白底主图、1200 渐变背景图、水印图、缩略图、三视角拼图 |
| Illustrator | `make_drawing.py` | `drawing.svg`：带尺寸标注的矢量示意图 |
| InDesign | `make_spec.py` | `spec_sheet.pdf`：A4 产品规格书 |
| Premiere / After Effects | `make_video.py` | `turntable_promo.mp4`：720p 旋转展示短片（片头、卖点字幕、片尾，无声） |
| Acrobat | `make_pdf_pack.py` | `product_pack.pdf`（合并、书签、页码、水印）、`product_pack_small.pdf`（压缩版）、`spec_page1_only.pdf`（拆页）、`product_pack_text.txt`（全文）、`spec_table.csv`（参数表，可用 Excel 打开） |

注意：
- 规格书里的"建议材料、表面处理"是示例值，型号 LB-3040-M4 也是演示用的编号。
- `drawing.svg` 是示意图，不是正式工程图；加工以 STEP 模型为准。
