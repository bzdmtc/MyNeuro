"""Targeted PPT count update. Idempotent: safe to run twice.

Only replaces known text fragments; all layout and user edits are preserved.
"""
from __future__ import annotations

import shutil
from copy import deepcopy
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

PPT = Path(r"D:\AI_Pri_Ass\docs\final\答辩PPT.pptx")
BAK = Path(r"D:\AI_Pri_Ass\docs\final\答辩PPT.before_768_update.pptx")
if not BAK.exists():
    shutil.copy2(PPT, BAK)

prs = Presentation(str(PPT))


def set_para(paragraph, text: str) -> None:
    runs = paragraph.runs
    if not runs:
        paragraph.text = text
        return
    runs[0].text = text
    for r in runs[1:]:
        r._r.getparent().remove(r._r)


def replace_sub(slide, old: str, new: str) -> int:
    n = 0
    for sh in slide.shapes:
        if not sh.has_text_frame:
            continue
        for p in sh.text_frame.paragraphs:
            full = "".join(r.text for r in p.runs)
            if old in full:
                set_para(p, full.replace(old, new))
                n += 1
    return n


def replace_exact(slide, old: str, new: str) -> int:
    n = 0
    for sh in slide.shapes:
        if not sh.has_text_frame:
            continue
        for p in sh.text_frame.paragraphs:
            if "".join(r.text for r in p.runs).strip() == old:
                set_para(p, new)
                n += 1
    return n


# ---- slide 9: data ----
s = prs.slides[8]
replace_sub(s, "281 条主集 + 1,000 条候选", "768 中心集 + 1,487 候选")
replace_exact(s, "281", "768")
replace_exact(s, "1,000", "1,487")
replace_sub(s, "主训练集", "中心集")
replace_sub(s, "标签：chat 174 / decision 57 / special 50；high 66。",
            "标签：chat 417 / decision 199 / special 152；high 97。")
replace_sub(s, "1,000 候选全部复核；正式指标仍用 281 主集，避免模板同源泄漏。",
            "1,000 + 487 = 1,487 候选全部复核；中心集 768（281 核心 + 487 扩样）。")

for sh in s.shapes:
    if not sh.has_table:
        continue
    tbl = sh.table
    if tbl.cell(0, 0).text.strip() != "来源":
        continue
    if not any(row.cells[0].text.strip() == "扩样复核" for row in tbl.rows):
        tbl._tbl.append(deepcopy(tbl._tbl.tr_lst[-1]))
        r = len(tbl.rows) - 1
        for c, val in enumerate(("扩样复核", "487")):
            cell = tbl.cell(r, c)
            cell.text = val
            cell.margin_left = cell.margin_right = Inches(0.08)
            cell.margin_top = cell.margin_bottom = Inches(0.04)
            cell.fill.solid()
            cell.fill.fore_color.rgb = RGBColor(0xFF, 0xFF, 0xFF) if r % 2 else RGBColor(0xF5, 0xF7, 0xFB)
            for p in cell.text_frame.paragraphs:
                p.alignment = PP_ALIGN.CENTER if c else PP_ALIGN.LEFT
                for run in p.runs:
                    run.font.name = "微软雅黑"
                    run.font.size = Pt(10.5)
                    run.font.color.rgb = RGBColor(0x16, 0x1A, 0x23)
    for row in tbl.rows:
        row.height = Inches(0.45)
        for c, cell in enumerate(row.cells):
            for p in cell.text_frame.paragraphs:
                p.alignment = PP_ALIGN.CENTER if c else PP_ALIGN.LEFT
                for run in p.runs:
                    run.font.name = "微软雅黑"
                    run.font.size = Pt(10.5)
    sh.height = Inches(2.5)
    break

# ---- slide 8: overview data card ----
s = prs.slides[7]
replace_sub(s, "281 条主集", "768 中心集")
replace_sub(s, "人工复核", "全部复核")
replace_sub(s, "测试 0.812", "核心测试 0.812")
replace_sub(s, "核心核心测试", "核心测试")
replace_sub(s, "最佳 0.838", "最佳 0.932")

# ---- slide 10: model table + footnote ----
s = prs.slides[9]
for sh in s.shapes:
    if not sh.has_table:
        continue
    tbl = sh.table
    if tbl.cell(0, 0).text.strip() != "模型":
        continue
    for row in tbl.rows:
        first = row.cells[0].text.strip()
        if first == "TF-IDF + LR":
            row.cells[0].text = "TF-IDF + LR（281）"
        if first == "TextCNN（从零）":
            row.cells[0].text = "TextCNN（768扩样）"
            row.cells[1].text = "0.907"
            row.cells[2].text = "0.896"
        if first == "RoBERTa + 新头":
            row.cells[0].text = "RoBERTa + 新头（281）"
    for row in tbl.rows:
        for c, cell in enumerate(row.cells):
            for p in cell.text_frame.paragraphs:
                p.alignment = PP_ALIGN.LEFT if c == 0 else PP_ALIGN.CENTER
                for run in p.runs:
                    run.font.name = "微软雅黑"
                    run.font.size = Pt(11)
                    if row == tbl.rows[0]:
                        run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    break
replace_sub(s, "* RoBERTa fine-tune 的 test 只有 57 条，不能和 85 条测试集直接横向比较。",
            "* TextCNN 0.907/0.896 是 768 扩样随机切分，模板同源、指标偏高；281 核心测试仍为 0.812/0.745。")
replace_sub(s, "TextCNN 是 from scratch，不是把预训练模型说成微调。",
            "RoBERTa fine-tune 仍是 281 数据、57 test。")

# ---- slide 11: tuning table ----
s = prs.slides[10]
for sh in s.shapes:
    if not sh.has_table:
        continue
    tbl = sh.table
    rows = [
        ("64 / 64 / 0.3 / 2e-3", "0.930"),
        ("96 / 96 / 0.3 / 2e-3", "0.932  ← best"),
        ("64 / 64 / 0.5 / 2e-3", "0.929"),
        ("64 / 96 / 0.3 / 1e-3", "0.912"),
        ("96 / 64 / 0.5 / 2e-3", "0.925"),
        ("64 / 96 / 0.5 / 2e-3", "0.918"),
    ]
    if len(tbl.rows) >= 7:
        for i, (a, b) in enumerate(rows, 1):
            row = tbl.rows[i]
            row.cells[0].text = a
            row.cells[1].text = b
            for c, cell in enumerate(row.cells):
                for p in cell.text_frame.paragraphs:
                    p.alignment = PP_ALIGN.CENTER if c else PP_ALIGN.LEFT
                    for run in p.runs:
                        run.font.name = "微软雅黑"
                        run.font.size = Pt(10.5)
    break

# ---- slides 16-18 ----
s = prs.slides[15]
replace_sub(s, "281 主集不是大数据", "768 中心集也不是大数据")

s = prs.slides[16]
replace_sub(s, "281 条主集，special 只有 50 条", "768 中心集，special 152 条")

s = prs.slides[17]
replace_sub(s, "1,000 条模板泄漏", "1,487 条候选模板泄漏")

prs.save(str(PPT))
print("updated", PPT)




