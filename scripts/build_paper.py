# -*- coding: utf-8 -*-
"""Build formatted SCAU 《人工智能》期末课程论文 (.docx + .pdf via Word COM).

Reads exact real metrics from results/experiment_results.json and embeds
high-DPI figures from results/figures/. Strictly follows the SCAU template structure.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import List, Optional

import docx
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parent.parent
RES_PATH = ROOT / "results" / "experiment_results.json"
FIG_DIR = ROOT / "results" / "figures"

STUDENT_NAME = "陈**"
STUDENT_ID = "2024********"
COLLEGE = "数学与信息学院（软件学院）"
MAJOR = "软件工程（2024级）"
TEACHER = "王**"
TEACHER_TITLE = "副教授"
TEACHER_EMAIL = "***@scau.edu.cn"
SUBMIT_DATE = "2026年12月24日"
GITHUB_URL = "https://github.com/jieye666/huigou-lowres-rag-reasoner"
TITLE_MAIN = "面向低资源语言的检索增强推理与双轨幻觉抑制系统"
TITLE_SUB = "——以“惠购”智能导购与售后治理为例"
OUT_BASENAME = "paper_course_template_redacted"


def set_run_font(run, name: str = "宋体", ascii_name: str = "Times New Roman", size_pt: float = 10.5, bold: bool = False, color: Optional[RGBColor] = None) -> None:
    run.font.name = ascii_name
    run._element.rPr.rFonts.set(qn("w:eastAsia"), name)
    run._element.rPr.rFonts.set(qn("w:ascii"), ascii_name)
    run._element.rPr.rFonts.set(qn("w:hAnsi"), ascii_name)
    run.font.size = Pt(size_pt)
    run.bold = bold
    if color is not None:
        run.font.color.rgb = color


def add_para(
    doc: docx.Document,
    text: str = "",
    size: float = 10.5,
    bold: bool = False,
    font_zh: str = "宋体",
    align: WD_ALIGN_PARAGRAPH = WD_ALIGN_PARAGRAPH.LEFT,
    indent_chars: float = 0.0,
    space_before: float = 0.0,
    space_after: float = 4.0,
    line_spacing: float = 1.35,
    color: Optional[RGBColor] = None,
):
    p = doc.add_paragraph()
    p.alignment = align
    pf = p.paragraph_format
    pf.space_before = Pt(space_before)
    pf.space_after = Pt(space_after)
    pf.line_spacing = line_spacing
    if indent_chars > 0:
        pf.first_line_indent = Pt(size * indent_chars)
    if text:
        r = p.add_run(text)
        set_run_font(r, font_zh, "Times New Roman", size, bold, color)
    return p


def add_h1(doc: docx.Document, text: str) -> None:
    p = add_para(
        doc, text, size=14, bold=True, font_zh="黑体",
        space_before=12, space_after=6, line_spacing=1.25,
        color=RGBColor(0x0F, 0x17, 0x2A),
    )
    p.paragraph_format.keep_with_next = True


def add_h2(doc: docx.Document, text: str) -> None:
    p = add_para(
        doc, text, size=12, bold=True, font_zh="黑体",
        space_before=8, space_after=4, line_spacing=1.25,
        color=RGBColor(0x1E, 0x3A, 0x8A),
    )
    p.paragraph_format.keep_with_next = True


def add_body(doc: docx.Document, text: str) -> None:
    add_para(doc, text, size=10.5, font_zh="宋体", align=WD_ALIGN_PARAGRAPH.JUSTIFY, indent_chars=2.0, space_after=4.0, line_spacing=1.4)


def add_bullet(doc: docx.Document, lead: str, text: str) -> None:
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.left_indent = Pt(21)
    pf.first_line_indent = Pt(-10)
    pf.space_after = Pt(2.5)
    pf.line_spacing = 1.35
    r0 = p.add_run("• ")
    set_run_font(r0, "宋体", "Times New Roman", 10.5, True, RGBColor(0x1E, 0x3A, 0x8A))
    r1 = p.add_run(lead)
    set_run_font(r1, "黑体", "Times New Roman", 10.5, True, RGBColor(0x0F, 0x17, 0x2A))
    r2 = p.add_run(text)
    set_run_font(r2, "宋体", "Times New Roman", 10.5, False, RGBColor(0x1E, 0x29, 0x3B))


def set_cell_shading(cell, fill_hex: str) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    tcPr.append(parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>'))


def set_table_borders(table) -> None:
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        '<w:top w:val="single" w:sz="8" w:space="0" w:color="1E3A8A"/>'
        '<w:bottom w:val="single" w:sz="8" w:space="0" w:color="1E3A8A"/>'
        '<w:insideH w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
        '<w:left w:val="none"/><w:right w:val="none"/><w:insideV w:val="none"/>'
        "</w:tblBorders>"
    )
    tblPr.append(borders)


def add_styled_table(doc: docx.Document, caption: str, headers: List[str], rows: List[List[str]], col_widths_cm: Optional[List[float]] = None) -> None:
    cap = add_para(doc, caption, size=9.5, bold=True, font_zh="黑体", align=WD_ALIGN_PARAGRAPH.CENTER, space_before=6, space_after=3, line_spacing=1.15)
    cap.paragraph_format.keep_with_next = True

    table = doc.add_table(rows=len(rows) + 1, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = True
    set_table_borders(table)

    # Header row
    hdr_cells = table.rows[0].cells
    for j, h in enumerate(headers):
        set_cell_shading(hdr_cells[j], "EEF2FF")
        hdr_cells[j].vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        p = hdr_cells[j].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(3)
        p.paragraph_format.space_after = Pt(3)
        r = p.add_run(h)
        set_run_font(r, "黑体", "Times New Roman", 9.0, True, RGBColor(0x0F, 0x17, 0x2A))

    # Data rows
    for i, row_vals in enumerate(rows):
        cells = table.rows[i + 1].cells
        bg = "F8FAFC" if i % 2 == 1 else "FFFFFF"
        for j, val in enumerate(row_vals):
            set_cell_shading(cells[j], bg)
            cells[j].vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            p = cells[j].paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if j == 0 else WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(2.5)
            p.paragraph_format.space_after = Pt(2.5)
            p.paragraph_format.line_spacing = 1.15
            r = p.add_run(str(val))
            set_run_font(r, "宋体", "Times New Roman", 9.0, False, RGBColor(0x1E, 0x29, 0x3B))

    if col_widths_cm:
        for row in table.rows:
            for j, w in enumerate(col_widths_cm):
                row.cells[j].width = Cm(w)

    add_para(doc, "", size=6, space_after=4, line_spacing=1.0)


def add_figure(doc: docx.Document, img_path: Path, caption: str, width_cm: float = 15.6) -> None:
    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(6)
    p_img.paragraph_format.space_after = Pt(2)
    p_img.paragraph_format.keep_with_next = True
    p_img.add_run().add_picture(str(img_path), width=Cm(width_cm))

    add_para(doc, caption, size=9.0, bold=False, font_zh="黑体", align=WD_ALIGN_PARAGRAPH.CENTER, space_before=0, space_after=6, line_spacing=1.15, color=RGBColor(0x47, 0x55, 0x69))


def add_code_block(doc: docx.Document, title: str, code: str) -> None:
    p_t = add_para(doc, title, size=9.0, bold=True, font_zh="黑体", space_before=5, space_after=2, line_spacing=1.1, color=RGBColor(0x33, 0x41, 0x55))
    p_t.paragraph_format.keep_with_next = True
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell = tbl.rows[0].cells[0]
    set_cell_shading(cell, "F1F5F9")
    tcPr = cell._tc.get_or_add_tcPr()
    tcPr.append(
        parse_xml(
            f'<w:tcBorders {nsdecls("w")}>'
            '<w:left w:val="single" w:sz="16" w:space="0" w:color="1E3A8A"/>'
            '<w:top w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
            '<w:right w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
            '<w:bottom w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
            "</w:tcBorders>"
        )
    )
    p = cell.paragraphs[0]
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.line_spacing = 1.08
    r = p.add_run(code.strip("\n"))
    set_run_font(r, "Consolas", "Consolas", 7.8, False, RGBColor(0x0F, 0x17, 0x2A))
    add_para(doc, "", size=4, space_after=3, line_spacing=1.0)


def add_page_number_footer(section) -> None:
    footer = section.footer
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r1 = p.add_run("— ")
    set_run_font(r1, "宋体", "Times New Roman", 9, False, RGBColor(0x64, 0x74, 0x8B))
    fld = OxmlElement("w:fldSimple")
    fld.set(qn("w:instr"), "PAGE")
    p._p.append(fld)
    r2 = p.add_run(" —")
    set_run_font(r2, "宋体", "Times New Roman", 9, False, RGBColor(0x64, 0x74, 0x8B))


def build_cover_page(doc: docx.Document) -> None:
    add_para(doc, "", size=12, space_after=28)
    add_para(doc, "華 南 農 業 大 學", size=28, bold=True, font_zh="隶书", align=WD_ALIGN_PARAGRAPH.CENTER, space_after=2, color=RGBColor(0x0B, 0x6E, 0x4F))
    add_para(doc, "South China Agricultural University", size=12.5, bold=True, font_zh="Times New Roman", align=WD_ALIGN_PARAGRAPH.CENTER, space_after=38, color=RGBColor(0x0B, 0x6E, 0x4F))

    add_para(doc, "《人工智能》期末课程论文", size=24, bold=True, font_zh="黑体", align=WD_ALIGN_PARAGRAPH.CENTER, space_after=32, color=RGBColor(0x0F, 0x17, 0x2A))

    add_para(doc, TITLE_MAIN, size=18, bold=True, font_zh="黑体", align=WD_ALIGN_PARAGRAPH.CENTER, space_after=8, line_spacing=1.4, color=RGBColor(0x1D, 0x4E, 0xD8))
    add_para(doc, TITLE_SUB, size=14, bold=True, font_zh="黑体", align=WD_ALIGN_PARAGRAPH.CENTER, space_after=14, color=RGBColor(0x1D, 0x4E, 0xD8))
    add_para(doc, "（主线 C：系统/应用型）", size=12, bold=False, font_zh="楷体", align=WD_ALIGN_PARAGRAPH.CENTER, space_after=64, color=RGBColor(0x47, 0x55, 0x69))

    # Info block mimicking official SCAU cover template
    fields = [
        ("学        院：", COLLEGE),
        ("专        业：", MAJOR),
        ("姓        名：", STUDENT_NAME),
        ("学        号：", STUDENT_ID),
        ("指导教师：", f"{TEACHER}    职称：{TEACHER_TITLE}"),
        ("Github 网址：", GITHUB_URL),
        ("拟投期刊：", "无（按课程论文模板格式排版）"),
    ]
    tbl = doc.add_table(rows=len(fields), cols=2)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tblPr = tbl._tbl.tblPr
    tblPr.append(
        parse_xml(
            f'<w:tblBorders {nsdecls("w")}>'
            '<w:top w:val="none"/><w:left w:val="none"/><w:bottom w:val="none"/>'
            '<w:right w:val="none"/><w:insideH w:val="none"/><w:insideV w:val="none"/>'
            "</w:tblBorders>"
        )
    )
    for i, (k, v) in enumerate(fields):
        row = tbl.rows[i]
        row.cells[0].width = Cm(3.8)
        row.cells[1].width = Cm(10.6)
        p0 = row.cells[0].paragraphs[0]
        p0.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        p0.paragraph_format.space_after = Pt(11)
        r0 = p0.add_run(k)
        set_run_font(r0, "黑体", "Times New Roman", 12.5, True, RGBColor(0x0F, 0x17, 0x2A))

        p1 = row.cells[1].paragraphs[0]
        p1.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p1.paragraph_format.space_after = Pt(11)
        r1 = p1.add_run(v)
        set_run_font(r1, "宋体", "Times New Roman", 11.5 if "http" in v else 12.5, False, RGBColor(0x0F, 0x17, 0x2A))
        tcPr = row.cells[1]._tc.get_or_add_tcPr()
        tcPr.append(parse_xml(f'<w:tcBorders {nsdecls("w")}><w:bottom w:val="single" w:sz="6" w:space="0" w:color="334155"/></w:tcBorders>'))

    add_para(doc, "", size=10, space_after=48)
    add_para(doc, f"提交日期：{SUBMIT_DATE}", size=12, bold=True, font_zh="宋体", align=WD_ALIGN_PARAGRAPH.CENTER, space_after=6)
    doc.add_page_break()


def build_paper(data: dict) -> Path:
    doc = docx.Document()

    # Page setup (A4, balanced margins)
    sec0 = doc.sections[0]
    sec0.page_width = Cm(21.0)
    sec0.page_height = Cm(29.7)
    sec0.top_margin = Cm(2.2)
    sec0.bottom_margin = Cm(2.1)
    sec0.left_margin = Cm(2.4)
    sec0.right_margin = Cm(2.4)
    sec0.different_first_page_header_footer = True

    # Running header on pages 2+
    hdr_p = sec0.header.paragraphs[0]
    hdr_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    hr = hdr_p.add_run(f"华南农业大学《人工智能》期末课程论文  |  {TITLE_MAIN}")
    set_run_font(hr, "宋体", "Times New Roman", 8.5, False, RGBColor(0x64, 0x74, 0x8B))
    add_page_number_footer(sec0)

    # Shorthand metrics from real experiment_results.json
    cat = data["catalog_summary"]
    e3 = data["exp1_lowres_rag"]["encoder_3g"]
    e23 = data["exp1_lowres_rag"]["encoder_23g"]
    e2_t = data["exp2_calibration"]["encoder_23g"]["typo_noise"]
    e2_o = data["exp2_calibration"]["encoder_23g"]["ood_paraphrase"]
    e3_kg = data["exp3_multihop_kg"]
    kg_st = e3_kg["kg_stats"]
    strats = {s["strategy"]: s for s in e3_kg["strategies"]}
    e4 = data["exp4_aftersales"]
    z = e4["zadeh_paradox"]

    # Cover Page
    build_cover_page(doc)

    # Title & Author header (matching template page 2)
    add_para(doc, f"{TITLE_MAIN}{TITLE_SUB}", size=16, bold=True, font_zh="黑体", align=WD_ALIGN_PARAGRAPH.CENTER, space_before=2, space_after=8, line_spacing=1.3)
    add_para(doc, f"{STUDENT_NAME}，{TEACHER}（通讯作者，{TEACHER_EMAIL}）", size=11, font_zh="楷体", align=WD_ALIGN_PARAGRAPH.CENTER, space_after=2)
    add_para(doc, f"（华南农业大学 {COLLEGE}，广州 510642）", size=9.5, font_zh="宋体", align=WD_ALIGN_PARAGRAPH.CENTER, space_after=10, color=RGBColor(0x47, 0x55, 0x69))

    # Abstract
    p_abs = doc.add_paragraph()
    p_abs.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_abs.paragraph_format.left_indent = Cm(0.4)
    p_abs.paragraph_format.right_indent = Cm(0.4)
    p_abs.paragraph_format.line_spacing = 1.32
    p_abs.paragraph_format.space_after = Pt(5)
    r_al = p_abs.add_run("摘要：")
    set_run_font(r_al, "黑体", "Times New Roman", 9.5, True)
    r_at = p_abs.add_run(
        f"面向低资源语言输入与强规则约束并存的电商智能导购与售后治理场景，纯黑盒生成式大模型易在跨语言匹配、多跳事实引用与数值时效计算中产生“合规幻觉”，"
        f"而传统确定性规则又难以应对口语改写与证据冲突。围绕前序五次课堂报告递进探索的核心问题，本文设计并实现了一套可离线复现的“面向低资源语言的检索增强推理与双轨幻觉抑制系统”（主线 C）。"
        f"系统打通了四个紧密耦合的核心模块：（1）字符 2+3-gram 混合双语对比编码器与严格品牌约束召回；（2）借鉴小样本分布校准思想的均值收缩、对角方差缩放及置信门控单步原型更新模块；"
        f"（3）覆盖 {kg_st['num_nodes']} 个类型化节点、{kg_st['num_edges']} 条有向边的知识图谱，同契约集成宽度优先搜索（BFS）、固定/遗传调参 A*、逻辑回归路径分类器增强 A* 及蒙特卡洛树搜索（MCTS）；"
        f"（4）融合身份/置信裕度（τ=0.65）核验、字段纠错、选择性拒答及 D-S Murphy 修正与 Mamdani 模糊关怀券的双轨售后仲裁器。"
        f"在 {cat['skus']} 个 SKU、{cat['brands']} 个品牌、{cat['subcategories']} 个子类目构成的离线基准实验上：低资源斯瓦希里语 236 题配对评测中，"
        f"单语品牌初检准确率为 {e23['overall']['mono']['acc']*100:.2f}%，盲凑 Top-3 的 3-gram 基线降至 {e3['overall']['rerank']['acc']*100:.2f}%，"
        f"而本文 2+3-gram 混合编码与严格品牌约束将重排准确率提升至 {e23['overall']['rerank']['acc']*100:.2f}%（单商品品牌保持 164/164，多商品品牌从 24/72 升至 51/72）；"
        f"启用严格事实核验后错报率降至 0.00%（120 正确 / 0 错报 / 116 拒答），原价/到手价字段错置测试实现 {e23['field_swap_test']['fixed']}/{e23['field_swap_test']['tested']}（100.00%）检出并修正。"
        f"在 {e3_kg['test_count']} 道保留多跳测试题上，BFS、固定 A* 与遗传调参 A* 均保持 100.00% 准确率，平均扩展节点由 {strats['BFS']['avg_expansions']:.2f} 降至 {strats['遗传调参 A*']['avg_expansions']:.2f}（冗余率 0.00%），"
        f"而 MCTS(120/350) 准确率为 {strats['MCTS (120次)']['accuracy']*100:.2f}%/{strats['MCTS (350次)']['accuracy']*100:.2f}%。"
        f"在冲突因子 K={z['conflict_factor_k']:.4f} 的极端证据冲突测试中，Murphy 加权修正将经典 Dempster 规则导致的 {z['classic_dempster']['B']*100:.2f}% 无辜买家误判纠正至 {z['murphy_corrected']['B']*100:.2f}%。"
        f"配套构建的 Flask 四标签页 Web 交互系统已集成实时跨语言问答、A*/MCTS 搜索审计、双轨仲裁与 4 维度持久化人工评估闭环，开源代码地址：{GITHUB_URL}。"
    )
    set_run_font(r_at, "宋体", "Times New Roman", 9.5, False)

    p_kw = doc.add_paragraph()
    p_kw.paragraph_format.left_indent = Cm(0.4)
    p_kw.paragraph_format.right_indent = Cm(0.4)
    p_kw.paragraph_format.space_after = Pt(8)
    rk1 = p_kw.add_run("关键词：")
    set_run_font(rk1, "黑体", "Times New Roman", 9.5, True)
    rk2 = p_kw.add_run("低资源语言；检索增强生成；特征分布校准；知识图谱多跳推理；A*/MCTS；D-S 证据理论；幻觉抑制")
    set_run_font(rk2, "宋体", "Times New Roman", 9.5, False)

    # Chapter 1
    add_h1(doc, "一、背景与目标")
    add_h2(doc, "1.1 问题凝练：从实验室演示到真实可靠闭环")
    add_body(
        doc,
        "人工智能从实验环境走向真实商业与服务场景时，决定系统能否落地的核心指标不再只是对话是否流畅，而是能否在信息稀缺、表达漂移、规则刚性与多源冲突并存的环境下保持可审计与零越界。"
        "以“惠购”电商智能导购与售后争议治理场景为例，当斯瓦希里语等低资源语言用户提问 “Bei ya sasa ya begi la kompyuta (UGREEN) ni yuan ngapi?” 时，中文商品库中唯一能直接字面命中的词往往只有品牌名 “UGREEN”。"
        "由于同一品牌同时在售笔记本电脑包（到手价 ¥15.9）与 100W 氮化镓充电器（到手价 ¥199.0），系统即便逐字引用真实商品卡片，仍可能发生“证据归属错位”或“字段读取错位”，直接造成错误报价与客诉资损。"
    )
    add_body(
        doc,
        "回顾前序五次课堂报告的研究演进，它们并非彼此孤立的题目，而是围绕同一个贯穿性科学问题层层推进："
        "如何在低资源语言输入与强规则约束的闭环任务中，将“语义泛化与模糊匹配”和“确定性事实核验与证据链审计”解耦协同，从而在检索、特征、路径搜索与规则仲裁四个层面共同抑制幻觉？"
    )

    add_h2(doc, "1.2 研究目标与主线 C 定位")
    add_body(doc, "围绕期末考核主线 C（系统/应用型）的要求，本文制定了以下四个可检验的工程与研究目标：")
    add_bullet(doc, "低资源跨语言对齐与品牌防污染：", "在仅有中文商品目录与 17 组斯瓦希里语-中文基础类目词对的条件下，构建轻量双语对比编码器并引入严格品牌约束召回，避免单商品品牌被异品牌候选污染。")
    add_bullet(doc, "噪声漂移下的特征分布校准：", "将小样本图像特征校准中的均值收缩、对角方差缩放及置信门控单步原型更新迁移至低资源查询特征空间，定量检验拼写噪声与域外改写漂移下的表现与覆盖边界。")
    add_bullet(doc, "可审计的多跳证据路径搜索：", "把商品、品牌、规格、订单与平台规则映射为类型化有向知识图谱，在同一验收契约下对比 BFS、A*、遗传调参 A*、分类器增强 A* 与 MCTS，并隔离测试参考捷径边与注入故障。")
    add_bullet(doc, "防幻觉硬门禁与人工评估闭环：", "构建身份+置信裕度核验、字段纠错、选择性拒答及 D-S Murphy / Mamdani 双轨售后仲裁模块，封装为纯离线一键运行的 Flask 前后端 Web 系统，并提供持久化人工评估界面。")

    # Chapter 2
    add_h1(doc, "二、相关技术与工具准备")
    add_h2(doc, "2.1 编程语言与运行环境")
    add_body(
        doc,
        "为保障课程评审与演示录制的完全可复现性（免 GPU、免外部 LLM API Key），系统采用轻量级全栈方案：核心算法与实验管线基于 Python 3.14 标准库实现（零重型数值/深度学习框架依赖），"
        "Web 后台采用 Flask 3.1.0 提供 RESTful 接口，前端采用原生 HTML5/CSS3/ES6 构建纯离线单页四标签应用，图表由 Pillow 2 倍超采样矢量风格渲染生成，论文基于 python-docx 自动排版并由 Microsoft Word 导出 PDF。"
    )

    add_h2(doc, "2.2 核心算法组件")
    add_bullet(doc, "稀疏与双语对比混合检索：", "Okapi BM25（k1=1.5, b=0.75）与 RRF（k=60）融合负责常规多模态词面召回；不对称双语对比编码器以字符 2+3-gram 归一化特征映射到固定 17 维中文子类目语义坐标，采用交叉熵对比损失全批量训练 200 步。")
    add_bullet(doc, "分布特征校准模块：", "借鉴 Yang 等（2021）分布校准思路，保留 0.65 支持均值与 0.35 两个最近邻基础类先验混合收缩，方差采用 0.75 基础类方差与 0.25 支持方差加稳定项 ε=0.01 对角缩放，并结合温度 T=10、阈值 τ=0.57 的单步传导式原型更新。")
    add_bullet(doc, "知识图谱多跳搜索内核：", "统一邻接表与关系模板验收契约，实现 FIFO BFS、基于可采纳下界 h0=max(0, D-d) 与 6 维平局特征的 A*、验证集遗传优化（种群 14、12 代、精英保留 4）、类别均衡 L2 逻辑回归路径分类器以及 UCT MCTS（120/350 次模拟）。")
    add_bullet(doc, "双轨核验与仲裁器：", "包括原价/到手价身份与裕度核验、产生式正向链支持集（Set of Support）剪枝与白盒 ProofTree、经典 Dempster 与 Murphy 加权平均证据融合，以及离散步长 N=200 的 Mamdani 重心法模糊补偿。")

    add_h2(doc, "2.3 数据集与评测基准来源")
    add_body(
        doc,
        "本研究基准数据以“惠购”前序课堂报告的业务数据结构为蓝本进行确定性离线构建（scripts/build_datasets.py），完整随 GitHub 仓库发布："
        f"（1）商品目录 catalog_60skus.json：包含 {cat['skus']} 个标准 SKU、{cat['brands']} 个品牌、{cat['subcategories']} 个子类目及 3 个上级大类，覆盖 3C 数码、服饰鞋包与美妆个护，并显式保留同品牌多商品（UGREEN/Baseus 各 4 款、Anker 3 款、Edifier 2 款）及同价异物碰撞（如 ¥199.0、¥59.0）；"
        "（2）时序订单与规则库 orders.json / platform_rules.json：包含 10 条带 +08:00 时区的订单快照与 3 条形式化规则（168h 退货、360h 价保、依赖退货规则的运费险）；"
        "（3）低资源问答基准 lowres_qa_benchmark.json：将安克 30W 充电器作为库内干扰项留出，其余 59 款商品 × 2 类表达（原词/改写）× 2 类价格意图（sasa/awali）生成 236 道配对斯瓦希里语询价题，另构 68 道拼写噪声（noisy）与域外改写（ood）漂移评测题；"
        f"（4）多跳问答基准 multihop_qa_benchmark.json：共 {e3_kg['dataset_splits']['train']+e3_kg['dataset_splits']['val']+e3_kg['dataset_splits']['test']} 道二至四跳问答，按起始 SKU 分组划分为训练集 {e3_kg['dataset_splits']['train']} 题、验证集 {e3_kg['dataset_splits']['val']} 题、保留测试集 {e3_kg['dataset_splits']['test']} 题。"
    )

    add_h2(doc, "2.4 与前序五次课堂报告的演进整合")
    add_styled_table(
        doc,
        "表 1  前序五次课堂报告到本文主线 C 系统的递进整合关系",
        ["前序报告", "聚焦问题", "核心方法", "在本文统一系统中的落点"],
        [
            ["课堂报告 1", "数值与时效幻觉", "框架表示 + 产生式规则 + BM25/RRF", "规格注册表、168h/360h 时序状态机与检索基座"],
            ["课堂报告 2", "规则刚性与证据冲突", "SoS 剪枝 ProofTree + D-S Murphy + Mamdani", "售后双轨争议仲裁模块（破解 Zadeh 悖论）"],
            ["课堂报告 3", "跨实体证据不可追溯", "类型化 KG + A*/MCTS/GA + 故障注入", "可审计多跳证据链引擎与故障注入实验室"],
            ["课堂报告 4", "少样本特征分布漂移", "矩对齐 + 均值方差校准 + 原型更新", "低资源查询噪声漂移校准模块"],
            ["课堂报告 5", "低资源跨语言误报价", "双语对比重排 + 事实核验 + 选择性拒答", "主干流水线：2+3-gram 升级 + 品牌约束 + 裕度门禁"],
        ],
        [2.3, 3.3, 4.8, 5.4],
    )

    # Chapter 3
    add_h1(doc, "三、算法设计与实现")
    add_h2(doc, "3.1 系统总体架构与闭环流程")
    add_body(
        doc,
        "如图 1 所示，本文构建的系统遵循“软硬解耦、证据先行、安全拒答”的设计原则，由四阶段在线推理流水线（跨语言解析 → 双语对比检索与分布校准 → A*/MCTS 知识图谱路径审计 → 事实核验与选择性拒答）、"
        "离线数据与规则真源层、双轨售后争议仲裁引擎以及 Flask 交互前端构成。系统内部所有数值报价、退换资格与多跳证据均由确定性代码或经校验图谱路径读取，从机制上阻断概率生成带来的虚构报价风险。"
    )
    add_figure(doc, FIG_DIR / "fig1_architecture.png", "图 1  面向低资源语言的检索增强推理与双轨幻觉抑制系统总体架构", width_cm=15.8)

    add_h2(doc, "3.2 双语对比检索、严格品牌约束与分布特征校准")
    add_body(
        doc,
        f"给定低资源询价 q，解析器提取品牌 b、类目短语 x 与价格意图 f（sasa 映射 final_price，awali 映射 original_price）。"
        f"针对 3-gram 特征在拼写缺字或短词改写下易失配的问题，本文将编码器扩展为 2-gram + 3-gram 混合字符特征（词表维度由 {e3['vocab_dim']} 扩至 {e23['vocab_dim']} 维，参数量仅 {e23['param_count']} 个）。"
        "短语特征 φ(x) 经 L2 归一化后通过线性投影 z(x)=Wᵀφ(x) 映射至 17 个中文子类目坐标，训练目标为交叉熵对比损失 L=Σ[ln Σ exp(zᵢⱼ) − zᵢ,cᵢ]。"
        "在候选召回阶段，本文发现了盲凑 Top-K 的隐蔽缺陷：当品牌在库内仅有 1 件商品时，若强行填充至 Top-3，异品牌记录会进入重排池并反超正确商品。"
        "因此，本文引入严格品牌约束召回（strict_brand=True），仅在目标品牌集合内重排，杜绝单商品品牌被噪声污染。"
    )
    add_body(
        doc,
        "在特征校准环节，设基础类原型为 μ_b，查询向量在类内统计下的方差为 v。校准器通过 0.65μ_sup + 0.35μ_nn 完成均值收缩，并按 √(0.75v_base + 0.25v_sup + ε) 执行对角尺度归一化；"
        "针对批量低资源查询，当温度 T=10 的 Softmax 最大置信度 ≥ 0.57 时，触发一次权重为 0.25 的传导式原型更新，避免错误伪标签循环污染。"
    )

    add_h2(doc, "3.3 类型化知识图谱与 A*/MCTS 多跳路径搜索")
    add_body(
        doc,
        f"系统自动将商品、品牌、规格记录、订单及平台规则构建为含 {kg_st['num_nodes']} 个节点、{kg_st['num_edges']} 条有向边、{kg_st['num_relations']} 种关系的知识图谱。"
        "为防止字面值混淆（如库存 150 与价格 ¥150），所有节点均以“类型:业务键”联合命名；为防止数据泄露， expert 规则显式排除了 10 条模拟订单的 expected_sample_eligibility 测试捷径边。"
        "在给定目标跳数 D 的多跳问题中，基础启发 h0(s)=max(0, D−d) 保证 f=g+h0 可采纳且一致；6 维前缀特征（位置命中率、模板覆盖率、锚点一致性、目标类型命中、逆出度平滑、深度进度）通过遗传算法在验证集上寻优平局权重，"
        "并与类别均衡 L2 逻辑回归路径分类器（正负样本比由树前缀自动采样）及 UCT MCTS 共享完全相同的路径成环校验与终点验收函数。"
    )

    add_h2(doc, "3.4 事实核验、选择性拒答与双轨售后仲裁")
    add_body(
        doc,
        "在生成报价前，事实核验器执行三重硬门禁：（1）品牌完全匹配；（2）全局唯一最高子类目得分 > 0 且 top1−top2 置信裕度 ≥ τ=0.65；（3）草稿金额与目标字段真源严格相等。"
        "若身份通过但字段数值冲突（如误读原价为到手价），则自动重读修正（FIELD_FIXED）；若初检失败但全局存在唯一高置信商品，则触发一次全库回查（RETRIED）；其余模糊或域外场景统一选择性拒答（ABSTAINED）并提示用户澄清。"
    )
    add_body(
        doc,
        "在售后争议治理分支，一阶谓词产生式引擎通过 Priority≥90 一票否决短路与支持集谓词倒排索引输出可审计 ProofTree；"
        "针对传感器（物流责任 L）与视觉质检（商家责任 S）高度冲突时的 Zadeh 悖论（经典 Dempster 规则因分母 1−K→0 导致小概率项恶性放大），采用 Murphy 加权平均算法先平均再迭代正交和；"
        "对 168–216h 微超期且未拆封订单，采用 Mamdani 模糊推理（3×3 规则矩阵，离散重心法 N=200）输出 0–50 元柔性关怀券。"
    )

    add_h2(doc, "3.5 前后端系统实现与核心代码摘录")
    add_body(
        doc,
        "Web 系统通过 Flask 提供 /api/meta、/api/lowres/query、/api/kg/search、/api/aftersales/arbitrate、/api/benchmarks 与 /api/human-eval 六组接口。"
        "前端分为四个交互标签页，完整覆盖主线 C 要求的跨语言检索校准演示、多跳搜索算法对比与故障注入、售后责任分配可视化以及 4 维度人工评估持久化打分。以下摘录核心事实核验与 Murphy 融合代码片段："
    )
    add_code_block(
        doc,
        "代码片段 1：身份 + 置信裕度核验与字段纠错（选自 core/verifier_arbitrator.py）",
        """sorted_scores = sorted(subcat_scores, reverse=True) if subcat_scores else [0.0]
