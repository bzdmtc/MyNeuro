from __future__ import annotations
from datetime import date
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(r"D:\AI_Pri_Ass")
OUT = ROOT / "docs" / "final" / "系统文档"
OUT.mkdir(parents=True, exist_ok=True)
TODAY = date.today().isoformat()
DARK = RGBColor(0x16, 0x1A, 0x23)
BLUE = RGBColor(0x2F, 0x5B, 0xEA)
MUTED = RGBColor(0x5E, 0x66, 0x75)
RED = RGBColor(0xB4, 0x23, 0x18)
GREEN = RGBColor(0x16, 0x7A, 0x3A)


def set_cn(run, size=10.5, bold=False, color=DARK, font="微软雅黑"):
    run.font.name = font
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), font)
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color


def shade(cell, color):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd"); shd.set(qn("w:fill"), color); tcPr.append(shd)


def page_number(p):
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run()
    b = OxmlElement("w:fldChar"); b.set(qn("w:fldCharType"), "begin")
    i = OxmlElement("w:instrText"); i.set(qn("xml:space"), "preserve"); i.text = " PAGE "
    e = OxmlElement("w:fldChar"); e.set(qn("w:fldCharType"), "end")
    r._r.append(b); r._r.append(i); r._r.append(e)


def setup(doc):
    s = doc.sections[0]
    s.top_margin = Cm(2.0); s.bottom_margin = Cm(1.9)
    s.left_margin = Cm(2.1); s.right_margin = Cm(1.9)
    st = doc.styles["Normal"]
    st.font.name = "微软雅黑"; st.font.size = Pt(10.5)
    st.element.rPr.rFonts.set(qn("w:eastAsia"), "微软雅黑")
    st.paragraph_format.line_spacing = 1.3
    st.paragraph_format.space_after = Pt(4)
    hp = s.header.paragraphs[0]; hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    set_cn(hp.add_run("小零 · 会“读空气”的聊天回复助手  ·  提交材料自检"), 8.5, color=MUTED)
    fp = s.footer.paragraphs[0]
    set_cn(fp.add_run("提交材料自检表  ·  V1.0  ·  "), 8.5, color=MUTED)
    page_number(fp)


def para(doc, text, size=10.5, bold=False, color=DARK):
    p = doc.add_paragraph(); set_cn(p.add_run(text), size, bold, color); return p


def heading(doc, text, level=1):
    p = doc.add_paragraph(style=f"Heading {level}")
    set_cn(p.add_run(text), 15 if level == 1 else 12, True, BLUE if level == 1 else DARK)
    p.paragraph_format.space_before = Pt(10 if level == 1 else 6)
    p.paragraph_format.space_after = Pt(4)
    return p


def table(doc, rows, widths=None, size=8.5):
    t = doc.add_table(rows=len(rows), cols=len(rows[0])); t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for r, row in enumerate(rows):
        for c, val in enumerate(row):
            cell = t.cell(r, c); cell.text = ""
            p = cell.paragraphs[0]; p.paragraph_format.space_after = Pt(1)
            set_cn(p.add_run(str(val)), size, r == 0, RGBColor(255, 255, 255) if r == 0 else DARK)
            if r == 0: shade(cell, "2F5BEA")
            elif r % 2 == 0: shade(cell, "F5F7FB")
    if widths:
        for i, w in enumerate(widths):
            for row in t.rows: row.cells[i].width = Cm(w)
    doc.add_paragraph()
    return t


doc = Document(); setup(doc)
for _ in range(3): doc.add_paragraph()
p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
set_cn(p.add_run("《人工智能原理与实践》"), 18, True, BLUE)
p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
set_cn(p.add_run("提交材料自检表"), 27, True, DARK)
p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
set_cn(p.add_run("期末作品提交清单 · 对照课程要求逐项检查"), 12, False, MUTED)
doc.add_paragraph()
for line in ["项目：小零 · 会“读空气”的聊天回复助手", "项目组：小零项目组", "组员：方晨　李浩铭　苏锦浩　施宇航　古俊峰", f"检查日期：{TODAY}"]:
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_cn(p.add_run(line), 10.5, False, MUTED)
doc.add_page_break()

