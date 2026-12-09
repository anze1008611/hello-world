"""PDF 处理（相当于 Acrobat）：合并 -> 书签 -> 页码 -> 水印 -> 元数据 -> 压缩 -> 拆页 -> 提取文字和表格。
运行：/opt/mediaenv/bin/python make_pdf_pack.py
"""
import csv
import subprocess
from pathlib import Path

import pymupdf

HERE = Path(__file__).resolve().parent
OUT = HERE / "out"
IMG = OUT / "images"
A4 = pymupdf.paper_rect("a4")
# 中文字体：从 Noto CJK 字体集（.ttc）里取出简体中文那一个字面另存为 .otf 再嵌入。
# 不用 PyMuPDF 内置的 "china-s"，因为它把英文、数字和标点都排成全角宽度。
FONT_FILE = HERE / ".cache" / "NotoSansSC-subset.otf"
if not FONT_FILE.exists() or FONT_FILE.stat().st_mtime < Path(__file__).stat().st_mtime:
    from fontTools import subset
    from fontTools.ttLib import TTCollection
    FONT_FILE.parent.mkdir(exist_ok=True)
    full_sc = FONT_FILE.with_name("NotoSansSC-Regular.otf")
    if not full_sc.exists():
        TTCollection("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc").fonts[2].save(full_sc)  # 2 = SC
    # 子集化：只保留本脚本里出现的字符（页面上的文字都写在本脚本里），字体从 16 MB 降到几十 KB
    chars = set(Path(__file__).read_text(encoding="utf-8")) | set("0123456789/ ")
    opts = subset.Options()
    opts.retain_gids = True  # Noto CJK 是 CID 字体，不保留字形编号会导致 PDF 里字形错乱
    font = subset.load_font(str(full_sc), opts)
    sub = subset.Subsetter(opts)
    sub.populate(text="".join(chars))
    sub.subset(font)
    subset.save_font(font, str(FONT_FILE), opts)
CJK = "notosc"


def font_page(page):
    page.insert_font(fontname=CJK, fontfile=str(FONT_FILE))


def image_page(doc, title, images, captions):
    """新建一页 A4，标题 + 若干张图纵向排布。"""
    page = doc.new_page(width=A4.width, height=A4.height)
    font_page(page)
    page.insert_text((42, 62), title, fontname=CJK, fontsize=18, color=(0.11, 0.15, 0.2))
    page.draw_line((42, 74), (A4.width - 42, 74), color=(0.18, 0.43, 0.71), width=1.5)
    top, gap = 90, 14
    if not images:
        return page
    h_each = (A4.height - top - 60 - gap * (len(images) - 1)) / len(images)
    for i, (img, cap) in enumerate(zip(images, captions)):
        y = top + i * (h_each + gap)
        r = pymupdf.Rect(42, y, A4.width - 42, y + h_each - 18)
        page.insert_image(r, filename=str(img), keep_proportion=True)
        page.insert_text((42, y + h_each - 4), cap, fontname=CJK, fontsize=9, color=(0.4, 0.45, 0.5))
    return page


# 1) 合并：规格书 + 两页图片
pack = pymupdf.open()
pack.insert_pdf(pymupdf.open(OUT / "spec_sheet.pdf"))
image_page(pack, "产品图片 - 三视角", [IMG / "contact_sheet.jpg", IMG / "hero_1200.jpg"],
           ["三视角拼图", "主视角 1200x1200 px, 可直接用于网页和电商"])
image_page(pack, "尺寸示意 (矢量图, 放大不失真)", [], [])
# 第 3 页放矢量示意图：SVG 转成 PDF 后作为矢量嵌入（放大不糊）
svg = pymupdf.open(OUT / "drawing.svg")
svg_pdf = pymupdf.open("pdf", svg.convert_to_pdf())
pack[2].show_pdf_page(pymupdf.Rect(42, 100, A4.width - 42, 100 + (A4.width - 84) * 400 / 760), svg_pdf, 0)

# 2) 书签
pack.set_toc([[1, "产品规格书", 1], [1, "产品图片", 2], [1, "尺寸示意 (矢量)", 3]])

# 3) 页码 + 4) 斜向水印
n = len(pack)
for i, page in enumerate(pack):
    font_page(page)
    page.insert_text((A4.width / 2 - 14, A4.height - 22), f"{i + 1} / {n}", fontname="helv", fontsize=8,
                     color=(0.55, 0.58, 0.64))
    c = pymupdf.Point(A4.width / 2, A4.height / 2)
    page.insert_text(pymupdf.Point(c.x - 150, c.y), "演示资料  仅供参考", fontname=CJK, fontsize=38,
                     color=(0.18, 0.43, 0.71), fill_opacity=0.08, stroke_opacity=0.08,
                     morph=(c, pymupdf.Matrix(30)))

# 5) 元数据
pack.set_metadata({"title": "L 型安装角码 LB-3040-M4 产品资料包", "subject": "产品规格书 / 图片 / 尺寸示意",
                   "keywords": "L型角码, M4, 铝合金", "creator": "make_pdf_pack.py"})
full = OUT / "product_pack.pdf"
pack.save(full, garbage=4, deflate=True)

# 6) 压缩：图片降到 150 dpi（Ghostscript /ebook）
small = OUT / "product_pack_small.pdf"
subprocess.run(["gs", "-q", "-dNOPAUSE", "-dBATCH", "-sDEVICE=pdfwrite", "-dPDFSETTINGS=/ebook",
                "-dCompatibilityLevel=1.6", f"-sOutputFile={small}", str(full)], check=True)

# 7) 拆页：单独导出第 1 页规格书
one = pymupdf.open()
one.insert_pdf(pymupdf.open(full), from_page=0, to_page=0)
one.save(OUT / "spec_page1_only.pdf", garbage=4, deflate=True)

# 8) 提取：全文文字 + 技术参数表（CSV，可直接用 Excel 打开）
doc = pymupdf.open(full)
(OUT / "product_pack_text.txt").write_text("\n\n".join(p.get_text() for p in doc), encoding="utf-8")
rows = []
# 表格从未加水印的规格书原件里提取：斜向水印压在表格上会干扰表格识别
for tab in pymupdf.open(OUT / "spec_sheet.pdf")[0].find_tables().tables:
    data = tab.extract()
    if data and any("板厚" in (c or "") for r in data for c in r):
        rows = data
with open(OUT / "spec_table.csv", "w", newline="", encoding="utf-8-sig") as f:
    csv.writer(f).writerows(rows)

kb = lambda p: p.stat().st_size / 1024  # noqa: E731
print(f"pages={n}  full={kb(full):.0f} KB  compressed={kb(small):.0f} KB  table_rows={len(rows)}")