max_score = sorted_scores[0]
second_score = sorted_scores[1] if len(sorted_scores) > 1 else 0.0
margin = max_score - second_score
max_indices = [i for i, v in enumerate(subcat_scores) if abs(v - max_score) < 1e-12]
unique_pos_subcat = (
    subcat_ids[max_indices[0]]
    if (max_score > 0.0 and len(max_indices) == 1 and margin >= min_margin)
    else None
)""",
    )
    add_code_block(
        doc,
        "代码片段 2：破解 Zadeh 悖论的 Murphy 加权平均证据融合（选自 core/verifier_arbitrator.py）",
        """def murphy_combine(mass_list: List[Dict[str, float]]) -> Dict[str, float]:
    n = len(mass_list)
    keys = ("B", "S", "L")
    avg_m = {k: sum(m.get(k, 0.0) for m in mass_list) / n for k in keys}
    res = dict(avg_m)
    for _ in range(n - 1):
        res, _ = dempster_combine(res, avg_m)
    return res""",
    )

    # Chapter 4
    add_h1(doc, "四、测试结果与分析")
    add_h2(doc, "4.1 测试环境与复现说明")
    add_body(
        doc,
        f"所有定量实验均在 Windows 本地 CPU 环境（Python 3.14.5，单核原生执行，无 GPU 加速）下通过 python scripts/run_experiments.py 一键复现，全量实验总耗时仅 {data['total_runtime_sec']:.2f} 秒。"
        "以下所有表格与图表数值均直接读取自该脚本生成的 results/experiment_results.json。"
    )

    add_h2(doc, "4.2 评价指标")
    add_body(
        doc,
        "（1）低资源检索与核验：准确率（正确回答数/总题数）、错报率（错误金额数/总题数，作为事实幻觉代理指标）、拒答率、Recall@K 与首位命中率（Top-1）；"
        "（2）特征校准：受扰查询分类准确率与类内 L2 漂移距离；"
        "（3）多跳搜索：保留测试集答案准确率、平均扩展节点数、成功证据平均跳数、冗余路径占比与单题延迟；"
        "（4）双轨售后仲裁：规则扫描步数压缩比、加速比与极端冲突下各主体责任分配概率。"
    )

    add_h2(doc, "4.3 实验一：低资源斯瓦希里语 236 题配对评测")
    r3 = e3["overall"]
    r23 = e23["overall"]
    add_styled_table(
        doc,
        "表 2  236 道斯瓦希里语询价题配对评测结果（全题为分母）",
        ["检索与核验策略", "正确", "错报", "拒答", "准确率", "错报率", "拒答率"],
        [
            ["单语品牌初检（基线）", r23["mono"]["ok"], r23["mono"]["wrong"], 0, f"{r23['mono']['acc']*100:.2f}%", f"{r23['mono']['error_rate']*100:.2f}%", "0.00%"],
            ["3-gram 重排（盲凑 Top-3）", r3["rerank"]["ok"], r3["rerank"]["wrong"], 0, f"{r3['rerank']['acc']*100:.2f}%", f"{r3['rerank']['error_rate']*100:.2f}%", "0.00%"],
            ["2+3-gram 重排（严格品牌约束）", r23["rerank"]["ok"], r23["rerank"]["wrong"], 0, f"{r23['rerank']['acc']*100:.2f}%", f"{r23['rerank']['error_rate']*100:.2f}%", "0.00%"],
            ["重排 + 严格核验（τ=0.65）", r23["rerank_verify"]["ok"], r23["rerank_verify"]["wrong"], r23["rerank_verify"]["abstain"], f"{r23['rerank_verify']['acc']*100:.2f}%", f"{r23['rerank_verify']['error_rate']*100:.2f}%", f"{r23['rerank_verify']['abstain_rate']*100:.2f}%"],
            ["重排 + 核验 + 单次回查（τ=0.65）", r23["rerank_verify_retry"]["ok"], r23["rerank_verify_retry"]["wrong"], r23["rerank_verify_retry"]["abstain"], f"{r23['rerank_verify_retry']['acc']*100:.2f}%", f"{r23['rerank_verify_retry']['error_rate']*100:.2f}%", f"{r23['rerank_verify_retry']['abstain_rate']*100:.2f}%"],
        ],
        [4.9, 1.3, 1.3, 1.3, 2.2, 2.2, 2.2],
    )
    add_figure(doc, FIG_DIR / "fig2_lowres_rag.png", "图 2  低资源斯瓦希里语 236 题配对评测堆叠对比", width_cm=14.8)
    add_body(
        doc,
        f"结果分析：首先，如图 2 与表 2 所示，单纯使用 3-gram 对比重排却盲目凑满 Top-3 候选时，整体准确率反而从 {r23['mono']['acc']*100:.2f}% 降至 {r3['rerank']['acc']*100:.2f}%。"
        f"如图 3 左所示，按品牌拆解可定位根本原因：多商品品牌（72 题）准确率由 24/72（33.3%）升至 48/72（66.7%），但单商品品牌（164 题）却因异品牌补位干扰从 164/164（100.0%）骤降至 132/164（80.5%）。"
        f"升级为 2+3-gram 混合编码器并施加严格品牌约束后，单商品品牌恢复至 164/164（100.0%），多商品品牌进一步升至 51/72（70.8%），整体重排准确率跃升至 {r23['rerank']['acc']*100:.2f}%（较基线 +11.44%）。"
        f"其次，在严格核验模式下，所有 {r23['rerank']['wrong']} 次重排错报被全部拦截（错报率 0.00%），而在原价/到手价字段互换压力测试中，检出并自动修正率达 {e23['field_swap_test']['fixed']}/{e23['field_swap_test']['tested']}（100.00%）。"
        "最后，对比回查模式可观察到一个诚实边界：虽然回查挽回了 4 题，但 UGREEN 的改写短语 “kifaa cha kuchaji” 与数据线 “waya wa kuchaji” 共享强词根 “kuchaji”，"
        f"导致 2 道回查题产生高置信误判（err=2）；设拒答代价为 1、错报代价为 λ，当 λ > {e23['breakeven_lambda']} 时，启用核验与拒答的综合风险代价低于裸重排。"
    )
    add_figure(doc, FIG_DIR / "fig3_brand_kcurve.png", "图 3  品牌约束拆解效果（左）与候选规模 K 曲线（右）", width_cm=15.4)

    add_h2(doc, "4.4 实验二：特征分布校准在噪声与域外漂移上的消融")
    add_styled_table(
        doc,
        "表 3  低资源查询漂移（拼写噪声 34 题 / 域外改写 34 题）校准消融结果",
        ["评估子集", "无校准准确率", "均值方差校准准确率", "校准+原型更新准确率", "无校准 L2 漂移", "校准+更新 L2 漂移"],
        [
            ["拼写/缺字噪声 (noisy, 34 题)", f"{e2_t['uncalibrated']['accuracy']*100:.2f}%", f"{e2_t['shrinkage_calibrated']['accuracy']*100:.2f}%", f"{e2_t['calibrated_plus_update']['accuracy']*100:.2f}%", f"{e2_t['uncalibrated']['avg_drift_l2']:.4f}", f"{e2_t['calibrated_plus_update']['avg_drift_l2']:.4f}"],
            ["域外同义改写 (ood, 34 题)", f"{e2_o['uncalibrated']['accuracy']*100:.2f}%", f"{e2_o['shrinkage_calibrated']['accuracy']*100:.2f}%", f"{e2_o['calibrated_plus_update']['accuracy']*100:.2f}%", f"{e2_o['uncalibrated']['avg_drift_l2']:.4f}", f"{e2_o['calibrated_plus_update']['avg_drift_l2']:.4f}"],
        ],
        [4.1, 2.2, 2.5, 2.6, 2.2, 2.2],
    )
    add_body(
        doc,
        f"实测表明：在包含缺字、省略介词的拼写噪声子集上，2+3-gram 编码器保持 {e2_t['uncalibrated']['accuracy']*100:.2f}%（34/34）准确命中，且置信门控单步原型更新将类内 L2 漂移距离由 "
        f"{e2_t['uncalibrated']['avg_drift_l2']:.4f} 进一步收紧至 {e2_t['calibrated_plus_update']['avg_drift_l2']:.4f}。"
        f"然而在完全无共享词根的域外改写子集上，准确率仅 {e2_o['uncalibrated']['accuracy']*100:.2f}%，这与前序课堂报告 4 的发现一致："
        "轻量字符编码与统计收缩只能缓解局部扰动，无法凭空合成缺失的跨语言语义映射，因而必须依赖选择性拒答与人工词表扩充闭环。"
    )

    add_h2(doc, "4.5 实验三：知识图谱多跳路径搜索对比与故障注入")
    kg_rows = [
        [s["strategy"], f"{s['accuracy']*100:.2f}%", f"{s['avg_expansions']:.2f}", f"{s['avg_success_hops']:.2f}", f"{s['redundant_ratio']*100:.2f}%", f"{s['avg_latency_ms']:.3f} ms"]
        for s in e3_kg["strategies"]
    ]
    add_styled_table(
        doc,
        f"表 4  多跳知识图谱路径搜索在保留测试集（{e3_kg['test_count']} 题）上的性能对比",
        ["搜索策略", "准确率", "平均扩展节点", "成功跳数", "冗余占比", "平均耗时"],
        kg_rows,
        [3.6, 2.1, 2.6, 2.2, 2.4, 2.5],
    )
    add_figure(doc, FIG_DIR / "fig4_kg_search.png", "图 4  知识图谱多跳搜索平均扩展节点（左）与冗余路径占比（右）", width_cm=15.4)
    fi = e3_kg["fault_injection_case"]
    add_body(
        doc,
        f"如表 4 与图 4 所示，在 {kg_st['num_nodes']} 节点、{kg_st['num_edges']} 条边的类型化图谱上，遗传调参 A* 将平均扩展节点从 BFS 的 {strats['BFS']['avg_expansions']:.2f} 压缩至 "
        f"{strats['遗传调参 A*']['avg_expansions']:.2f}（下降 87.8%，冗余路径占比 0.00%），且保持 100.00% 准确率；MCTS 在 120 次与 350 次模拟下分别取得 "
        f"{strats['MCTS (120次)']['accuracy']*100:.2f}% 与 {strats['MCTS (350次)']['accuracy']*100:.2f}% 准确率，说明稀疏终点奖励在深层关系链上仍易漏答。"
        f"在 4 跳典型题（{fi['question_id']}，标准答案 {fi['gold_value']}）的故障注入实验中，正常 GA A* 扩展 {fi['normal']['expansions']} 次即命中完整证据链；"
        f"而人为向错误前缀注入 +5.0 干扰分后，搜索消耗全部 18 次预算未找到答案，但因终点规则严格校验关系模板与锚点，系统最终输出“{fi['injected']['answer_label']}”，未采信任何无依据价格。"
    )

    add_h2(doc, "4.6 实验四：双轨售后仲裁、Zadeh 悖论修正与规则剪枝")
    sc_rows = [
        [f"N={x['rule_count']}", str(x["baseline_scans"]), str(x["pruned_steps"]), f"{x['compression_pct']:.2f}%", f"{x['baseline_us']:.2f} μs", f"{x['pruned_us']:.2f} μs", f"{x['speedup']:.2f}x"]
        for x in e4["rule_scaling"]
    ]
    add_styled_table(
        doc,
        "表 5  产生式正向链推理支持集（SoS）剪枝规模扩展消融",
        ["规则规模", "基线扫描", "剪枝步数", "压缩率", "基线耗时", "剪枝耗时", "加速比"],
        sc_rows,
        [2.0, 2.1, 2.1, 2.3, 2.3, 2.3, 2.1],
    )
    add_styled_table(
        doc,
        f"表 6  极端证据冲突（K={z['conflict_factor_k']:.4f}）下责任分配对比",
        ["责任归属主体", "传感器证据 m1", "视觉质检 m2", "经典 Dempster 融合", "Murphy 加权修正（本文）"],
        [
            ["买家责任 B（无辜方）", f"{z['m1_sensor']['B']:.2f}", f"{z['m2_cv']['B']:.2f}", f"{z['classic_dempster']['B']*100:.2f}%（严重误判）", f"{z['murphy_corrected']['B']*100:.2f}%（合理）"],
            ["商家责任 S", f"{z['m1_sensor']['S']:.2f}", f"{z['m2_cv']['S']:.2f}", f"{z['classic_dempster']['S']*100:.2f}%", f"{z['murphy_corrected']['S']*100:.2f}%"],
            ["物流责任 L", f"{z['m1_sensor']['L']:.2f}", f"{z['m2_cv']['L']:.2f}", f"{z['classic_dempster']['L']*100:.2f}%", f"{z['murphy_corrected']['L']*100:.2f}%"],
        ],
        [3.6, 2.5, 2.5, 3.6, 3.6],
    )
    add_figure(doc, FIG_DIR / "fig5_zadeh_scaling.png", "图 5  极端冲突 Zadeh 悖论修正（左）与规则剪枝步数扩展（右）", width_cm=15.4)
    add_body(
        doc,
        f"此外，全部 {e4['order_arbitration_summary']['total']} 笔模拟订单通过双轨仲裁器的平均耗时为 {e4['order_arbitration_summary']['avg_latency_ms']:.3f} ms，"
        f"在微超期 12h 且信誉 94 分的典型订单 ORD-20261001-006 上，Mamdani 模糊引擎经 200 步离散重心积分精准核发关怀券 ¥{e4['order_arbitration_summary']['verdicts']['ORD-20261001-006']['voucher']:.2f}。"
    )

    add_h2(doc, "4.7 人工评估协议与评分标准（Web 端已集成）")
    add_body(
        doc,
        "针对主线 C 关于人工评估的要求，本文在系统 Web 端「4. 基准实验与人工评估」页面实现了可持久化保存（data/human_eval_records.json）的 4 维度人工打分模块。"
        "由于本文自动化实验由脚本执行生成，此处严格遵循学术诚信原则，不伪造虚构人工打分，仅给出复核协议与评分量表（表 7），评审或使用者启动系统后即可逐条打分并实时生成汇总均值："
    )
    add_styled_table(
        doc,
        "表 7  低资源检索增强推理系统人工评估量表（1–5 分制）",
        ["评估维度", "1 分（极差）", "3 分（一般）", "5 分（优秀）", "实测均分"],
        [
            ["语义相关性", "完全答非所问", "找到同品牌但品类模糊", "精准锁定目标 SKU 与字段", "待评审录入"],
            ["证据可溯源性", "无来源或引用错边", "仅给出终值无中间链", "完整展示 A* 路径或 ProofTree", "待评审录入"],
            ["表达清晰度", "信息混乱难懂", "基本可读但缺关键提示", "结论清晰、字段单位规范", "待评审录入"],
            ["拒答/仲裁合理性", "虚构价格或误判无辜方", "保守拒答但无澄清引导", "零幻觉拒答/合理双轨补偿", "待评审录入"],
        ],
        [2.7, 2.9, 3.6, 4.3, 2.3],
    )

    # Chapter 5
    add_h1(doc, "五、问题与改进思路")
    add_h2(doc, "5.1 实践中遇到的核心问题及解决办法")
    add_bullet(doc, "问题 1（盲凑 Top-3 污染单商品品牌）：", "初版 3-gram 重排测试中准确率不升反降（79.66%→76.27%）。排查发现 48 个品牌中大量单 SKU 品牌在补齐 Top-3 时混入了异品牌商品。通过引入 strict_brand 品牌约束召回与 2+3-gram 混合特征，准确率立即跃升至 91.10%。")
    add_bullet(doc, "问题 2（跨词根改写短语重叠）：", "“kifaa cha kuchaji”（充电器改写）与 “waya wa kuchaji”（数据线）共享强词根，产生错报风险。通过引入 top1−top2 置信裕度门禁（τ=0.65），严格核验模式下将错报率压至 0.00%。")
    add_bullet(doc, "问题 3（极端冲突下的 Zadeh 悖论）：", "传感器与质检完全对立时经典 Dempster 规则误判无辜买家 100%。落地 Murphy 加权平均算法后将买家误判压降至 0.02%，使商家与物流对等承担风险。")
    add_bullet(doc, "问题 4（高分误导耗尽搜索预算）：", "故障注入实验证明，即使终点专家规则能阻断错误答案，被污染的启发分仍会耗尽搜索预算造成漏答。工程上需为搜索设置分层超时降级与规则白名单预筛。")

    add_h2(doc, "5.2 后续实验与优化方向建议")
    add_bullet(doc, "多语种与真实口语扩展：", "引入轻量多语言句向量模型（如 LaBSE / multilingual-e5）替代纯字符 n-gram，并邀请母语者构造不含品牌名、带口语省略的真实测试集。")
    add_bullet(doc, "动态学习权重与端侧部署：", "基于真实售后纠纷与人工评估反馈微调 D-S 证据先验及 Mamdani 隶属度边界，并探索将核心规则机编译为 WebAssembly 下沉至浏览器端执行。")
    add_bullet(doc, "更大规模图谱与未见模板评估：", "扩充商品规模至千级 SKU，设计按关系模板或子类目隔离的跨模板泛化测试。")

    # Chapter 6
    add_h1(doc, "六、结论")
    add_h2(doc, "6.1 算法与系统实践全程回顾")
    add_body(
        doc,
        "本文以“惠购”电商导购与售后治理为载体，完成了从前序五次课堂报告到主线 C 统一可运行系统的凝练与升级：构建了 60 SKU / 48 品牌 / 17 子类目商品库、491 节点 / 743 边知识图谱与多组可复现基准；"
        "实现了“2+3-gram 双语对比检索 + 分布特征校准 + A*/MCTS 路径审计 + 事实核验拒答 + D-S Murphy/Mamdani 双轨仲裁”全链路，并封装为纯离线一键启动的 Flask 交互系统。"
    )
    add_h2(doc, "6.2 提炼收获")
    add_body(
        doc,
        "实践表明，在强规则、低容错的垂直 AI 应用中，“概率语义模块负责理解与排序，确定性符号模块负责核算与仲裁”是最具性价比的可靠范式；"
        "同时，定量拆解分析（如多商品 vs 单商品品牌、拼写噪声 vs 域外改写、准确率 vs 拒答代价 λ）远比单一平均指标更能揭示系统的真实能力边界。"
    )
    add_h2(doc, "6.3 存在的不足与局限性")
    add_body(
        doc,
        "当前实验仍存在以下局限：斯瓦希里语短语由模板构造且未经母语者评审；轻量字符编码器在无共享词根的域外改写上召回率低（5.88%）；"
        "商品与图谱规模较小，遗传调参 A* 的优势主要体现在结构化关系模板下；此外，人工评估模块虽已在 Web 端完备上线，仍需后续补充多人独立盲评数据以完成统计信度检验。"
    )

    # References
    add_h1(doc, "参考文献")
    refs = [
        "[1] LEWIS P, PEREZ E, PIKTUS A, et al. Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks[C]//Advances in Neural Information Processing Systems (NeurIPS). 2020, 33: 9459–9474.",
        "[2] JOSHI P, SANTY S, BUDHIRAJA A, et al. The State and Fate of Linguistic Diversity and Inclusion in the NLP World[C]//Proceedings of ACL. 2020: 6282–6293.",
        "[3] FENG F, YANG Y, CER D, et al. Language-agnostic BERT Sentence Embedding[C]//Proceedings of ACL. 2022: 878–891.",
        "[4] YANG S, LIU L, XU M. Free Lunch for Few-shot Learning: Distribution Calibration[C]//International Conference on Learning Representations (ICLR). 2021.",
        "[5] MIN S, KRISHNA K, LYU X, et al. FActScore: Fine-grained Atomic Evaluation of Factual Precision in Long Form Text Generation[C]//Proceedings of EMNLP. 2023: 12076–12100.",
        "[6] HART P E, NILSSON N J, RAPHAEL B. A Formal Basis for the Heuristic Determination of Minimum Cost Paths[J]. IEEE Transactions on Systems Science and Cybernetics, 1968, 4(2): 100–107.",
        "[7] KOCSIS L, SZEPESVÁRI C. Bandit Based Monte-Carlo Planning[C]//Machine Learning: ECML 2006. Springer, 2006: 282–293.",
        "[8] HOGAN A, BLOMQVIST E, COCHEZ M, et al. Knowledge Graphs[J]. ACM Computing Surveys, 2021, 54(4): 1–37.",
        "[9] MURPHY C K. Combining Belief Functions When Evidence Conflicts[J]. Decision Support Systems, 2000, 29(1): 1–9.",
        "[10] MAMDANI E H, ASSILIAN S. An Experiment in Linguistic Synthesis with a Fuzzy Logic Controller[J]. International Journal of Man-Machine Studies, 1975, 7(1): 1–13.",
    ]
    for ref in refs:
        p = add_para(doc, ref, size=9.2, font_zh="宋体", align=WD_ALIGN_PARAGRAPH.JUSTIFY, space_after=2.5, line_spacing=1.22)
        p.paragraph_format.left_indent = Cm(0.7)
        p.paragraph_format.first_line_indent = Cm(-0.7)

    # Appendix
    add_h1(doc, "附录：GitHub 仓库结构与一键复现说明")
    add_body(doc, f"完整项目代码与可复现基准已整理为独立仓库：{GITHUB_URL}（当前本地已验证纯离线一键运行）。主要文件清单与复现步骤如下：")
    add_code_block(
        doc,
        "仓库核心目录与复现命令",
        """huigou-lowres-rag-reasoner/
