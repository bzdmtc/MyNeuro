from __future__ import annotations
from pathlib import Path
from docx import Document
from docx.shared import Pt
from docx.oxml.ns import qn

ROOT = Path(r"D:\AI_Pri_Ass")
NAMES = ["李浩铭", "方晨", "苏锦浩", "施宇航", "古俊峰"]
NAMES_LINE = "　".join(NAMES)
ID_LINE = "　".join(["________"] * 5)
SYS = ROOT / "docs" / "final" / "系统文档"


def style_run(run, size=10.5):
    run.font.name = "微软雅黑"
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "微软雅黑")
    run.font.size = Pt(size)


def set_para(p, text, size=10.5):
    p.text = ""
    r = p.add_run(text)
    style_run(r, size)


def fill_cover(doc, text):
    for p in doc.paragraphs:
        if "组员：" in p.text and "____" in p.text:
            set_para(p, text, 10.5)
            return True
    return False


# 1) System docs + self-check cover
for f in sorted(SYS.glob("*.docx")):
    if f.name.startswith("~$"):
        continue
    doc = Document(f)
    if f.name.startswith("00_"):
        text = f"项目组：小零项目组　　组员：{NAMES_LINE}"
    else:
        text = f"项目组：小零项目组　　组员：{NAMES_LINE}"
    fill_cover(doc, text)

    if f.name.startswith("00_"):
        # Update the now-stale statements in the self-check.
        for p in doc.paragraphs:
            if "填报告封面：学生姓名、学号；填第 7 节项目分工表" in p.text:
                set_para(p, "确认报告封面的学号和第 7 节分工表；组员姓名已填，分工草稿按实际情况调整。", 10.2)
            if "报告存在姓名/学号/分工空项" in p.text:
                set_para(p, "报告学号仍为空，第 7 节分工表已填草稿，需五人确认；PPT 页数与 5 分钟不匹配，大模型未随轻量包。把这三项处理掉，提交材料就是齐全且可解释的。", 10.5)
        for t in doc.tables:
            for row in t.rows:
                if row.cells and row.cells[0].text.strip() == "项目总结报告":
                    # cells: 课程要求, 当前材料, 状态, 说明
                    if len(row.cells) >= 4:
                        row.cells[2].text = "有"
                        row.cells[3].text = "已填组员姓名；学号留空；第 7 节分工草稿需五人确认"
    doc.save(f)
    print("updated", f)

# 2) Project summary report: header + division table
report = ROOT / "docs" / "final" / "项目总结报告.docx"
doc = Document(report)
header_done = False
for p in doc.paragraphs:
    if p.text.startswith("学生：") and "学号：" in p.text:
        set_para(p, f"学生：{NAMES_LINE}\n学号：{ID_LINE}\n日期：2026-12", 10.5)
        p.paragraph_format.line_spacing = 1.4
        header_done = True
        break

division_done = False
for t in doc.tables:
    header = [c.text.strip() for c in t.rows[0].cells] if t.rows else []
    if len(header) >= 2 and header[0] == "成员" and "分工" in header[1]:
        assignments = [
            ("李浩铭、方晨", "需求、系统、桌面 HUD、Web"),
            ("苏锦浩、施宇航", "数据标注、模型训练、评测"),
            ("古俊峰", "测试、文档、答辩材料"),
        ]
        for i, (names, role) in enumerate(assignments, start=1):
            if i < len(t.rows):
                t.rows[i].cells[0].text = names
                t.rows[i].cells[1].text = role
        division_done = True
        break

doc.save(report)
print("report header", header_done, "division", division_done)

# 3) Also update the Markdown source of the report
md = report.with_suffix(".md")
if md.exists():
    text = md.read_text(encoding="utf-8")
    text = text.replace(
        "学生：________　学号：________　日期：2026-12",
        f"学生：{NAMES_LINE}　学号：{ID_LINE}　日期：2026-12",
    )
    text = text.replace(
        "| ________ | 需求、系统、桌面 HUD、Web |\n| ________ | 数据标注、模型训练、评测 |\n| ________ | 测试、文档、答辩材料 |",
        "| 李浩铭、方晨 | 需求、系统、桌面 HUD、Web |\n| 苏锦浩、施宇航 | 数据标注、模型训练、评测 |\n| 古俊峰 | 测试、文档、答辩材料 |",
    )
    md.write_text(text, encoding="utf-8")
    print("updated", md)
