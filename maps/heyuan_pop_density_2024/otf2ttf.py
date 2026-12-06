"""把 CFF 轮廓的 OpenType 字体转成 TrueType（Ghostscript CID 字体替换只认 TrueType）。用法：otf2ttf.py 输入.otf 输出.ttf"""
import sys
from fontTools.ttLib import TTFont, newTable
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
src, dst = sys.argv[1:3]
f = TTFont(src)
gs = f.getGlyphSet()
glyf = newTable("glyf"); glyf.glyphOrder = f.getGlyphOrder(); glyf.glyphs = {}
for name in f.getGlyphOrder():
    pen = TTGlyphPen(gs)
    gs[name].draw(Cu2QuPen(pen, 1.0, reverse_direction=True))
    glyf[name] = pen.glyph()
f["glyf"] = glyf
f["loca"] = newTable("loca")
maxp = f["maxp"]; maxp.tableVersion = 0x00010000
for a in ("maxZones","maxTwilightPoints","maxStorage","maxFunctionDefs","maxInstructionDefs","maxStackElements","maxSizeOfInstructions","maxComponentElements"):
    setattr(maxp, a, 0)
maxp.maxZones = 1
f["head"].glyphDataFormat = 0
post = f["post"]; post.formatType = 3.0
del f["CFF "]
if "VORG" in f: del f["VORG"]
f.sfntVersion = "\x00\x01\x00\x00"
f.save(dst)
