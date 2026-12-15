# -*- coding: utf-8 -*-
"""Generate results/ charts (SVG, light+dark) from comparison-results.xlsx.

Figures: scenario-split, confusion-matrix, reuse-simulation.

用法（仓库根目录运行；需 Python 3.10+ 与 openpyxl）：
    python tools/make_results_charts.py

输出 6 个 SVG 到 results/（3 张图 x 明暗两版），文件名固定、内容确定性（无时间戳）；
数据直接读取 results/comparison-results.xlsx，不含手工转抄。"""
import openpyxl
from collections import OrderedDict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
XLSX = ROOT / "results" / "comparison-results.xlsx"
OUT = ROOT / "results"

CHROME = {
    "light": {"surface": "#ffffff", "ink": "#191919", "ink2": "#666666", "grid": "#e7e7e7",
              "axis": "#c2c2c2", "s1": "#257de0", "s2": "#f47230", "s3": "#00b894"},
    "dark":  {"surface": "#191919", "ink": "#efefef", "ink2": "#9c9c9c", "grid": "#303030",
              "axis": "#474747", "s1": "#338ced", "s2": "#e76624", "s3": "#00a888"},
}
FONT = "system-ui, -apple-system, 'Segoe UI', 'Microsoft YaHei', 'PingFang SC', sans-serif"

def hdr(mode, w, h, title, subtitle):
    c = CHROME[mode]
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" role="img" '
            f'font-family="{FONT}">\n'
            f'<rect width="{w}" height="{h}" fill="{c["surface"]}"/>\n'
            f'<text x="32" y="34" font-size="16" font-weight="600" fill="{c["ink"]}">{title}</text>\n'
            f'<text x="32" y="56" font-size="12" fill="{c["ink2"]}">{subtitle}</text>\n')

def bar_round_top(cx, y_base, h, w, fill, r=4):
    if h < 8:
        return f'<rect x="{cx-w//2}" y="{y_base-h:.1f}" width="{w}" height="{h:.1f}" fill="{fill}"/>'
    x0 = cx - w/2
    return (f'<path d="M{x0},{y_base} L{x0},{y_base-h+r} Q{x0},{y_base-h} {x0+r},{y_base-h} '
            f'L{x0+w-r},{y_base-h} Q{x0+w},{y_base-h} {x0+w},{y_base-h+r} L{x0+w},{y_base} Z" fill="{fill}"/>')

def dot(cx, cy, fill, mode, r=4):
    return f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{fill}" stroke="{CHROME[mode]["surface"]}" stroke-width="2"/>'

def blend(c1, c2, t):
    return "#%02x%02x%02x" % tuple(round(a + (b - a) * t) for a, b in zip(c1, c2))

def hx(s):
    s = s.lstrip("#")
    return tuple(int(s[i:i+2], 16) for i in (0, 2, 4))

# ---------- read data ----------
wb = openpyxl.load_workbook(XLSX, read_only=True)

# scenario split: method -> {S1: f1, S2: f1}
sc = {}
for r in list(wb["场景拆分"].iter_rows(values_only=True))[1:]:
    sc.setdefault(r[0], {})[r[1]] = float(r[3])
METHODS = ["A0 URL 基线", "A1 数值基线", "A2 复合口径"]
SHORT = {"A0 URL 基线": "URL", "A1 数值基线": "数值", "A2 复合口径": "复合"}

# confusion: method -> 4x4 counts (gold rows x predicted cols)
conf = {}
for r in list(wb["混淆矩阵"].iter_rows(values_only=True))[1:]:
    conf.setdefault(r[0], []).append([int(v) for v in r[2:6]])

# reuse simulation: query order + R0 consistency + R1 status
ws = wb["跨章节模拟"]
rows = list(ws.iter_rows(values_only=True))
q = OrderedDict()
for r in rows[1:]:
    qid, strategy, chapter, status, val = r[0], r[2], r[3], r[4], r[5]
    q.setdefault(qid, {}).setdefault(strategy, {})[chapter] = (status, val)
reuse = []
for qid, d in q.items():
    r0, r1 = d["R0"], d["R1"]
    chs = sorted(r0)
    vals = [r0[c][1] for c in chs]
    r0_same = (vals[0] == vals[1])
    r1_st = r1[chs[0]][0]
    reuse.append((qid, r0_same, r1_st))

# ---------- fig 1: scenario split ----------
def fig_scenario(mode):
    c = CHROME[mode]
    s = hdr(mode, 640, 360, "分场景 Macro-F1：S1 公开—公开 vs S2 公开—专家",
            "两种来源组合下结论一致：基线同样失效，复合口径满分同为构造上界")
    grid = [110, 160, 210, 260]
    for px in (80, 360):
        s += "".join(f'<line x1="{px}" y1="{gy}" x2="{px+200}" y2="{gy}" stroke="{c["grid"]}"/>' for gy in grid)
        s += f'<line x1="{px}" y1="310" x2="{px+200}" y2="310" stroke="{c["axis"]}"/>'
    for ty, lab in zip((114, 164, 214, 264, 314), ("1.0", "0.75", "0.5", "0.25", "0")):
        s += f'<text x="72" y="{ty}" font-size="11" fill="{c["ink2"]}" text-anchor="end">{lab}</text>'
    for i, (pt, sub) in enumerate(((180, "S1 公开网络—公开网络"), (460, "S2 公开网络—专家"))):
        s += f'<text x="{pt}" y="82" font-size="13" font-weight="600" fill="{c["ink"]}" text-anchor="middle">{sub}</text>'
    ybase = 310
    for pi, scen in enumerate(("S1", "S2")):
        px = 80 + pi * 280
        for bi, m in enumerate(METHODS):
            v = sc[m][scen]
            h = v * 200
            cx = px + 45 + bi * 60
            s += bar_round_top(cx, ybase, h, 24, c["s1"])
            s += f'<text x="{cx}" y="{ybase-h-8:.1f}" font-size="12" font-weight="600" fill="{c["ink"]}" text-anchor="middle">{v:.3f}</text>'
            s += f'<text x="{cx}" y="336" font-size="13" fill="{c["ink2"]}" text-anchor="middle">{SHORT[m]}</text>'
    return s + "</svg>\n"

