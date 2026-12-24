# -*- coding: utf-8 -*-
"""Build authentic 《中文信息学报》 (PKU Core Journal, TP category) two-column manuscript.

Output:
- paper_journal_layout_redacted.docx
- paper_journal_layout_redacted.pdf

Strict journal submission conventions:
- A4 page, top/bottom 2.0 cm, left/right 1.8 cm
- Full-width header block: Chinese title, authors, affiliation, third-person abstract,
  semicolon keywords, CLC TP391; TP18, doc code A, parallel English title/authors/
  affiliation/abstract/keywords, and submission/GitHub metadata
- Continuous section break -> TRUE two-column body (gutter 0.72 cm)
- Single-column crisp figures + full-width section breaks for wide tables/architecture diagram
- Authentic three-line tables (三线表) with bilingual Chinese + English captions
- GB/T 7714-2015 references + author biography block
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import List, Optional

import docx
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor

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
SUBMIT_DATE = "2026-12-24"
GITHUB_URL = "https://github.com/jieye666/huigou-lowres-rag-reasoner"

ZH_TITLE = "面向低资源语言的检索增强推理与双轨幻觉抑制"
EN_TITLE = "Retrieval-Augmented Reasoning and Dual-Track Hallucination Suppression for Low-Resource Languages"
OUT_BASENAME = "paper_journal_layout_redacted"


def set_run_font(
    run,
    zh: str = "宋体",
    en: str = "Times New Roman",
    size: float = 9.0,
    bold: bool = False,
    italic: bool = False,
    color: Optional[RGBColor] = None,
) -> None:
    run.font.name = en
    rPr = run._element.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.insert(0, rFonts)
    rFonts.set(qn("w:eastAsia"), zh)
    rFonts.set(qn("w:ascii"), en)
    rFonts.set(qn("w:hAnsi"), en)
    run.font.size = Pt(size)
    # SimHei (黑体) already carries heavy stroke weight; avoid Word faux-bold thickening
    run.bold = False if zh == "黑体" else bold
    run.italic = italic
    if color is not None:
        run.font.color.rgb = color


def add_p(
    doc: docx.Document,
    text: str = "",
    size: float = 9.0,
    zh: str = "宋体",
    en: str = "Times New Roman",
    bold: bool = False,
    italic: bool = False,
    align: WD_ALIGN_PARAGRAPH = WD_ALIGN_PARAGRAPH.LEFT,
    indent_pt: float = 0.0,
    before: float = 0.0,
    after: float = 2.0,
    line_pt: Optional[float] = 13.0,
    color: Optional[RGBColor] = None,
):
    p = doc.add_paragraph()
    p.alignment = align
    pf = p.paragraph_format
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    if line_pt is not None:
        pf.line_spacing = Pt(line_pt)
    if indent_pt:
        pf.first_line_indent = Pt(indent_pt)
    if text:
        r = p.add_run(text)
        set_run_font(r, zh, en, size, bold, italic, color)
    return p


def add_rule(doc: docx.Document, color: str = "334155", sz: str = "6", after: float = 4.0) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(after)
    p.paragraph_format.line_spacing = Pt(2)
    pPr = p._p.get_or_add_pPr()
    pPr.append(
        parse_xml(
            f'<w:pBdr {nsdecls("w")}>'
            f'<w:bottom w:val="single" w:sz="{sz}" w:space="1" w:color="{color}"/>'
            "</w:pBdr>"
        )
    )


def set_cols(section, num: int, space_twips: int = 410) -> None:
    sectPr = section._sectPr
    old = sectPr.find(qn("w:cols"))
    if old is not None:
        sectPr.remove(old)
    cols = parse_xml(f'<w:cols {nsdecls("w")} w:num="{num}" w:space="{space_twips}"/>')
    sectPr.append(cols)


def configure_margins(section) -> None:
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(2.0)
    section.bottom_margin = Cm(1.9)
    section.left_margin = Cm(1.8)
    section.right_margin = Cm(1.8)
    section.header_distance = Cm(1.0)
    section.footer_distance = Cm(1.0)


def add_h1(doc: docx.Document, text: str) -> None:
    p = add_p(doc, text, size=10.5, zh="黑体", bold=True, before=7.5, after=3.0, line_pt=14.0, color=RGBColor(0x0F, 0x17, 0x2A))
    p.paragraph_format.keep_with_next = True


def add_h2(doc: docx.Document, text: str) -> None:
    p = add_p(doc, text, size=9.2, zh="黑体", bold=True, before=4.5, after=1.8, line_pt=12.8, color=RGBColor(0x1E, 0x3A, 0x8A))
    p.paragraph_format.keep_with_next = True


def add_body(doc: docx.Document, text: str) -> None:
    add_p(doc, text, size=9.0, zh="宋体", align=WD_ALIGN_PARAGRAPH.JUSTIFY, indent_pt=18.0, before=0.0, after=1.5, line_pt=13.2)


def add_three_line_table(
    doc: docx.Document,
    cap_zh: str,
    cap_en: str,
    headers: List[str],
    rows: List[List[str]],
    col_widths_cm: List[float],
    font_size: float = 7.4,
) -> None:
    c1 = add_p(doc, cap_zh, size=8.0, zh="黑体", bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, before=5.0, after=0.5, line_pt=10.5)
    c1.paragraph_format.keep_with_next = True
    c2 = add_p(doc, cap_en, size=7.2, zh="Times New Roman", en="Times New Roman", align=WD_ALIGN_PARAGRAPH.CENTER, before=0.0, after=2.0, line_pt=9.5, color=RGBColor(0x33, 0x41, 0x55))
    c2.paragraph_format.keep_with_next = True

    table = doc.add_table(rows=len(rows) + 1, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False

    # Authentic Chinese journal three-line table borders (top 1.5pt, header bottom 0.75pt, bottom 1.5pt)
    tblPr = table._tbl.tblPr
    tblPr.append(
        parse_xml(
            f'<w:tblBorders {nsdecls("w")}>'
            '<w:top w:val="single" w:sz="12" w:space="0" w:color="0F172A"/>'
            '<w:bottom w:val="single" w:sz="12" w:space="0" w:color="0F172A"/>'
            '<w:left w:val="none"/><w:right w:val="none"/><w:insideH w:val="none"/><w:insideV w:val="none"/>'
            "</w:tblBorders>"
        )
    )
    tblLayout = parse_xml(f'<w:tblLayout {nsdecls("w")} w:type="fixed"/>')
    tblPr.append(tblLayout)

    # Set tblGrid widths
    tblGrid = table._tbl.tblGrid
    if tblGrid is not None:
        for child in list(tblGrid):
            tblGrid.remove(child)
        for w_cm in col_widths_cm:
            gc = OxmlElement("w:gridCol")
            gc.set(qn("w:w"), str(int(w_cm * 567)))
            tblGrid.append(gc)

    for j, h in enumerate(headers):
        cell = table.rows[0].cells[j]
        cell.width = Cm(col_widths_cm[j])
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        tcPr = cell._tc.get_or_add_tcPr()
        tcPr.append(parse_xml(f'<w:tcBorders {nsdecls("w")}><w:bottom w:val="single" w:sz="6" w:space="0" w:color="0F172A"/></w:tcBorders>'))
        tcPr.append(parse_xml(f'<w:tcMar {nsdecls("w")}><w:top w:w="45" w:type="dxa"/><w:bottom w:w="45" w:type="dxa"/><w:left w:w="45" w:type="dxa"/><w:right w:w="45" w:type="dxa"/></w:tcMar>'))
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = Pt(font_size + 2.2)
        r = p.add_run(h)
        set_run_font(r, "黑体", "Times New Roman", font_size, True)

    for i, vals in enumerate(rows):
        for j, v in enumerate(vals):
            cell = table.rows[i + 1].cells[j]
            cell.width = Cm(col_widths_cm[j])
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            tcPr = cell._tc.get_or_add_tcPr()
            tcPr.append(parse_xml(f'<w:tcMar {nsdecls("w")}><w:top w:w="35" w:type="dxa"/><w:bottom w:w="35" w:type="dxa"/><w:left w:w="45" w:type="dxa"/><w:right w:w="45" w:type="dxa"/></w:tcMar>'))
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if j == 0 else WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = Pt(font_size + 2.0)
            r = p.add_run(str(v))
            set_run_font(r, "宋体", "Times New Roman", font_size, False)

    add_p(doc, "", size=4, after=2.5, line_pt=4.0)


def add_figure_bilingual(doc: docx.Document, img_path: Path, cap_zh: str, cap_en: str, width_cm: float) -> None:
    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(4)
    p_img.paragraph_format.space_after = Pt(1.5)
    p_img.paragraph_format.keep_with_next = True
    p_img.add_run().add_picture(str(img_path), width=Cm(width_cm))

    c1 = add_p(doc, cap_zh, size=7.8, zh="黑体", align=WD_ALIGN_PARAGRAPH.CENTER, before=0, after=0.5, line_pt=10.0)
    c1.paragraph_format.keep_with_next = True
    add_p(doc, cap_en, size=7.0, zh="Times New Roman", en="Times New Roman", align=WD_ALIGN_PARAGRAPH.CENTER, before=0, after=4.0, line_pt=9.2, color=RGBColor(0x47, 0x55, 0x69))


def add_page_footer(section) -> None:
    p = section.footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r1 = p.add_run("— ")
    set_run_font(r1, "宋体", "Times New Roman", 8.0, False, color=RGBColor(0x64, 0x74, 0x8B))
    fld = OxmlElement("w:fldSimple")
    fld.set(qn("w:instr"), "PAGE")
    p._p.append(fld)
    r2 = p.add_run(" —")
    set_run_font(r2, "宋体", "Times New Roman", 8.0, False, color=RGBColor(0x64, 0x74, 0x8B))


def build_journal_doc(data: dict) -> Path:
    doc = docx.Document()
    s0 = doc.sections[0]
    configure_margins(s0)
    set_cols(s0, 1)
    s0.different_first_page_header_footer = True

    # Running header for pages 2+
    hdr = s0.header.paragraphs[0]
    hdr.alignment = WD_ALIGN_PARAGRAPH.CENTER
    hr = hdr.add_run("中文信息学报（公开脱敏排版稿）          陈**等：面向低资源语言的检索增强推理与双轨幻觉抑制")
    set_run_font(hr, "宋体", "Times New Roman", 7.8, False, color=RGBColor(0x47, 0x55, 0x69))
    pPr = hdr._p.get_or_add_pPr()
    pPr.append(parse_xml(f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="4" w:space="2" w:color="64748B"/></w:pBdr>'))
    add_page_footer(s0)

    # First-page journal masthead
    fp_p = s0.first_page_footer.paragraphs[0]
    fp_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    fr = fp_p.add_run("— 1 —")
    set_run_font(fr, "宋体", "Times New Roman", 8.0, False, color=RGBColor(0x64, 0x74, 0x8B))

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
    r3 = e3["overall"]
    r23 = e23["overall"]

    # Masthead bar (authentic Journal of Chinese Information Processing style)
    p_mh = doc.add_paragraph()
    p_mh.paragraph_format.space_before = Pt(0)
    p_mh.paragraph_format.space_after = Pt(2)
    p_mh.alignment = WD_ALIGN_PARAGRAPH.CENTER
    rm1 = p_mh.add_run("第 × 卷  第 × 期              ")
    set_run_font(rm1, "宋体", "Times New Roman", 8.0, False, color=RGBColor(0x33, 0x41, 0x55))
    rm2 = p_mh.add_run("中  文  信  息  学  报")
    set_run_font(rm2, "黑体", "Times New Roman", 11.0, True, color=RGBColor(0x0F, 0x17, 0x2A))
    rm3 = p_mh.add_run("              Vol. ×,  No. ×")
    set_run_font(rm3, "宋体", "Times New Roman", 8.0, False, color=RGBColor(0x33, 0x41, 0x55))
    add_p(doc, "2026 年 12 月          Journal of Chinese Information Processing          Dec., 2026", size=7.6, align=WD_ALIGN_PARAGRAPH.CENTER, after=2.0, line_pt=9.5, color=RGBColor(0x47, 0x55, 0x69))
    add_rule(doc, "0F172A", "10", after=8.0)

    # Article ID / Course note
    add_p(doc, "课程论文拟投核心期刊排版稿（依据《2019年版北大中文核心期刊目录（第八版）》TP 自动化技术、计算机技术类）", size=7.4, align=WD_ALIGN_PARAGRAPH.RIGHT, after=6.0, line_pt=9.0, color=RGBColor(0x64, 0x74, 0x8B))

    # Full-width Chinese Title & Authors
    add_p(doc, ZH_TITLE, size=17.5, zh="黑体", bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, before=4, after=5, line_pt=23.0, color=RGBColor(0x0F, 0x17, 0x2A))
    add_p(doc, f"{STUDENT_NAME}，{TEACHER}*", size=10.5, zh="楷体", align=WD_ALIGN_PARAGRAPH.CENTER, after=2, line_pt=14.0)
    add_p(doc, f"（华南农业大学 {COLLEGE}，广东 广州 510642）", size=8.3, zh="宋体", align=WD_ALIGN_PARAGRAPH.CENTER, after=8, line_pt=11.5, color=RGBColor(0x33, 0x41, 0x55))

    # Chinese Abstract (strictly third-person, no "本文"/"我们"!)
    pa = doc.add_paragraph()
    pa.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pa.paragraph_format.left_indent = Cm(0.55)
    pa.paragraph_format.right_indent = Cm(0.55)
    pa.paragraph_format.line_spacing = Pt(12.2)
    pa.paragraph_format.space_after = Pt(2.5)
    ra1 = pa.add_run("摘要：")
    set_run_font(ra1, "黑体", "Times New Roman", 8.5, True)
    ra2 = pa.add_run(
        f"面向低资源语言输入与强业务规则约束并存的电商导购与售后争议治理场景，黑盒生成式模型易在跨语言语义匹配、多跳证据归属及数值时效计算中诱发事实幻觉，而传统符号规则又难以适应口语改写与证据冲突。"
        f"针对上述问题，该研究设计并实现了一种检索增强推理与双轨幻觉抑制系统，集成四项协同机制：（1）字符 2+3-gram 混合双语对比编码与严格品牌约束召回；（2）均值收缩、对角方差缩放及置信门控单步原型更新的分布校准模块；"
        f"（3）基于 {kg_st['num_nodes']} 个类型化节点、{kg_st['num_edges']} 条有向边知识图谱的 BFS、固定/遗传调参 A*、逻辑回归路径分类器增强 A* 与 MCTS 同契约多跳路径审计；"
        f"（4）融合身份/置信裕度（τ=0.65）核验、字段纠错、选择性拒答及 D-S Murphy 修正与 Mamdani 模糊补偿的双轨仲裁器。"
        f"在 {cat['skus']} 个 SKU、{cat['brands']} 个品牌、{cat['subcategories']} 个子类目离线基准上的实验表明：斯瓦希里语 236 题配对评测中，2+3-gram 与严格品牌约束将重排准确率由单语基线的 {r23['mono']['acc']*100:.2f}% 提升至 {r23['rerank']['acc']*100:.2f}%（盲凑 Top-3 的 3-gram 基线为 {r3['rerank']['acc']*100:.2f}%），"
        f"启用严格核验后错报率降至 0.00%（120 正确 / 0 错报 / 116 拒答），字段错置测试检出纠错率达 100.00%（{e23['field_swap_test']['fixed']}/{e23['field_swap_test']['tested']}）；"
        f"{e3_kg['test_count']} 道保留多跳测试题上，遗传调参 A* 较 BFS 在保持 100.00% 准确率的同时将平均扩展节点由 {strats['BFS']['avg_expansions']:.2f} 压缩至 {strats['遗传调参 A*']['avg_expansions']:.2f}（冗余 0.00%）；"
        f"在极端冲突 K={z['conflict_factor_k']:.4f} 下，Murphy 加权修正将经典 Dempster 的 {z['classic_dempster']['B']*100:.2f}% 买家误判降至 {z['murphy_corrected']['B']*100:.2f}%。"
    )
    set_run_font(ra2, "宋体", "Times New Roman", 8.4, False)

    pk = add_p(doc, "", size=8.4, before=0, after=1.5, line_pt=11.5)
    pk.paragraph_format.left_indent = Cm(0.55)
    pk.paragraph_format.right_indent = Cm(0.55)
    rk1 = pk.add_run("关键词：")
    set_run_font(rk1, "黑体", "Times New Roman", 8.4, True)
    rk2 = pk.add_run("低资源语言；检索增强生成；特征分布校准；知识图谱多跳推理；A*/MCTS；幻觉抑制")
    set_run_font(rk2, "宋体", "Times New Roman", 8.4, False)

    pc = add_p(doc, "", size=8.2, before=0, after=7.0, line_pt=11.0)
    pc.paragraph_format.left_indent = Cm(0.55)
    rc1 = pc.add_run("中图分类号：")
    set_run_font(rc1, "黑体", "Times New Roman", 8.2, True)
    rc2 = pc.add_run("TP391；TP18          ")
    set_run_font(rc2, "宋体", "Times New Roman", 8.2, False)
    rc3 = pc.add_run("文献标识码：")
    set_run_font(rc3, "黑体", "Times New Roman", 8.2, True)
    rc4 = pc.add_run("A          ")
    set_run_font(rc4, "宋体", "Times New Roman", 8.2, False)
    rc5 = pc.add_run("学号：")
    set_run_font(rc5, "黑体", "Times New Roman", 8.2, True)
    rc6 = pc.add_run(STUDENT_ID)
    set_run_font(rc6, "宋体", "Times New Roman", 8.2, False)

    # Parallel English Title, Authors, Affiliation, Abstract & Keywords
    add_p(doc, EN_TITLE, size=12.0, zh="Times New Roman", en="Times New Roman", bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, before=2, after=3, line_pt=15.0)
    add_p(doc, "CHEN Z**, WANG M**", size=9.2, zh="Times New Roman", en="Times New Roman", align=WD_ALIGN_PARAGRAPH.CENTER, after=1.5, line_pt=11.5)
    add_p(doc, "(College of Mathematics and Informatics (College of Software Engineering), South China Agricultural University, Guangzhou 510642, China)", size=7.8, zh="Times New Roman", en="Times New Roman", italic=True, align=WD_ALIGN_PARAGRAPH.CENTER, after=5, line_pt=10.5, color=RGBColor(0x33, 0x41, 0x55))

    pe = doc.add_paragraph()
    pe.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pe.paragraph_format.left_indent = Cm(0.55)
    pe.paragraph_format.right_indent = Cm(0.55)
    pe.paragraph_format.line_spacing = Pt(10.8)
    pe.paragraph_format.space_after = Pt(2.0)
    re1 = pe.add_run("Abstract: ")
    set_run_font(re1, "Times New Roman", "Times New Roman", 8.0, True)
    re2 = pe.add_run(
        f"In e-commerce shopping guidance and after-sales governance with low-resource language inputs and strict business rules, "
        f"black-box generative models suffer from cross-lingual misalignment, unverified multi-hop citations, and numerical/temporal hallucinations, "
        f"whereas purely symbolic rules fail under paraphrasing and conflicting evidence. "
        f"A retrieval-augmented reasoning and dual-track hallucination suppression system is presented, integrating four coupled components: "
        f"(1) a character 2+3-gram bilingual contrastive encoder with strict brand-constrained candidate pooling; "
        f"(2) a distribution calibration module combining base-class mean shrinkage, diagonal variance scaling, and confidence-gated single-step prototype updating; "
        f"(3) a typed knowledge graph ({kg_st['num_nodes']} nodes, {kg_st['num_edges']} directed edges) supporting unified-contract BFS, fixed/GA-tuned A*, classifier-augmented A*, and MCTS auditing; and "
        f"(4) a dual-track verifier-arbitrator coupling identity/margin gating (τ=0.65), deterministic field repair, selective abstention, Murphy-corrected D-S evidence fusion, and Mamdani fuzzy compensation. "
        f"Experiments on a reproducible {cat['skus']}-SKU, {cat['brands']}-brand benchmark show that on 236 paired Swahili pricing queries, "
        f"strict brand-constrained 2+3-gram reranking raises accuracy from {r23['mono']['acc']*100:.2f}% to {r23['rerank']['acc']*100:.2f}% (versus {r3['rerank']['acc']*100:.2f}% for naive top-3 3-gram padding), "
        f"while strict verification achieves 0.00% wrong-quote rate (120 correct, 0 wrong, 116 abstained) and 100.00% field-swap repair ({e23['field_swap_test']['fixed']}/{e23['field_swap_test']['tested']}). "
        f"On {e3_kg['test_count']} held-out multi-hop questions, GA-tuned A* retains 100.00% accuracy while cutting mean expansions from {strats['BFS']['avg_expansions']:.2f} (BFS) to {strats['遗传调参 A*']['avg_expansions']:.2f} (0.00% redundancy). "
        f"Under extreme conflict (K={z['conflict_factor_k']:.4f}), Murphy's correction reduces classic Dempster's innocent-buyer misattribution from {z['classic_dempster']['B']*100:.2f}% to {z['murphy_corrected']['B']*100:.2f}%."
    )
    set_run_font(re2, "Times New Roman", "Times New Roman", 7.9, False)

    pek = add_p(doc, "", size=7.9, after=4.0, line_pt=10.5)
    pek.paragraph_format.left_indent = Cm(0.55)
    pek.paragraph_format.right_indent = Cm(0.55)
    rek1 = pek.add_run("Key words: ")
    set_run_font(rek1, "Times New Roman", "Times New Roman", 7.9, True)
    rek2 = pek.add_run("low-resource language; retrieval-augmented generation; distribution calibration; multi-hop knowledge graph reasoning; A*/MCTS; hallucination suppression")
    set_run_font(rek2, "Times New Roman", "Times New Roman", 7.9, False)

    # Compact submission metadata strip (journal page-1 footnote style)
    add_rule(doc, "94A3B8", "4", after=2.5)
    add_p(
        doc,
        f"收稿日期：{SUBMIT_DATE}    通讯作者：{TEACHER}（{TEACHER_TITLE}，E-mail：{TEACHER_EMAIL}）    代码仓库：{GITHUB_URL}",
        size=7.4, align=WD_ALIGN_PARAGRAPH.LEFT, after=5.0, line_pt=10.0, color=RGBColor(0x33, 0x41, 0x55),
    )

    # === SECTION 2: TRUE TWO-COLUMN BODY ===
    s_body1 = doc.add_section(WD_SECTION.CONTINUOUS)
    configure_margins(s_body1)
    set_cols(s_body1, 2, space_twips=400)

    add_h1(doc, "1  引言")
    add_body(
        doc,
        "人工智能系统走出实验室、进入真实垂直业务场景时，系统可靠性不再仅由自然语言生成流畅度决定，而取决于其在低资源表达、强规则约束与多源证据冲突并存条件下的可审计性与安全边界。"
        "以“惠购”跨境与低资源电商智能导购及售后争议治理为例，当斯瓦希里语顾客询问“Bei ya sasa ya begi la kompyuta (UGREEN) ni yuan ngapi?”时，中文商品目录中唯一能字面匹配的词通常只有品牌名 UGREEN。"
        "若同一品牌同时销售笔记本电脑包（到手价 ¥15.9）与 100W 氮化镓充电器（到手价 ¥199.0），系统即便逐字引用真实卡片仍可能发生证据归属错位或原价/到手价字段错置，直接引发误报价风险。"
    )
    add_body(
        doc,
        "近年来，检索增强生成（RAG）[1]、多语言句向量对齐[2-3]、分布校准[4]与知识图谱推理[5]分别缓解了上述环节中的局部问题，但将其作为孤立模块堆叠难以构成端到端防幻觉闭环。"
        "该研究围绕一个贯穿性科学问题展开：如何在低资源语言输入与强规则约束的商业闭环中，解耦“概率语义匹配与排序”同“确定性事实核验与证据链审计”，并在检索、特征、路径搜索和仲裁四个层次协同抑制幻觉。"
        "主要贡献包括：（1）揭示盲凑 Top-K 对单商品品牌的噪声污染，提出 2+3-gram 混合双语对比编码与严格品牌约束召回；（2）将小样本分布校准迁移至低资源查询特征空间并定量刻画拼写噪声与域外改写边界；"
        "（3）在 491 节点、743 条边的类型化知识图谱上实现 BFS、A*、遗传调参 A*、分类器增强 A* 与 MCTS 同契约对比与故障注入防御；（4）整合 ProofTree、Murphy 修正 D-S 融合与 Mamdani 模糊补偿构建全离线 Flask 交互系统及人工评估闭环。"
    )

    add_h1(doc, "2  相关工作与数据建模")
    add_h2(doc, "2.1  低资源跨语言检索与事实核验")
    add_body(
        doc,
        "Joshi 等[2]指出不同语种在标注语料与评测资源上存在显著鸿沟。在平台仅掌握中文目录与少量双语类目词对的条件下，大规模多语言预训练模型难以低成本持续更新商品快照，而轻量不对称投影可将陌生短语映射到已维护的中文子类目坐标上。"
        "围绕幻觉评估，FActScore[6]将长文本拆解为可核验原子事实，这一思路可直接迁移为报价三元组（商品身份、价格字段、金额）的确定性核验与选择性拒答。"
    )
    add_h2(doc, "2.2  分布校准、知识图谱搜索与双轨仲裁")
    add_body(
        doc,
        "Yang 等[4]提出利用基础类统计迁移缓解少样本类别分布估计不足；A*[7]与 MCTS[8]分别通过可采纳启发与 UCT 探索处理图上多跳路径搜索。"
        "针对售后多源证据冲突，经典 Dempster 正交和在冲突因子 K→1 时会产生著名的 Zadeh 悖论，Murphy[9]提出的加权平均预处理可有效消除小概率项的病态放大；Mamdani 模糊推理[10]则适用于微超期场景下的柔性关怀量化。"
    )
    add_h2(doc, "2.3  基准数据与实验设置")
    add_body(
        doc,
        f"系统基准数据以“惠购”前序课堂研究 schema 为蓝本离线确定性构建：（1）商品目录含 {cat['skus']} 个 SKU、{cat['brands']} 个品牌、{cat['subcategories']} 个子类目与 3 个上级大类，覆盖 3C、服饰与美妆，保留多商品品牌硬负例及同价异物碰撞；"
        "（2）10 条带 +08:00 时区的订单快照与 3 条形式化规则（168h 退货、360h 价保、运费险）；"
        "（3）留出安克 30W 充电器作为库内干扰项，构造 236 道配对斯瓦希里语询价题（原词/改写各 118 题，sasa/awali 各半）及 68 道拼写噪声（noisy）/域外改写（ood）漂移题；"
        f"（4）构建 {e3_kg['dataset_splits']['train']+e3_kg['dataset_splits']['val']+e3_kg['dataset_splits']['test']} 道二至四跳问答，按起始 SKU 划分为训练 {e3_kg['dataset_splits']['train']}、验证 {e3_kg['dataset_splits']['val']}、测试 {e3_kg['dataset_splits']['test']} 题。"
    )

    add_h1(doc, "3  双轨系统设计与核心算法")
    add_body(
        doc,
        "系统遵循“软硬解耦、证据先行、安全拒答”原则，由四阶段在线推理管线、数据与规则真源层、双轨售后仲裁引擎及 Flask 四标签交互前端构成，整体架构如图 1 所示。"
    )

    # Full-width section break for crisp readable architecture diagram
    s_fig1 = doc.add_section(WD_SECTION.CONTINUOUS)
    configure_margins(s_fig1)
    set_cols(s_fig1, 1)
    add_figure_bilingual(
        doc,
        FIG_DIR / "fig1_architecture.png",
        "图 1  面向低资源语言的检索增强推理与双轨幻觉抑制系统总体架构",
        "Fig. 1  Overall architecture of the low-resource RAG reasoning and dual-track hallucination suppression system",
        width_cm=16.8,
    )

    # Back to two columns
    s_body2 = doc.add_section(WD_SECTION.CONTINUOUS)
    configure_margins(s_body2)
    set_cols(s_body2, 2, space_twips=400)

    add_h2(doc, "3.1  双语对比检索与严格品牌约束")
    add_body(
        doc,
        f"查询解析器从低资源文本中提取品牌 b、类目短语 x 与价格意图 f。为增强对缺字与短词改写的鲁棒性，编码器采用字符 2-gram 与 3-gram 混合归一化特征 φ(x)（词表 {e23['vocab_dim']} 维，较纯 3-gram 的 {e3['vocab_dim']} 维扩充 74.5%，参数量 {e23['param_count']} 个），"
        "通过线性投影 z(x)=Wᵀφ(x) 映射至 17 维中文子类目语义坐标，并以交叉熵对比损失 L=Σ[ln Σ exp(zᵢⱼ)−zᵢ,cᵢ] 全批量训练 200 步。"
        "针对单商品品牌在盲凑 Top-K 召回时混入异品牌记录的隐患，设计 strict_brand=True 品牌约束召回策略：当库内存在精确匹配品牌时仅在该品牌集合内重排。"
    )
    add_h2(doc, "3.2  查询特征分布校准与原型更新")
    add_body(
        doc,
        "校准器在 17 维投影空间中以基础类原型为先验，按 0.65μ_sup + 0.35μ_nn 执行均值收缩（μ_nn 为两个最近邻基础类均值），以 √(0.75v_base + 0.25v_sup + ε)（ε=0.01）执行对角方差缩放；"
        "在批量漂移查询到达时，仅对温度 T=10 Softmax 最大置信度 ≥0.57 的样本按权重 0.25 执行一次传导式原型更新，抑制伪标签累积漂移。"
    )
    add_h2(doc, "3.3  类型化知识图谱与 A*/MCTS 审计")
    add_body(
        doc,
        f"图谱包含 {kg_st['num_nodes']} 个类型化节点、{kg_st['num_edges']} 条有向边及 {kg_st['num_relations']} 种关系，所有节点采用“类型:业务键”联合命名以防数值混淆，并由专家规则显式隔离 10 条模拟订单测试捷径边。"
        "在固定跳数 D 任务中，基础启发 h0(s)=max(0,D−d) 保证可采纳性；6 维前缀特征（位置命中率、模板覆盖率、锚点一致性、目标类型、逆出度平滑、深度进度）通过验证集遗传算法（种群 14、12 代、精英 4）寻优平局权重。"
        "BFS、固定 A*、遗传调参 A*、L2 逻辑回归路径分类器增强 A* 与 UCT MCTS（120/350 次模拟）共享完全相同的路径成环校验与终点模板验收函数。"
    )
    add_h2(doc, "3.4  事实核验、选择性拒答与双轨仲裁")
    add_body(
        doc,
        "报价输出前执行三重门禁：（1）品牌一致；（2）全局唯一正最高子类目且置信裕度 top1−top2 ≥ τ=0.65；（3）金额与目标字段真源严格相等。"
        "身份通过而数值冲突时重读真源修正（FIELD_FIXED）；初检失败但全局存在唯一高置信商品时执行单次回查（RETRIED）；其余情形选择性拒答（ABSTAINED）。"
        "售后争议分支以支持集（SoS）倒排索引与 Priority≥90 一票否决短路输出 ProofTree；对高度冲突证据采用 Murphy 加权平均正交和；对 168–216h 微超期未拆封订单采用离散重心法（N=200）Mamdani 模糊引擎输出 0–50 元关怀券。"
    )

    add_h1(doc, "4  实验结果与分析")
    add_h2(doc, "4.1  实验环境与评价指标")
    add_body(
        doc,
        f"全部定量实验在 Windows 本地 CPU（Python 3.14.5，单核原生执行，无 GPU）下通过 scripts/run_experiments.py 一键复现（总耗时 {data['total_runtime_sec']:.2f} s）。"
        "评价指标包括低资源询价准确率/错报率/拒答率、Recall@K 与 Top-1、漂移子集类内 L2 距离、保留多跳测试集准确率/平均扩展节点/冗余占比、规则剪枝压缩率及极端冲突责任分配概率。"
    )

    # Full-width Table 1 + Fig 2 for crisp readability
    s_exp1 = doc.add_section(WD_SECTION.CONTINUOUS)
    configure_margins(s_exp1)
    set_cols(s_exp1, 1)

    add_three_line_table(
        doc,
        "表 1  236 道斯瓦希里语询价题配对评测结果（全题为分母）",
        "Table 1  Paired evaluation results on 236 Swahili pricing queries",
        ["策略", "正确", "错报", "拒答", "准确率", "错报率", "拒答率"],
        [
            ["单语品牌初检（基线）", r23["mono"]["ok"], r23["mono"]["wrong"], 0, f"{r23['mono']['acc']*100:.2f}%", f"{r23['mono']['error_rate']*100:.2f}%", "0.00%"],
            ["3-gram 重排（盲凑 Top-3）", r3["rerank"]["ok"], r3["rerank"]["wrong"], 0, f"{r3['rerank']['acc']*100:.2f}%", f"{r3['rerank']['error_rate']*100:.2f}%", "0.00%"],
            ["2+3-gram 重排（严格品牌约束）", r23["rerank"]["ok"], r23["rerank"]["wrong"], 0, f"{r23['rerank']['acc']*100:.2f}%", f"{r23['rerank']['error_rate']*100:.2f}%", "0.00%"],
            ["重排 + 严格核验（τ=0.65）", r23["rerank_verify"]["ok"], r23["rerank_verify"]["wrong"], r23["rerank_verify"]["abstain"], f"{r23['rerank_verify']['acc']*100:.2f}%", f"{r23['rerank_verify']['error_rate']*100:.2f}%", f"{r23['rerank_verify']['abstain_rate']*100:.2f}%"],
            ["重排 + 核验 + 单次回查（τ=0.65）", r23["rerank_verify_retry"]["ok"], r23["rerank_verify_retry"]["wrong"], r23["rerank_verify_retry"]["abstain"], f"{r23['rerank_verify_retry']['acc']*100:.2f}%", f"{r23['rerank_verify_retry']['error_rate']*100:.2f}%", f"{r23['rerank_verify_retry']['abstain_rate']*100:.2f}%"],
        ],
        [5.6, 1.5, 1.5, 1.5, 2.4, 2.4, 2.4],
        font_size=7.8,
    )

    # Back to two columns for analysis + compact figures
    s_body3 = doc.add_section(WD_SECTION.CONTINUOUS)
    configure_margins(s_body3)
    set_cols(s_body3, 2, space_twips=400)

    add_h2(doc, "4.2  低资源检索与核验对比分析")
    add_body(
        doc,
        f"表 1 与图 2 揭示了一个关键工程现象：盲凑 Top-3 的 3-gram 重排使整体准确率从 {r23['mono']['acc']*100:.2f}% 降至 {r3['rerank']['acc']*100:.2f}%。"
        "拆解品牌类型后（图 3 左），多商品品牌（72 题）由 33.3% 升至 66.7%，但单商品品牌（164 题）却因异品牌补位干扰从 100.0% 降至 80.5%。"
        f"改用 2+3-gram 混合特征与严格品牌约束后，单商品品牌保持 100.0%（164/164），多商品品牌进一步升至 70.8%（51/72），整体准确率达 {r23['rerank']['acc']*100:.2f}%（较基线 +11.44%）。"
    )
    add_figure_bilingual(
        doc,
        FIG_DIR / "fig2_lowres_rag.png",
        "图 2  斯瓦希里语 236 题配对评测堆叠对比",
        "Fig. 2  Stacked comparison on 236 Swahili paired queries",
        width_cm=8.3,
    )
    add_body(
        doc,
        f"严格核验（τ=0.65）将错报率完全压降至 0.00%（120 正确 / 0 错报 / 116 拒答），并在原价/到手价字段互换压力测试中实现 {e23['field_swap_test']['fixed']}/{e23['field_swap_test']['tested']}（100.00%）检出纠错。"
        f"开启单次回查后挽回 4 题，但 UGREEN 的改写短语“kifaa cha kuchaji”与数据线“waya wa kuchaji”共享词根造成 2 次高置信误判；若令拒答代价为 1、错报代价为 λ，当 λ>{e23['breakeven_lambda']} 时核验拒答策略总代价低于裸重排。"
    )
    add_figure_bilingual(
        doc,
        FIG_DIR / "fig3_brand_kcurve.png",
        "图 3  品牌约束拆解（左）与候选规模 K 曲线（右）",
        "Fig. 3  Brand-type breakdown and Recall/Top-1 vs. K",
        width_cm=8.3,
    )

    add_h2(doc, "4.3  特征分布校准消融")
    add_three_line_table(
        doc,
        "表 2  噪声/域外漂移子集校准消融",
        "Table 2  Calibration ablation under drift subsets",
        ["子集(题数)", "无校准", "校准+更新", "L2漂移变化"],
        [
            ["拼写噪声(34)", f"{e2_t['uncalibrated']['accuracy']*100:.1f}%", f"{e2_t['calibrated_plus_update']['accuracy']*100:.1f}%", f"{e2_t['uncalibrated']['avg_drift_l2']:.3f}→{e2_t['calibrated_plus_update']['avg_drift_l2']:.3f}"],
            ["域外改写(34)", f"{e2_o['uncalibrated']['accuracy']*100:.1f}%", f"{e2_o['calibrated_plus_update']['accuracy']*100:.1f}%", f"{e2_o['uncalibrated']['avg_drift_l2']:.3f}→{e2_o['calibrated_plus_update']['avg_drift_l2']:.3f}"],
        ],
        [2.2, 1.5, 1.7, 2.9],
        font_size=7.0,
    )
    add_body(
        doc,
        "表 2 表明：在拼写缺字噪声上，2+3-gram 保持 100.0% 命中且置信门控原型更新进一步收紧了类内特征漂移；"
        "而在无共享词根的域外改写上准确率仅 5.9%，证明统计校准难以凭空合成缺失语义，必须结合选择性拒答与人工词表迭代。"
    )

    add_h2(doc, "4.4  多跳知识图谱路径搜索与故障注入")
    kg_rows = [
        [s["strategy"].replace(" ", ""), f"{s['accuracy']*100:.1f}%", f"{s['avg_expansions']:.2f}", f"{s['redundant_ratio']*100:.1f}%"]
        for s in e3_kg["strategies"]
    ]
    add_three_line_table(
        doc,
        f"表 3  多跳搜索在测试集（{e3_kg['test_count']} 题）上的性能",
        "Table 3  Multi-hop KG search on held-out test set",
        ["策略", "准确率", "平均扩展", "冗余率"],
        kg_rows,
        [2.8, 1.7, 1.9, 1.9],
        font_size=7.0,
    )
    add_figure_bilingual(
        doc,
        FIG_DIR / "fig4_kg_search.png",
        "图 4  多跳搜索平均扩展节点与冗余占比对比",
        "Fig. 4  Mean expansions and redundant ratio across searchers",
        width_cm=8.3,
    )
    fi = e3_kg["fault_injection_case"]
    add_body(
        doc,
        f"遗传调参 A* 将平均扩展节点从 BFS 的 {strats['BFS']['avg_expansions']:.2f} 降至 {strats['遗传调参 A*']['avg_expansions']:.2f}（降幅 87.8%，冗余率 0.0%）；"
        f"MCTS(120/350) 准确率为 {strats['MCTS (120次)']['accuracy']*100:.1f}%/{strats['MCTS (350次)']['accuracy']*100:.1f}%，反映出稀疏奖励在深层路径上的局限。"
        f"在 4 跳故障注入实验（{fi['question_id']}）中，向错误分支注入 +5.0 分会耗尽 18 次预算导致漏答，但终点规则严格拦截，未输出任何无依据价格。"
    )

    add_h2(doc, "4.5  双轨仲裁、Zadeh 悖论与规则剪枝")
    sc_rows = [
        [f"N={x['rule_count']}", str(x["baseline_scans"]), str(x["pruned_steps"]), f"{x['compression_pct']:.1f}%"]
        for x in e4["rule_scaling"]
    ]
    add_three_line_table(
        doc,
        "表 4  产生式规则支持集剪枝扩展消融",
        "Table 4  Rule-base scaling ablation with SoS pruning",
        ["规模", "基线扫描", "剪枝步数", "压缩率"],
        sc_rows,
        [1.9, 2.2, 2.1, 2.1],
        font_size=7.0,
    )
    add_three_line_table(
        doc,
        f"表 5  极端冲突（K={z['conflict_factor_k']:.4f}）责任融合对比",
        "Table 5  Responsibility fusion under extreme conflict",
        ["主体", "传感器", "视觉质检", "Dempster", "Murphy"],
        [
            ["买家 B", f"{z['m1_sensor']['B']:.2f}", f"{z['m2_cv']['B']:.2f}", f"{z['classic_dempster']['B']*100:.1f}%", f"{z['murphy_corrected']['B']*100:.2f}%"],
            ["商家 S", f"{z['m1_sensor']['S']:.2f}", f"{z['m2_cv']['S']:.2f}", f"{z['classic_dempster']['S']*100:.1f}%", f"{z['murphy_corrected']['S']*100:.2f}%"],
            ["物流 L", f"{z['m1_sensor']['L']:.2f}", f"{z['m2_cv']['L']:.2f}", f"{z['classic_dempster']['L']*100:.1f}%", f"{z['murphy_corrected']['L']*100:.2f}%"],
        ],
        [1.4, 1.5, 1.7, 1.8, 1.9],
        font_size=6.9,
    )
    add_figure_bilingual(
        doc,
        FIG_DIR / "fig5_zadeh_scaling.png",
        "图 5  Zadeh 悖论修正与规则支持集剪枝",
        "Fig. 5  Zadeh paradox resolution and SoS pruning",
        width_cm=8.3,
    )
    add_body(
        doc,
        f"全部 {e4['order_arbitration_summary']['total']} 笔订单平均仲裁耗时仅 {e4['order_arbitration_summary']['avg_latency_ms']:.3f} ms；"
        f"微超期 12h 订单 ORD-20261001-006 经 Mamdani 重心积分自动核发关怀券 ¥{e4['order_arbitration_summary']['verdicts']['ORD-20261001-006']['voucher']:.2f}。"
    )

    add_h2(doc, "4.6  系统实现与人工评估协议")
    add_body(
        doc,
        "系统已封装为 4 标签页离线 Flask Web 应用并附带 55 s 实录演示视频（均已开源至 GitHub 仓库）。"
        "人工评估模块已在前端内置相关性、证据可溯源性、表达清晰度与拒答/仲裁合理性 4 项 1–5 分制量表并持久化存储至 data/human_eval_records.json，遵循学术诚信原则，待独立评审人员录入后自动汇总均值，不在自动实验稿中填入虚构评分。"
    )

    add_h1(doc, "5  问题讨论与改进方向")
    add_body(
        doc,
        "研究过程中暴露并解决了四类核心工程问题：（1）盲凑 Top-K 污染单商品品牌，经严格品牌约束修复；"
        "（2）跨词根改写短语重叠引发错报，经置信裕度门禁压制至 0.00%；（3）极端证据冲突引发 Zadeh 悖论，经 Murphy 加权平均修正；"
        "（4）故障注入高分耗尽搜索预算，提示生产系统需配备分层超时降级。后续工作将引入轻量多语言句向量模型、母语者独立盲测集及千级 SKU 跨模板图谱泛化实验。"
    )

    add_h1(doc, "6  结语")
    add_body(
        doc,
        "围绕低资源电商导购与售后治理场景，该研究打通了“跨语言对比检索—分布特征校准—A*/MCTS 图谱路径审计—事实核验拒答—双轨争议仲裁”的完整防幻觉闭环。"
        "定量消融证实，将概率语义理解与确定性规则核算严格解耦，并以拆解指标（品牌类型、噪声/域外、风险代价 λ）刻画能力边界，能够为垂直领域可信 AI 系统提供兼具准确性、可解释性与可复现性的工程范式。"
    )

    # GB/T 7714-2015 References
    add_h1(doc, "参考文献")
    refs = [
        "[1] LEWIS P, PEREZ E, PIKTUS A, et al. Retrieval-augmented generation for knowledge-intensive NLP tasks[C]//Proceedings of NeurIPS. 2020, 33: 9459-9474.",
        "[2] JOSHI P, SANTY S, BUDHIRAJA A, et al. The state and fate of linguistic diversity and inclusion in the NLP world[C]//Proceedings of ACL. 2020: 6282-6293.",
        "[3] FENG F, YANG Y, CER D, et al. Language-agnostic BERT sentence embedding[C]//Proceedings of ACL. 2022: 878-891.",
        "[4] YANG S, LIU L, XU M. Free lunch for few-shot learning: distribution calibration[C]//Proceedings of ICLR. 2021.",
        "[5] HOGAN A, BLOMQVIST E, COCHEZ M, et al. Knowledge graphs[J]. ACM Computing Surveys, 2021, 54(4): 1-37.",
        "[6] MIN S, KRISHNA K, LYU X, et al. FActScore: fine-grained atomic evaluation of factual precision in long form text generation[C]//Proceedings of EMNLP. 2023: 12076-12100.",
        "[7] HART P E, NILSSON N J, RAPHAEL B. A formal basis for the heuristic determination of minimum cost paths[J]. IEEE Transactions on Systems Science and Cybernetics, 1968, 4(2): 100-107.",
        "[8] KOCSIS L, SZEPESVÁRI C. Bandit based Monte-Carlo planning[C]//Proceedings of ECML. 2006: 282-293.",
        "[9] MURPHY C K. Combining belief functions when evidence conflicts[J]. Decision Support Systems, 2000, 29(1): 1-9.",
        "[10] MAMDANI E H, ASSILIAN S. An experiment in linguistic synthesis with a fuzzy logic controller[J]. International Journal of Man-Machine Studies, 1975, 7(1): 1-13.",
        "[11] CORMACK G V, CLARKE C L A, BUETTCHER S. Reciprocal rank fusion outperforms Condorcet and individual rank learning methods[C]//Proceedings of SIGIR. 2009: 758-759.",
        "[12] DE RAEDT L, DUMANČIĆ S, MANHAEVE R, et al. From statistical relational to neuro-symbolic artificial intelligence[C]//Proceedings of IJCAI. 2020: 4943-4950.",
    ]
    for ref in refs:
        p = add_p(doc, ref, size=7.5, zh="宋体", align=WD_ALIGN_PARAGRAPH.JUSTIFY, after=1.6, line_pt=10.2)
        p.paragraph_format.left_indent = Cm(0.55)
        p.paragraph_format.first_line_indent = Cm(-0.55)

    # Standard Chinese Journal Author Bio block
    add_rule(doc, "CBD5E1", "4", after=2.5)
    add_p(doc, f"作者简介：{STUDENT_NAME}（2024级本科生），学号 {STUDENT_ID}，华南农业大学数学与信息学院（软件学院）软件工程专业，主要研究方向为检索增强生成与可信人工智能系统。{TEACHER}*（通讯作者），{TEACHER_TITLE}，E-mail：{TEACHER_EMAIL}。", size=7.6, align=WD_ALIGN_PARAGRAPH.JUSTIFY, after=2.0, line_pt=10.8, color=RGBColor(0x33, 0x41, 0x55))

    out_docx = ROOT / f"{OUT_BASENAME}.docx"
    doc.save(str(out_docx))
    print("Saved journal DOCX:", out_docx)
    return out_docx


def export_pdf(docx_path: Path) -> Optional[Path]:
    pdf_path = docx_path.with_suffix(".pdf")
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
        print("Saved journal PDF:", pdf_path)
        return pdf_path
    return None


def main() -> None:
    with RES_PATH.open("r", encoding="utf-8") as f:
        data = json.load(f)
    p = build_journal_doc(data)
    export_pdf(p)


if __name__ == "__main__":
    main()
