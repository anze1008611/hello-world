# 河源市各县区常住人口密度分级图（2024 年）

论文插图，用 **PyGMT**（GMT 6.5）出图。宽 15 cm，300 dpi。

## 成果
| 文件 | 说明 |
|---|---|
| `output/heyuan_pop_density_2024_pygmt.png` | 300 dpi 位图 |
| `output/heyuan_pop_density_2024_pygmt.pdf` | 矢量 PDF，已嵌入字体（Noto Sans CJK SC、Helvetica） |
| `make_map_pygmt.py` | 一键出图脚本 |
| `setup_pygmt.sh` | 在云端容器里装好 GMT、PyGMT 和中文字体 |

## 数据
- **常住人口和行政区域面积**：《河源统计年鉴 2025》，河源市人民政府网站
  （<http://www.heyuan.gov.cn/zjhy/hygk/hynj/>），2026-12-06 下载。原表在 `data/`：
  - `yearbook2025_人口_分县区人口情况.xls`：“二、常住人口数”的 2024 年列（万人）
  - `yearbook2025_行政区划一览表.xls`：各县区面积（km²）
- 核对：6 个县区的常住人口加起来是 283.70 万人，面积加起来是 15 654 km²，都和年鉴里的全市数字一致。
- **人口密度**按“常住人口 ÷ 面积”计算，年鉴没有直接给出分县区的密度。

| 县区 | 面积（km²） | 常住人口（万人） | 密度（人/km²） |
|---|---:|---:|---:|
| 源城区 | 362 | 71.29 | 1 969 |
| 龙川县 | 3 081 | 59.01 | 192 |
| 和平县 | 2 292 | 35.13 | 153 |
| 紫金县 | 3 635 | 54.73 | 151 |
| 连平县 | 2 275 | 28.29 | 124 |
| 东源县 | 4 009 | 35.25 | 88 |

- **行政区划边界**：阿里云 DataV.GeoAtlas（`441600_full.json` 河源分县区、`440000_full.json` 广东分市、
  `440000.json` 广东省界、`360000.json` 江西省界）。
  这份边界不是带审图号的标准地图，正式发表前请核对期刊对地图审核的要求。

## 制图说明
- 分级：人工设定 4 级，< 100、100–150、150–200、≥ 200。源城区（1 969）比其他县高一个数量级，所以单独成一级。
  和平县（153）、紫金县（151）离 150 的断点很近，换断点时要留意。
- 配色：ColorBrewer YlOrRd。
- 投影：横轴墨卡托，中央经线 114°E，椭球用 WGS84。在这个范围内，和 CGCS2000 / 3 度带高斯-克吕格投影（EPSG:4547）的差别可以忽略。
- 江东新区是功能区，不是行政区，所以没有单独画出来（年鉴的分县区人口表里也没有它）。

## 重新出图
```bash
sudo bash setup_pygmt.sh                      # 第一次运行时用，大约 2 分钟
/opt/pygmt-venv/bin/python make_map_pygmt.py
```

### 中文字体是怎么配置的
GMT 自己只带 PostScript 西文字体，中文要通过 Ghostscript 的 CID 字体替换来显示：
1. 本目录的 `PSL_custom_fonts.txt` 声明了 `NotoSansSC-Regular--UniGB-UTF8-H` 等字体名（GMT 从当前目录读这个文件）。
2. `/etc/ghostscript/cidfmap.d/95-noto-cjk-sc.conf` 把这些名字映射到字体文件。
3. Ghostscript 在这里**只认 TrueType**，可 Noto CJK 是 CFF 轮廓的 `.ttc`，所以 `setup_pygmt.sh` 先抽出简体子字体（第 2 个），再用 `otf2ttf.py` 转成 TTF。
4. 中文字体里的 `²`、`°` 和 `-` 会显示成方框，所以上标用 GMT 的 `@+2@+` 写，图注里不用这几个符号。
