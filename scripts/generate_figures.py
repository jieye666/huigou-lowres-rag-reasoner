# -*- coding: utf-8 -*-
"""Generate crisp 2x-supersampled Chinese publication figures from experiment_results.json."""

from __future__ import annotations

import json
from pathlib import Path
from typing import List, Tuple

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
RES_PATH = ROOT / "results" / "experiment_results.json"
FIG_DIR = ROOT / "results" / "figures"

FONT_REG = r"C:\Windows\Fonts\msyh.ttc"
FONT_BOLD = r"C:\Windows\Fonts\msyhbd.ttc"


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_BOLD if bold else FONT_REG, size=size)


def rounded_box(draw: ImageDraw.ImageDraw, xy: Tuple[int, int, int, int], r: int, fill: str, outline: str = "#cbd5e1", width: int = 2) -> None:
    draw.rounded_rectangle(xy, radius=r, fill=fill, outline=outline, width=width)


def arrow_h(draw: ImageDraw.ImageDraw, x1: int, y: int, x2: int, color: str = "#475569", width: int = 4) -> None:
    draw.line((x1, y, x2 - 12, y), fill=color, width=width)
    draw.polygon([(x2, y), (x2 - 14, y - 8), (x2 - 14, y + 8)], fill=color)


def arrow_v(draw: ImageDraw.ImageDraw, x: int, y1: int, y2: int, color: str = "#475569", width: int = 4) -> None:
    draw.line((x, y1, x, y2 - 12), fill=color, width=width)
    draw.polygon([(x, y2), (x - 8, y2 - 14), (x + 8, y2 - 14)], fill=color)


def text_center(draw: ImageDraw.ImageDraw, box: Tuple[int, int, int, int], text: str, fnt: ImageFont.FreeTypeFont, fill: str = "#0f172a") -> None:
    x1, y1, x2, y2 = box
    bb = draw.multiline_textbbox((0, 0), text, font=fnt, align="center", spacing=6)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    draw.multiline_text((x1 + (x2 - x1 - tw) / 2, y1 + (y2 - y1 - th) / 2), text, font=fnt, fill=fill, align="center", spacing=6)