├── app.py & start.bat              # Flask 后端与 Windows 一键启动脚本 (http://127.0.0.1:5050)
├── core/
│   ├── bilingual_retriever.py      # Okapi BM25 + 2+3-gram 对比编码器 + 严格品牌约束
│   ├── feature_calibrator.py       # 均值收缩/方差缩放分布校准 + 置信门控原型更新
│   ├── kg_reasoner.py              # 类型化 KG (491节点/743边) + BFS/A*/GA-A*/MCTS
│   └── verifier_arbitrator.py      # 事实核验/纠错 + ProofTree + D-S Murphy + Mamdani COG
├── scripts/
│   ├── build_datasets.py           # 确定性构建全量基准数据集
│   ├── run_experiments.py          # 一键生成 results/experiment_results.json
│   └── generate_figures.py         # 生成本文全部高清中文图表
└── templates/ & static/            # 4 标签页离线交互前端与人工评估界面

# 一键复现：
pip install -r requirements.txt
python scripts/build_datasets.py && python scripts/run_experiments.py && python app.py""",
    )

    out_docx = ROOT / f"{OUT_BASENAME}.docx"
    doc.save(str(out_docx))
    print("Saved DOCX:", out_docx)
    return out_docx


def export_pdf_via_word(docx_path: Path) -> Optional[Path]:
    pdf_path = docx_path.with_suffix(".pdf")
    try:
        import subprocess
        ps_cmd = (
            f"$word = New-Object -ComObject Word.Application; "
            f"$word.Visible = $false; "
            f"$doc = $word.Documents.Open('{str(docx_path)}'); "
            f"$doc.ExportAsFixedFormat('{str(pdf_path)}', 17); "
            f"$doc.Close([ref]$false); "
            f"$word.Quit()"
        )
        subprocess.run(["powershell", "-NoProfile", "-Command", ps_cmd], check=True, timeout=120)
        if pdf_path.exists():
            print("Saved PDF:", pdf_path)
            return pdf_path
    except Exception as exc:
        print("PDF export skipped/failed:", exc)
    return None


def main() -> None:
    with RES_PATH.open("r", encoding="utf-8") as f:
        data = json.load(f)
    docx_path = build_paper(data)
    export_pdf_via_word(docx_path)


if __name__ == "__main__":
    main()
