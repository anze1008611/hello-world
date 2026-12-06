#!/usr/bin/env bash
# 在 Ubuntu 24.04 云端容器里装好 PyGMT 和中文字体（root 运行，可重复执行）。
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
apt-get install -y -q gmt gmt-dcw gmt-gshhg libgmt-dev ghostscript fonts-noto-cjk >/dev/null
VENV="${VENV:-/opt/pygmt-venv}"
[ -x "$VENV/bin/python" ] || python3.12 -m venv "$VENV"
"$VENV/bin/pip" install -q pygmt geopandas fonttools
# Ghostscript 的 CID 字体替换只认 TrueType，Noto CJK 是 CFF 轮廓，要先抽出简体子字体再转 TTF
D=/usr/local/share/fonts/noto-sc; mkdir -p "$D"
for w in Regular Bold; do
  [ -f "$D/NotoSansSC-$w.ttf" ] && continue
  "$VENV/bin/python" -I -c "from fontTools.ttLib import TTCollection as C; C('/usr/share/fonts/opentype/noto/NotoSansCJK-$w.ttc').fonts[2].save('$D/NotoSansSC-$w.otf')"
  "$VENV/bin/python" -I "$HERE/otf2ttf.py" "$D/NotoSansSC-$w.otf" "$D/NotoSansSC-$w.ttf"
  rm "$D/NotoSansSC-$w.otf"
done
cat > /etc/ghostscript/cidfmap.d/95-noto-cjk-sc.conf <<CONF
/NotoSansSC-Regular << /FileType /TrueType /Path ($D/NotoSansSC-Regular.ttf) /CSI [(GB1) 5] >> ;
/NotoSansSC-Bold << /FileType /TrueType /Path ($D/NotoSansSC-Bold.ttf) /CSI [(GB1) 5] >> ;
CONF
update-gsfontmap >/dev/null
echo "OK: $VENV/bin/python make_map_pygmt.py"