heading(doc, "1 课程提交要求对照")
table(doc, [
    ["课程要求", "当前材料", "状态", "说明 / 需要处理"],
    ["答辩 PPT", "docs/final/答辩PPT.pptx（20 页）", "有", "内容覆盖背景、方案、功能、模型、实验、演示；但 5 分钟讲 20 页偏多，建议压缩到 12–14 页或把细节页设为备用"],
    ["项目总结报告", "docs/final/项目总结报告.docx", "基本有", "课程学习心得、技术难点、分工章节都有；报告封面学生/学号、第 7 节分工表仍是空下划线，提交前必须填"],
    ["项目源码", "GitHub bzdmtc/MyNeuro + README + requirements", "有", "源码包另附；提交包中放 03_项目源码.zip"],
    ["数据集与模型文件", "course/eval/*.csv + reply_mode_nn + roberta_ft", "基本有", "轻量数据/回复模型已入包；SenseVoice、情感 ONNX、Qwen/CosyVoice 体积大，走下载/拷贝说明"],
    ["系统文档", "需求分析、系统设计说明、操作手册", "有", "本目录 01–03；另附 04 数据集与模型说明"],
    ["材料打包", "提交包_待填学号组名", "待处理", "按“学号1 学号2…_组名.zip”重命名；组员学号需要你们填"],
], [3.3, 5.0, 1.5, 7.0], size=8.3)

heading(doc, "2 AI 技术要求对照")
table(doc, [
    ["要求", "本项目证据", "状态"],
    ["数据采集：来源、方法、合法合规", "QQ/微信测试窗口 OCR、人工构造、DeepSeek 预标；不接聊天数据库、不 hook、不使用真实私人数据", "满足"],
    ["数据标注与预处理：清洗、特征、划分", "768 中心集；label_llm → 人工 label → reviewed=1；左右气泡/截断/清洗；分层 train/val/test", "满足"],
    ["模型选择与训练：课程模型或主流模型", "TF-IDF、字符级 TextCNN（从零）、RoBERTa 编码器 + 3 类头 fine-tune", "满足"],
    ["模型优化：调参、交叉验证/验证、评估", "6 组超参数 × 2 seeds；验证集选最佳；281 核心与 768 扩样分开报告", "满足，但需说明扩样偏高"],
    ["模型部署：在线/离线推理", "TextCNN → ONNX → 11021 sidecar；Web 前置预检 + 兜底", "满足"],
    ["前端/后端/AI 推理完整应用", "桌面 HUD + FastAPI Web + SQLite + AI sidecars", "满足"],
], [4.0, 10.5, 2.0], size=8.5)

heading(doc, "3 评分标准自查（仅供参考）")
table(doc, [
    ["评分项", "分值", "当前判断", "依据"],
    ["项目完整性与系统实现", "20", "16–18", "可运行、功能全、HUD/Web/模型闭环；仍有边界与少量 bug"],
    ["AI 部分工作量与技术设计", "30", "22–25", "数据、标注、TextCNN、fine-tune、调参、ONNX 部署都有；创新性中等"],
    ["模型效果与性能", "20", "14–16", "核心 0.812/0.745；扩样 0.907/0.896 偏高；fine-tune 0.860/0.841（57 test）"],
    ["答辩与问答表现", "15", "10–13", "PPT 完整；20 页/5 分钟偏紧；问答需熟练指标口径"],
    ["文档与材料规范性", "15", "13–14", "四份系统文档齐全；报告姓名/分工待填；大数据需说明"],
], [4.5, 1.5, 3.0, 7.5], size=8.5)
para(doc, "自查估计 75–86 / 100，最终以老师评分为准。材料齐全度已经够提交，主要风险是 PPT 时长、报告空项和大模型是否随包。", 9.5, True, RED)

heading(doc, "4 提交前必须做的 5 件事")
for text in [
    "填报告封面：学生姓名、学号；填第 7 节项目分工表（按实际分工，不要编）。",
    "PPT 控制在 5 分钟：20 页太多；建议保留 12–14 页主线，其余设为隐藏/备用，或只讲每页标题句。",
    "确认数据集与模型包：轻量包已包含 CSV + TextCNN ONNX + fine-tune head；若老师要求全部模型，从台式机拷贝 SenseVoice/情感/Qwen/CosyVoice。",
    "把提交包重命名为“学号1 学号2…_组名.zip”；不要用“提交包_待填学号组名”。",
    "答辩前 10 分钟跑一遍：服务健康、HUD 选窗口、三条消息、重要消息筛选、11021/health。",
]:
    p = doc.add_paragraph(style="List Number"); set_cn(p.add_run(text), 10.2)

heading(doc, "5 最终结论")
para(doc, "按课程 PDF 的 6 项提交内容，当前材料已经形成完整闭环：PPT、总结报告、源码、数据/模型、三份系统文档均有对应文件。", 10.5)
para(doc, "但还不能直接说“完美满足”：报告存在姓名/学号/分工空项，PPT 页数与 5 分钟不匹配，大模型未随轻量包。把这三项处理掉，提交材料就是齐全且可解释的。", 10.5, True, RED)
para(doc, "建议提交前按第 4 节逐项打勾；答辩现场以可运行系统和三条消息演示为主，文档用于支撑，不要在现场翻文档。", 10.5)
doc.save(OUT / "00_提交材料自检表.docx")
print("saved check")