# ---------- fig 2: confusion matrices ----------
LAB4 = ["DUP", "CON", "DIF", "UNC"]
FULL = {"DUP": "DUPLICATE", "CON": "CONFLICT", "DIF": "DIFFERENT_SCOPE", "UNC": "UNCERTAIN"}
CMAX = 30

def fig_confusion(mode):
    c = CHROME[mode]
    s = hdr(mode, 1000, 360, "混淆矩阵：金标准 × 方法预测（对数）",
            "行=金标准，列=方法预测；对角线=判对。DUP/CON/DIF/UNC = " + " / ".join(FULL[l] for l in LAB4))
    low = hx(c["surface"]) if mode == "dark" else (255, 255, 255)
    high = hx(c["s1"])
    for pi, m in enumerate(METHODS):
        ox = 40 + pi * 320
        s += f'<text x="{ox+140}" y="86" font-size="13" font-weight="600" fill="{c["ink"]}" text-anchor="middle">{m}</text>'
        for ci, lab in enumerate(LAB4):
            s += f'<text x="{ox+60+ci*40}" y="112" font-size="11" fill="{c["ink2"]}" text-anchor="middle">{lab}</text>'
        for ri, lab in enumerate(LAB4):
            ry = 124 + ri * 40
            s += f'<text x="{ox+36}" y="{ry+23}" font-size="11" fill="{c["ink2"]}" text-anchor="end">{lab}</text>'
            for ci in range(4):
                cnt = conf[m][ri][ci]
                x, y = ox + 60 + ci * 40 - 19, ry
                if cnt > 0:
                    fill = blend(low, high, cnt / CMAX)
                    s += f'<rect x="{x}" y="{y}" width="38" height="38" rx="3" fill="{fill}"/>'
                    tcol = "#ffffff" if mode == "dark" or cnt >= 23 else c["ink"]
                else:
                    tcol = c["ink2"]
                s += (f'<text x="{x+19}" y="{y+23}" font-size="12" font-weight="600" fill="{tcol}" '
                      f'text-anchor="middle">{cnt}</text>')
    # colorbar
    gid = f'g{mode}'
    s += (f'<defs><linearGradient id="{gid}" x1="0" y1="0" x2="1" y2="0">'
          f'<stop offset="0" stop-color="{c["surface"] if mode=="dark" else "#ffffff"}"/>'
          f'<stop offset="1" stop-color="{c["s1"]}"/></linearGradient></defs>'
          f'<rect x="40" y="312" width="220" height="10" rx="3" fill="url(#{gid})"/>'
          f'<text x="40" y="340" font-size="11" fill="{c["ink2"]}" text-anchor="middle" style="font-variant-numeric:tabular-nums">0</text>'
          f'<text x="150" y="340" font-size="11" fill="{c["ink2"]}" text-anchor="middle" style="font-variant-numeric:tabular-nums">15</text>'
          f'<text x="260" y="340" font-size="11" fill="{c["ink2"]}" text-anchor="middle" style="font-variant-numeric:tabular-nums">30 对</text>')
    return s + "</svg>\n"

# ---------- fig 3: reuse simulation ----------
def fig_reuse(mode):
    c = CHROME[mode]
    n = len(reuse)
    top, pitch = 128, 13
    h = top + (n - 1) * pitch + 34
    s = hdr(mode, 640, h, "跨章节复用模拟：R0 各章独立 vs R1 共享口径（24 条查询）",
            "R0 每条查询都发布点值（其中 1 条两章选值不一致）；R1 仅 3 条发布共享确认值，其余不发布")
    leg = ((c["s1"], "R0 两章一致", 40), (c["s2"], "R0 两章不一致", 200),
           (c["s3"], "R1 发布确认值", 360), (c["ink2"], "R1 不发布点值", 505))
    for col, lab, x in leg:
        s += dot(x, 88, col, mode) + f'<text x="{x+12}" y="92" font-size="12" fill="{c["ink"]}">{lab}</text>'
    s += (f'<text x="300" y="114" font-size="12" font-weight="600" fill="{c["ink"]}" text-anchor="middle">R0</text>'
          f'<text x="420" y="114" font-size="12" font-weight="600" fill="{c["ink"]}" text-anchor="middle">R1</text>')
    for i, (qid, same, st) in enumerate(reuse):
        ry = top + i * pitch
        s += f'<text x="252" y="{ry+4}" font-size="11" fill="{c["ink2"]}" text-anchor="end">{qid}</text>'
        s += dot(300, ry, c["s1"] if same else c["s2"], mode)
        if not same:
            s += (f'<text x="314" y="{ry+4}" font-size="11" fill="{c["ink2"]}">95万 vs 100万</text>')
        s += dot(420, ry, c["s3"] if st == "approved" else c["ink2"], mode)
    return s + "</svg>\n"

for mode in ("light", "dark"):
    for name, fn in (("scenario-split", fig_scenario), ("confusion-matrix", fig_confusion),
                     ("reuse-simulation", fig_reuse)):
        (OUT / f"{name}-{mode}.svg").write_text(fn(mode), encoding="utf-8")
        print("wrote", f"{name}-{mode}.svg")
