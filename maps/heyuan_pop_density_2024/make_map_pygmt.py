"""河源市各县区常住人口密度分级图（2024 年）—— PyGMT 出图脚本。

用法：
    python make_map_pygmt.py

依赖：GMT 6.5（带 libgmt.so）、Ghostscript、PyGMT、GeoPandas。
中文字体：Ghostscript 的 cidfmap 里要注册 NotoSansSC-Regular / NotoSansSC-Bold
（TrueType 格式），本目录的 PSL_custom_fonts.txt 告诉 GMT 有这两个字体。
详见 README.md。
"""
import os

import geopandas as gpd
import pandas as pd
import pygmt

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)  # GMT 从当前目录读 PSL_custom_fonts.txt
B = os.path.join(HERE, "data", "boundaries_datav")
OUT = os.path.join(HERE, "output")
os.makedirs(OUT, exist_ok=True)

ZH = "NotoSansSC-Regular--UniGB-UTF8-H"
ZHB = "NotoSansSC-Bold--UniGB-UTF8-H"

# 分级断点（人/km²）与 ColorBrewer YlOrRd 4 级配色
CLASSES = [
    (0, 100, "< 100", "#ffffb2"),
    (100, 150, "100 – 150", "#fecc5c"),
    (150, 200, "150 – 200", "#fd8d3c"),
    (200, 1e9, "≥ 200", "#e31a1c"),
]

# ---------- 数据 ----------
stat = pd.read_csv(os.path.join(HERE, "data", "hy_county_pop_2024.csv"))
stat["density"] = stat.pop_resident_10k * 1e4 / stat.area_km2
counties = gpd.read_file(os.path.join(B, "441600_full.json"))[["adcode", "name", "geometry"]]
counties = counties.merge(stat.drop(columns="name"), on="adcode", validate="1:1")
assert len(counties) == 6 and counties.density.notna().all()
assert abs(stat.pop_resident_10k.sum() - 283.70) < 0.01  # 年鉴全市常住人口
assert stat.area_km2.sum() == 15654                       # 年鉴全市面积


def colour(d):
    for lo, hi, _, c in CLASSES:
        if lo <= d < hi:
            return c
    raise ValueError(d)


counties["fill"] = counties.density.map(colour)
cities = gpd.read_file(os.path.join(B, "440000_full.json"))
guangdong = gpd.read_file(os.path.join(B, "440000.json"))
jiangxi = gpd.read_file(os.path.join(B, "360000.json"))
heyuan = counties.dissolve()

# ---------- 主图 ----------
# 横轴墨卡托，中央经线 114°E，与 CGCS2000 / 3 度带 GK 投影（EPSG:4547）一致
REGION = [113.95, 23.0, 115.95, 24.95]  # 左下角经纬度、右上角经纬度（+r 矩形）
PROJ = "T114/15c"

pygmt.config(
    FONT_ANNOT_PRIMARY="8p,Helvetica,gray30",
    MAP_FRAME_TYPE="plain",
    MAP_FRAME_PEN="0.6p,gray30",
    MAP_TICK_PEN="0.4p,gray30",
    FORMAT_GEO_MAP="ddd.xF",
    PS_MEDIA="A4",
)
fig = pygmt.Figure()
fig.basemap(  # +r：按左下、右上两角取矩形区域
            region=f"{REGION[0]}/{REGION[1]}/{REGION[2]}/{REGION[3]}+r",
            projection=PROJ, frame=["WSne", "xa0.5f0.25", "ya0.5f0.25"])

# 周边：江西省、广东其他地级市（浅灰）
fig.plot(data=jiangxi, fill="gray92", pen="0.4p,gray60")
fig.plot(data=cities[cities.adcode != 441600], fill="gray96", pen="0.4p,gray65")
# 河源各县区分级设色
for _, r in counties.iterrows():
    fig.plot(data=gpd.GeoDataFrame([r], crs=counties.crs), fill=r.fill, pen="0.5p,white")
fig.plot(data=heyuan, pen="1.1p,gray20")
# 省界
fig.plot(data=jiangxi, pen="0.9p,gray40,-")

# 周边地名
for name, lon, lat in [("江西省", 115.25, 24.85), ("韶关市", 114.18, 24.30),
                       ("惠州市", 114.17, 23.85), ("梅州市", 115.80, 24.30)]:
    fig.text(x=lon, y=lat, text=name, font=f"8p,{ZH},gray45")