def make_fig1_architecture(data: dict) -> Path:
    W, H = 1900, 960
    img = Image.new("RGB", (W, H), "#ffffff")
    d = ImageDraw.Draw(img)

    # Title bar
    text_center(d, (0, 22, W, 86), "图1  面向低资源语言的检索增强推理与双轨幻觉抑制系统总体架构", font(34, True), "#0f172a")

    # Outer frame
    rounded_box(d, (40, 106, W - 40, H - 40), 20, "#f8fafc", "#cbd5e1", 3)

    # Top row: 4 sequential Track C modules
    boxes = [
        (80, 180, 440, 460, "#eff6ff", "#2563eb", "① 跨语言查询解析", "斯瓦希里语 / 混合输入\n• 品牌实体抽取\n• 价格意图识别 (sasa/awali)\n• 类目短语切分"),
        (510, 180, 890, 460, "#eef2ff", "#4338ca", "② 双语对比检索与校准", "2+3-gram 投影 + 严格品牌约束\n• 17类目语义坐标映射\n• Okapi BM25 + RRF 融合\n• 均值收缩 / 方差缩放校准"),
        (960, 180, 1360, 460, "#ecfdf5", "#059669", "③ A*/MCTS 知识图谱审计", f"{data['exp3_multihop_kg']['kg_stats']['num_nodes']} 节点 / {data['exp3_multihop_kg']['kg_stats']['num_edges']} 边\n• 遗传调参 A* / 分类器启发\n• MCTS (UCT) 路径对照\n• 隔离10条测试捷径边"),
        (1430, 180, 1820, 460, "#fffbeb", "#d97706", "④ 事实核验与选择性拒答", "神经-符号硬门禁\n• 身份 + 裕度(τ=0.65)检查\n• 原价/到手价字段重读纠错\n• 单次回查 / 拒答澄清"),
    ]
    for x1, y1, x2, y2, bg, col, title, body in boxes:
        rounded_box(d, (x1, y1, x2, y2), 16, bg, col, 4)
        rounded_box(d, (x1, y1, x2, y1 + 66), 14, col, col, 1)
        text_center(d, (x1, y1 + 4, x2, y1 + 64), title, font(26, True), "#ffffff")
        d.multiline_text((x1 + 26, y1 + 92), body, font=font(22), fill="#1e293b", spacing=14)

    arrow_h(d, 444, 320, 506, "#1e3a8a", 5)
    arrow_h(d, 894, 320, 956, "#4338ca", 5)
    arrow_h(d, 1364, 320, 1426, "#059669", 5)

    # Bottom row: Data foundation, Dual-track Aftersales, Web UI & Human Eval
    b_boxes = [
        (80, 560, 580, 860, "#f1f5f9", "#475569", "数据与规则真源层（离线可复现）", "• 60 SKU / 48 品牌 / 17 子类目框架\n• 10 订单时序快照 (+08:00)\n• 3 平台规则 (168h / 360h / 运费险)\n• 236 配对 + 68 噪声漂移评测集"),
        (650, 560, 1250, 860, "#fef2f2", "#dc2626", "售后双轨争议仲裁引擎（报告1+2融合）", "• 一阶谓词产生式 + 支持集剪枝 ProofTree\n• D-S 证据融合 + Murphy 修正（破 K=0.9999 悖论）\n• Mamdani 模糊推理 + 离散重心法关怀券\n• 确定性硬门禁 + 柔性体验补偿"),
        (1320, 560, 1820, 860, "#f0f9ff", "#0284c7", "Flask 交互前端与人工评估闭环", "• 低资源跨语言实时问答卡片\n• A*/MCTS 搜索对比与故障注入\n• 售后责任分配与证明树可视化\n• 人工评估 4 维度持久化打分"),
    ]
    for x1, y1, x2, y2, bg, col, title, body in b_boxes:
        rounded_box(d, (x1, y1, x2, y2), 16, bg, col, 4)
        rounded_box(d, (x1, y1, x2, y1 + 60), 14, col, col, 1)
        text_center(d, (x1, y1 + 3, x2, y1 + 58), title, font(24, True), "#ffffff")
        d.multiline_text((x1 + 26, y1 + 84), body, font=font(21), fill="#1e293b", spacing=14)

    # Vertical connectors
    arrow_v(d, 700, 558, 466, "#64748b", 4)
    arrow_v(d, 1160, 558, 466, "#64748b", 4)
    arrow_v(d, 1625, 466, 558, "#0284c7", 4)
    arrow_h(d, 584, 710, 646, "#64748b", 4)
    arrow_h(d, 1254, 710, 1316, "#dc2626", 4)

    # Subtle top banner tag
    text_center(d, (0, 875, W, 916), "主线 C：从五次课堂报告（规则/双轨 → KG搜索 → 特征校准 → 幻觉抑制）凝练的统一“检索—校准—搜索—核验—仲裁”闭环", font(20), "#475569")

    out = FIG_DIR / "fig1_architecture.png"
    img.resize((W // 2, H // 2), Image.Resampling.LANCZOS).save(out)
    return out


def make_fig2_lowres_rag(data: dict) -> Path:
    W, H = 1760, 900
    img = Image.new("RGB", (W, H), "#ffffff")
    d = ImageDraw.Draw(img)

    text_center(d, (0, 20, W, 82), "图2  低资源斯瓦希里语 236 题配对评测结果（正确 / 错报 / 拒答）", font(32, True), "#0f172a")

    e3 = data["exp1_lowres_rag"]["encoder_3g"]["overall"]
    e23 = data["exp1_lowres_rag"]["encoder_23g"]["overall"]

    bars = [
        ("单语品牌初检\n(基线)", e23["mono"]["ok"], e23["mono"]["wrong"], e23["mono"]["abstain"]),
        ("3-gram 重排\n(盲凑Top-3)", e3["rerank"]["ok"], e3["rerank"]["wrong"], e3["rerank"]["abstain"]),
        ("2+3-gram 重排\n(品牌约束)", e23["rerank"]["ok"], e23["rerank"]["wrong"], e23["rerank"]["abstain"]),
        ("重排+严格核验\n(τ=0.65)", e23["rerank_verify"]["ok"], e23["rerank_verify"]["wrong"], e23["rerank_verify"]["abstain"]),
        ("重排+核验+回查\n(τ=0.65)", e23["rerank_verify_retry"]["ok"], e23["rerank_verify_retry"]["wrong"], e23["rerank_verify_retry"]["abstain"]),
    ]

    x0, y0, x1, y1 = 150, 170, 1660, 720
    # Grid lines
    max_val = 236
    for v in (0, 50, 100, 150, 200, 236):
        y = y1 - (v / max_val) * (y1 - y0)
        d.line((x0, y, x1, y), fill="#e2e8f0", width=2)
        d.text((x0 - 65, y - 14), str(v), font=font(22), fill="#475569")
    d.line((x0, y0, x0, y1), fill="#334155", width=3)
    d.line((x0, y1, x1, y1), fill="#334155", width=3)

    n = len(bars)
    slot = (x1 - x0) / n
    bw = 148
    for i, (lbl, ok, wrong, absn) in enumerate(bars):
        cx = x0 + slot * i + slot / 2
        bx1, bx2 = cx - bw / 2, cx + bw / 2
        cur_y = y1

        for val, color, txt_col in [(ok, "#10b981", "#ffffff"), (wrong, "#ef4444", "#ffffff"), (absn, "#f59e0b", "#ffffff")]:
            if val <= 0:
                continue
            h = (val / max_val) * (y1 - y0)
            ny = cur_y - h
            d.rectangle((bx1, ny, bx2, cur_y), fill=color, outline="#ffffff", width=2)
            if h >= 32:
                text_center(d, (bx1, ny, bx2, cur_y), str(val), font(23, True), txt_col)
            cur_y = ny

        acc_pct = ok / max_val * 100
        err_pct = wrong / max_val * 100
        text_center(d, (bx1 - 30, y0 - 44, bx2 + 30, y0 - 8), f"准确 {acc_pct:.1f}% | 错报 {err_pct:.1f}%", font(19, True), "#1e293b")
        text_center(d, (cx - 120, y1 + 16, cx + 120, y1 + 92), lbl, font(22), "#0f172a")

    # Legend
    lx = 620
    ly = 835
    for color, name in [("#10b981", "正确回答"), ("#ef4444", "错报（事实幻觉）"), ("#f59e0b", "选择性拒答（追问澄清）")]:
        d.rectangle((lx, ly, lx + 30, ly + 24), fill=color)
        d.text((lx + 40, ly - 3), name, font=font(22), fill="#1e293b")
        lx += 240 if name != "选择性拒答（追问澄清）" else 300

    out = FIG_DIR / "fig2_lowres_rag.png"
    img.resize((W // 2, H // 2), Image.Resampling.LANCZOS).save(out)
    return out


def make_fig3_brand_kcurve(data: dict) -> Path:
    W, H = 1800, 820
    img = Image.new("RGB", (W, H), "#ffffff")
    d = ImageDraw.Draw(img)

    text_center(d, (0, 20, W, 80), "图3  品牌约束拆解效果（左）与初检候选规模 K 对覆盖/命中率的影响（右）", font(30, True), "#0f172a")

    # Left subplot: Multi-SKU vs Single-SKU brand accuracy
    e3_b = data["exp1_lowres_rag"]["encoder_3g"]["brand_breakdown"]
    e23_b = data["exp1_lowres_rag"]["encoder_23g"]["brand_breakdown"]

    lx0, ly0, lx1, ly1 = 120, 175, 830, 645
    for v in (0, 25, 50, 75, 100):
        y = ly1 - (v / 100.0) * (ly1 - ly0)
        d.line((lx0, y, lx1, y), fill="#e2e8f0", width=2)
        d.text((lx0 - 65, y - 14), f"{v}%", font=font(20), fill="#475569")
    d.line((lx0, ly0, lx0, ly1), fill="#334155", width=3)
    d.line((lx0, ly1, lx1, ly1), fill="#334155", width=3)

    groups = [
        (
            "多商品品牌\n(72 题)",
            [
                e23_b["multi_sku_mono_ok"] / e23_b["multi_sku_total"] * 100,
                e3_b["multi_sku_rerank_ok"] / e3_b["multi_sku_total"] * 100,
                e23_b["multi_sku_rerank_ok"] / e23_b["multi_sku_total"] * 100,
            ],
        ),
        (
            "单商品品牌\n(164 题)",
            [
                e23_b["single_sku_mono_ok"] / e23_b["single_sku_total"] * 100,
                e3_b["single_sku_rerank_ok"] / e3_b["single_sku_total"] * 100,
                e23_b["single_sku_rerank_ok"] / e23_b["single_sku_total"] * 100,
            ],
        ),
    ]
    colors = ["#94a3b8", "#f59e0b", "#2563eb"]
    g_w = (lx1 - lx0) / len(groups)
    bw = 74
    for gi, (lbl, vals) in enumerate(groups):
        cx = lx0 + g_w * gi + g_w / 2
        start = cx - (bw * 3 + 24) / 2
        for bi, val in enumerate(vals):
            bx1 = start + bi * (bw + 12)
            bx2 = bx1 + bw
            top = ly1 - (val / 100.0) * (ly1 - ly0)
            d.rectangle((bx1, top, bx2, ly1), fill=colors[bi])
            text_center(d, (bx1 - 12, top - 34, bx2 + 12, top - 4), f"{val:.1f}%", font(18, True), "#0f172a")
        text_center(d, (cx - 100, ly1 + 14, cx + 100, ly1 + 82), lbl, font(21), "#0f172a")

    # Left legend
    lgx = 120
    for c, name in zip(colors, ["单语初检", "盲凑Top-3重排", "品牌约束重排(本文)"]):
        d.rectangle((lgx, 750, lgx + 26, 772), fill=c)
        d.text((lgx + 34, 747), name, font=font(20), fill="#1e293b")
        lgx += 235 if name != "品牌约束重排(本文)" else 260

    # Right subplot: K curve for 2+3-gram encoder
    kc = data["exp1_lowres_rag"]["encoder_23g"]["k_curve"]
    rx0, ry0, rx1, ry1 = 990, 175, 1720, 645
    for v in (50, 60, 70, 80, 90, 100):
        y = ry1 - ((v - 50) / 50.0) * (ry1 - ry0)
        d.line((rx0, y, rx1, y), fill="#e2e8f0", width=2)
        d.text((rx0 - 65, y - 14), f"{v}%", font=font(20), fill="#475569")
    d.line((rx0, ry0, rx0, ry1), fill="#334155", width=3)
    d.line((rx0, ry1, rx1, ry1), fill="#334155", width=3)

    step_x = (rx1 - rx0 - 80) / (len(kc) - 1)
    pts_rec = []
    pts_top = []
    for i, item in enumerate(kc):
        px = rx0 + 40 + i * step_x
        yr = ry1 - ((item["recall_rate"] * 100 - 50) / 50.0) * (ry1 - ry0)
        yt = ry1 - ((item["top1_rate"] * 100 - 50) / 50.0) * (ry1 - ry0)
        pts_rec.append((px, yr))
        pts_top.append((px, yt))
        text_center(d, (px - 50, ry1 + 14, px + 50, ry1 + 52), item["k"], font(21), "#0f172a")

    d.line(pts_rec, fill="#059669", width=5)
    d.line(pts_top, fill="#2563eb", width=5)
    for (px, yr), item in zip(pts_rec, kc):
        d.ellipse((px - 8, yr - 8, px + 8, yr + 8), fill="#059669")
        text_center(d, (px - 42, yr - 36, px + 42, yr - 10), f"{item['recall_rate']*100:.1f}%", font(16, True), "#065f46")
    for (px, yt), item in zip(pts_top, kc):
        d.ellipse((px - 8, yt - 8, px + 8, yt + 8), fill="#2563eb")
        text_center(d, (px - 42, yt + 14, px + 42, yt + 40), f"{item['top1_rate']*100:.1f}%", font(16, True), "#1e3a8a")

    d.rectangle((1080, 750, 1110, 772), fill="#059669")
    d.text((1120, 747), "目标召回率 (Recall@K)", font=font(20), fill="#1e293b")
    d.rectangle((1400, 750, 1430, 772), fill="#2563eb")
    d.text((1440, 747), "重排首位命中率 (Top-1)", font=font(20), fill="#1e293b")

    out = FIG_DIR / "fig3_brand_kcurve.png"
    img.resize((W // 2, H // 2), Image.Resampling.LANCZOS).save(out)
    return out


def make_fig4_kg_search(data: dict) -> Path:
    W, H = 1800, 820
    img = Image.new("RGB", (W, H), "#ffffff")
    d = ImageDraw.Draw(img)

    text_center(d, (0, 20, W, 80), "图4  知识图谱多跳搜索平均扩展节点（左）与冗余路径占比对比（右）", font(30, True), "#0f172a")

    strats = data["exp3_multihop_kg"]["strategies"]
    short_names = ["BFS", "固定\nA*", "固定A*\n+分类器", "遗传\nA*", "遗传A*\n+分类器", "MCTS\n120", "MCTS\n350"]

    # Left: Avg expansions
    lx0, ly0, lx1, ly1 = 110, 165, 890, 650
    max_e = max(24.0, max(s["avg_expansions"] for s in strats) * 1.15)
    for v in (0, 5, 10, 15, 20, 24):
        y = ly1 - (v / max_e) * (ly1 - ly0)
        d.line((lx0, y, lx1, y), fill="#e2e8f0", width=2)
        d.text((lx0 - 55, y - 13), str(v), font=font(20), fill="#475569")
    d.line((lx0, ly0, lx0, ly1), fill="#334155", width=3)
    d.line((lx0, ly1, lx1, ly1), fill="#334155", width=3)

    slot = (lx1 - lx0) / len(strats)
    bw = 66
    for i, (s, sn) in enumerate(zip(strats, short_names)):
        cx = lx0 + slot * i + slot / 2
        val = s["avg_expansions"]
        top = ly1 - (val / max_e) * (ly1 - ly0)
        col = "#10b981" if "遗传" in s["strategy"] else ("#3b82f6" if "A*" in s["strategy"] else ("#f59e0b" if "MCTS" in s["strategy"] else "#64748b"))
        d.rectangle((cx - bw / 2, top, cx + bw / 2, ly1), fill=col)
        text_center(d, (cx - 42, top - 34, cx + 42, top - 4), f"{val:.2f}", font(18, True), "#0f172a")
        text_center(d, (cx - 56, ly1 + 12, cx + 56, ly1 + 78), sn, font(18), "#0f172a")
    text_center(d, (lx0, 745, lx1, 785), "平均扩展节点数（越低搜索越高效）", font(21, True), "#334155")

    # Right: Accuracy & Redundant ratio
    rx0, ry0, rx1, ry1 = 990, 165, 1740, 650
    for v in (0, 25, 50, 75, 100):
        y = ry1 - (v / 100.0) * (ry1 - ry0)
        d.line((rx0, y, rx1, y), fill="#e2e8f0", width=2)
        d.text((rx0 - 65, y - 13), f"{v}%", font=font(20), fill="#475569")
    d.line((rx0, ry0, rx0, ry1), fill="#334155", width=3)
    d.line((rx0, ry1, rx1, ry1), fill="#334155", width=3)

    slot2 = (rx1 - rx0) / len(strats)
    bw2 = 34
    for i, (s, sn) in enumerate(zip(strats, short_names)):
        cx = rx0 + slot2 * i + slot2 / 2
        acc_v = s["accuracy"] * 100
        red_v = s["redundant_ratio"] * 100
        ta = ry1 - (acc_v / 100.0) * (ry1 - ry0)
        tr = ry1 - (red_v / 100.0) * (ry1 - ry0)
        d.rectangle((cx - bw2 - 3, ta, cx - 3, ry1), fill="#2563eb")
        d.rectangle((cx + 3, tr, cx + bw2 + 3, ry1), fill="#ef4444")
        text_center(d, (cx - 56, ry1 + 12, cx + 56, ry1 + 78), sn, font(18), "#0f172a")

    d.rectangle((1120, 748, 1148, 770), fill="#2563eb")
    d.text((1158, 745), "准确率 (%)", font=font(20), fill="#1e293b")
    d.rectangle((1330, 748, 1358, 770), fill="#ef4444")
    d.text((1368, 745), "冗余路径占比 (%)", font=font(20), fill="#1e293b")

    out = FIG_DIR / "fig4_kg_search.png"
    img.resize((W // 2, H // 2), Image.Resampling.LANCZOS).save(out)
    return out


def make_fig5_zadeh_scaling(data: dict) -> Path:
    W, H = 1800, 820
    img = Image.new("RGB", (W, H), "#ffffff")
    d = ImageDraw.Draw(img)

    text_center(d, (0, 20, W, 80), "图5  极端冲突证据融合破解 Zadeh 悖论（左）与规则引擎支持集剪枝（右）", font(30, True), "#0f172a")

    # Left: Zadeh paradox K=0.9999
    z = data["exp4_aftersales"]["zadeh_paradox"]
    lx0, ly0, lx1, ly1 = 120, 175, 830, 645
    for v in (0, 25, 50, 75, 100):
        y = ly1 - (v / 100.0) * (ly1 - ly0)
        d.line((lx0, y, lx1, y), fill="#e2e8f0", width=2)
        d.text((lx0 - 65, y - 13), f"{v}%", font=font(20), fill="#475569")
    d.line((lx0, ly0, lx0, ly1), fill="#334155", width=3)
    d.line((lx0, ly1, lx1, ly1), fill="#334155", width=3)

    cats = [("买家责任 B\n(无辜方)", "B"), ("商家责任 S\n(质检指控)", "S"), ("物流责任 L\n(传感器指控)", "L")]
    slot = (lx1 - lx0) / len(cats)
    bw = 74
    for i, (lbl, key) in enumerate(cats):
        cx = lx0 + slot * i + slot / 2
        vc = z["classic_dempster"][key] * 100
        vm = z["murphy_corrected"][key] * 100
        tc = ly1 - (vc / 100.0) * (ly1 - ly0)
        tm = ly1 - (vm / 100.0) * (ly1 - ly0)
        d.rectangle((cx - bw - 6, tc, cx - 6, ly1), fill="#ef4444")
        d.rectangle((cx + 6, tm, cx + bw + 6, ly1), fill="#10b981")
        text_center(d, (cx - bw - 22, tc - 34, cx + 10, tc - 4), f"{vc:.2f}%", font(18, True), "#991b1b")
        text_center(d, (cx - 10, tm - 34, cx + bw + 22, tm - 4), f"{vm:.2f}%", font(18, True), "#065f46")
        text_center(d, (cx - 95, ly1 + 14, cx + 95, ly1 + 80), lbl, font(20), "#0f172a")

    d.rectangle((180, 748, 208, 770), fill="#ef4444")
    d.text((218, 745), "经典 Dempster (悖论)", font=font(20), fill="#1e293b")
    d.rectangle((480, 748, 508, 770), fill="#10b981")
    d.text((518, 745), "Murphy 加权修正 (本文)", font=font(20), fill="#1e293b")

    # Right: Rule scaling scans comparison
    sc = data["exp4_aftersales"]["rule_scaling"]
    rx0, ry0, rx1, ry1 = 990, 175, 1730, 645
    max_s = max(x["baseline_scans"] for x in sc) * 1.12
    for frac in (0, 0.25, 0.5, 0.75, 1.0):
        v = int(max_s * frac)
        y = ry1 - frac * (ry1 - ry0)
        d.line((rx0, y, rx1, y), fill="#e2e8f0", width=2)
        d.text((rx0 - 75, y - 13), str(v), font=font(19), fill="#475569")
    d.line((rx0, ry0, rx0, ry1), fill="#334155", width=3)
    d.line((rx0, ry1, rx1, ry1), fill="#334155", width=3)

    step_x = (rx1 - rx0 - 80) / (len(sc) - 1)
    pts_b, pts_p = [], []
    for i, item in enumerate(sc):
        px = rx0 + 40 + i * step_x
        yb = ry1 - (item["baseline_scans"] / max_s) * (ry1 - ry0)
        yp = ry1 - (item["pruned_steps"] / max_s) * (ry1 - ry0)
        pts_b.append((px, yb))
        pts_p.append((px, yp))
        text_center(d, (px - 50, ry1 + 14, px + 50, ry1 + 52), f"N={item['rule_count']}", font(19), "#0f172a")

    d.line(pts_b, fill="#f59e0b", width=5)
    d.line(pts_p, fill="#2563eb", width=5)
    for (px, yb), item in zip(pts_b, sc):
        d.ellipse((px - 8, yb - 8, px + 8, yb + 8), fill="#f59e0b")
        text_center(d, (px - 45, yb - 36, px + 45, yb - 10), str(item["baseline_scans"]), font(17, True), "#92400e")
    for (px, yp), item in zip(pts_p, sc):
        d.ellipse((px - 8, yp - 8, px + 8, yp + 8), fill="#2563eb")
        text_center(d, (px - 45, yp - 36, px + 45, yp - 10), str(item["pruned_steps"]), font(17, True), "#1e3a8a")

    d.rectangle((1050, 748, 1078, 770), fill="#f59e0b")
    d.text((1088, 745), "基线全表扫描步数", font=font(20), fill="#1e293b")
    d.rectangle((1330, 748, 1358, 770), fill="#2563eb")
    d.text((1368, 745), "支持集剪枝步数（常数级）", font=font(20), fill="#1e293b")

    out = FIG_DIR / "fig5_zadeh_scaling.png"
    img.resize((W // 2, H // 2), Image.Resampling.LANCZOS).save(out)
    return out


def main() -> None:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    with RES_PATH.open("r", encoding="utf-8") as f:
        data = json.load(f)
    paths = [
        make_fig1_architecture(data),
        make_fig2_lowres_rag(data),
        make_fig3_brand_kcurve(data),
        make_fig4_kg_search(data),
        make_fig5_zadeh_scaling(data),
    ]
    for p in paths:
        print("Generated:", p)


if __name__ == "__main__":
    main()
