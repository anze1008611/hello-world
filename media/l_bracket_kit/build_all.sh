#!/bin/bash
# 一键生成产品资料包：渲染 -> 图片批处理 -> 示意图 -> 规格书 -> 短片 -> PDF 资料包
# 依赖："开源软件"环境的 blender、cadpython；以及 /opt/mediaenv（pymupdf、pillow）、ffmpeg、gs、Noto CJK 字体
# 用法：bash build_all.sh          （完整，约 30 分钟，主要是渲染）
#       SKIP_RENDER=1 bash build_all.sh   （已有渲染图时，只重做后面几步，约 1 分钟）
set -e
cd "$(dirname "$0")"
STL=../../cad/l_bracket/l_bracket.stl
FRAMES=${FRAMES_DIR:-/tmp/l_bracket_frames}

if [ -z "$SKIP_RENDER" ]; then
  SAMPLES=128 blender -b -P render_kit.py -- stills "$STL" renders
  SAMPLES=24 FRAMES=96 blender -b -P render_kit.py -- turntable "$STL" "$FRAMES"
fi
/opt/mediaenv/bin/python make_images.py       # PS/LR：抠图、主图、缩略图、水印、拼图
cadpython make_drawing.py                     # AI：带尺寸的矢量示意图
cadpython make_spec.py                        # ID：A4 规格书 PDF
/opt/mediaenv/bin/python make_video.py "$FRAMES"   # PR/AE：旋转展示短片
/opt/mediaenv/bin/python make_pdf_pack.py     # Acrobat：合并、书签、水印、压缩、拆页、提取