# 县区名 + 密度
label_pos = {  # 经验位置（经度、纬度），避开边界
    "源城区": None, "东源县": (114.95, 24.05), "和平县": (115.02, 24.48),
    "龙川县": (115.33, 24.15), "紫金县": (115.10, 23.55), "连平县": (114.55, 24.35),
}
for _, r in counties.iterrows():
    if r["name"] == "源城区":
        continue
    lon, lat = label_pos[r["name"]]
    fig.text(x=lon, y=lat, text=r["name"], font=f"10p,{ZHB},gray10", offset="0/0.22c")
    fig.text(x=lon, y=lat, text=f"{r.density:,.0f}".replace(",", " "),
             font="8.5p,Helvetica,gray15", offset="0/-0.18c")
# 源城区面积小：引线标注
yc = counties[counties.name == "源城区"].representative_point().iloc[0]
lx, ly = 114.38, 23.62
fig.plot(x=[yc.x, lx + 0.07], y=[yc.y, ly], pen="0.5p,gray20")
fig.plot(x=[yc.x], y=[yc.y], style="c0.08c", fill="gray20")
fig.text(x=lx, y=ly, text="源城区", font=f"10p,{ZHB},gray10", offset="0/0.22c", justify="RM")
fig.text(x=lx, y=ly, text=f"{counties.loc[counties.name == '源城区', 'density'].iloc[0]:,.0f}".replace(",", " "),
         font="8.5p,Helvetica,gray15", offset="0/-0.18c", justify="RM")

# 指北针、比例尺
fig.basemap(rose="jTR+o0.45c/0.45c+w1.1c+f1+l,,,N")
fig.basemap(map_scale="jTL+o0.6c/0.6c+c24+w40k+f+u", box="+gwhite@20+p0.3p,gray70+c0.15c")

# 图例
with open(os.path.join(OUT, "_legend.txt"), "w", encoding="utf-8") as f:
    f.write(f"H 10p,{ZHB} 常住人口密度（人/km@+2@+）\n")
    f.write("G 0.12c\n")
    for _, _, lab, c in CLASSES:
        f.write(f"S 0.25c s 0.42c {c} 0.4p,gray40 0.65c {lab}\n")
    f.write("G 0.08c\n")
    f.write("S 0.25c s 0.42c gray96 0.4p,gray65 0.65c @;gray30;周边地区@;;\n")
pygmt.config(FONT_ANNOT_PRIMARY=f"9p,{ZH},gray15", FONT_TITLE=f"10p,{ZHB}")
fig.legend(spec=os.path.join(OUT, "_legend.txt"), position="jBL+o0.4c/0.4c+w3.9c",
           box="+gwhite@15+p0.4p,gray60+c0.15c/0.18c")
pygmt.config(FONT_ANNOT_PRIMARY="8p,Helvetica,gray30")

# ---------- 位置示意小图（广东省） ----------
with fig.inset(position="jBR+o0.3c/0.3c+w3.0c", box="+gwhite+p0.4p,gray60"):
    fig.basemap(region=[109.6, 117.4, 20.1, 25.6], projection="T114/3.0c", frame="+n")
    fig.plot(data=guangdong, fill="gray90", pen="0.3p,gray55")
    fig.plot(data=heyuan, fill="#e31a1c", pen="0.3p,gray20")
    fig.text(x=112.6, y=23.4, text="广东省", font=f"6.5p,{ZH},gray30")

# 标题与注记
fig.text(position="TC", text="河源市各县区常住人口密度（2024 年）", font=f"15p,{ZHB},black",
         offset="0/1.05c", no_clip=True)
fig.text(position="BL", justify="TL", offset="0/-0.95c", no_clip=True,
         font=f"7p,{ZH},gray35",
         text="数据来源：《河源统计年鉴 2025》分县区人口情况、行政区划一览表；边界：阿里云 DataV.GeoAtlas")
fig.text(position="BL", justify="TL", offset="0/-1.3c", no_clip=True, font=f"7p,{ZH},gray35",
         text="投影：横轴墨卡托，中央经线东经 114 度（与 CGCS2000 3 度带高斯克吕格投影一致）")

base = os.path.join(OUT, "heyuan_pop_density_2024_pygmt")
fig.savefig(base + ".png", dpi=300)
fig.savefig(base + ".pdf")
os.remove(os.path.join(OUT, "_legend.txt"))
print(counties[["name", "area_km2", "pop_resident_10k", "density"]].round(1).to_string(index=False))
