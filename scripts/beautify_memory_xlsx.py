"""Polish the five-person workbook: cover dashboard, priority colors, print setup."""
from __future__ import annotations

from pathlib import Path

from openpyxl import load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / "docs" / "defense" / "五人分工记背表.xlsx"
OUT = ROOT / "docs" / "defense" / "五人分工记背表_精修版.xlsx"
wb = load_workbook(P)
DARK = "0F1117"
WHITE = "FFFFFF"
MUTED = "9AA3B5"
BLUE = "2F5BEA"
GREEN = "E8F7EE"
YELLOW = "FFF4E5"
LIGHT = "EAF0FF"
THIN = Side(style="thin", color="D5DAE3")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)

# cover sheet
if "00_总览与串讲" in wb.sheetnames:
    del wb["00_总览与串讲"]
ws = wb.create_sheet("00_总览与串讲", 0)
ws.sheet_view.showGridLines = False
ws.sheet_properties.tabColor = "FFB36B"

widths = {"A": 8, "B": 20, "C": 46, "D": 26, "E": 12, "F": 20}
for c, w in widths.items():
    ws.column_dimensions[c].width = w

ws.merge_cells("A1:F1")
c = ws["A1"]
c.value = "五人分工记背表"
c.fill = PatternFill("solid", fgColor=DARK)
c.font = Font(name="微软雅黑", size=24, bold=True, color=WHITE)
c.alignment = Alignment(vertical="center")
ws.row_dimensions[1].height = 52

ws.merge_cells("A2:F2")
c = ws["A2"]
c.value = "每个人只背自己这一块 + 5 个问题；你只背“总流程 + 每块一句话”，不背细节。"
c.fill = PatternFill("solid", fgColor=LIGHT)
c.font = Font(name="微软雅黑", size=11, color="333333")
c.alignment = Alignment(vertical="center")
ws.row_dimensions[2].height = 30

heads = ["人", "负责块", "最少记住这一句", "对应 PPT", "优先级"]
for j, h in enumerate(heads, 1):
    c = ws.cell(row=4, column=j, value=h)
    c.fill = PatternFill("solid", fgColor=BLUE)
    c.font = Font(name="微软雅黑", size=11, bold=True, color=WHITE)
    c.alignment = Alignment(horizontal="center", vertical="center")
    c.border = BORDER
ws.row_dimensions[4].height = 28

rows = [
    ("A", "数据与标注", "281 主集；chat/decision/special；AI 预标 + 人工复核", "第 7 页", "必背", GREEN),
    ("B", "模型与训练", "char TextCNN = 字符 Embedding + 2/3/4 卷积 + 分类头", "第 8 页", "必背", LIGHT),
    ("C", "调参与实验", "6 组 × 2 seeds，验证集选；最佳 emb64/filters96/dropout0.5", "第 9 页", "必背", YELLOW),
    ("D", "部署与推理", "ONNX → 11021；/health /predict；Web 预检/兜底", "第 9 页", "必背", GREEN),
    ("E", "系统与演示", "WGC 捕获 + 只读对方 + 三模式 + 不重复", "第 3–6、10–11 页", "必背", LIGHT),
    ("你", "串讲", "数据 → 训练 → 调参 → 部署 → 系统 → 演示", "全场", "只背流程", "F2F4F7"),
]
for i, row in enumerate(rows, 5):
    for j, val in enumerate(row[:5], 1):
        c = ws.cell(row=i, column=j, value=val)
        c.font = Font(name="微软雅黑", size=10.5, color="222222", bold=(j == 1))
        c.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center" if j in (1, 4, 5) else "left")
        c.fill = PatternFill("solid", fgColor=row[5])
        c.border = BORDER
    ws.row_dimensions[i].height = 42

ws.merge_cells("A12:F12")
c = ws["A12"]
c.value = "总流程（你只背这一行）"
c.fill = PatternFill("solid", fgColor=BLUE)
c.font = Font(name="微软雅黑", size=11, bold=True, color=WHITE)
c.alignment = Alignment(vertical="center")

ws.merge_cells("A13:F13")
c = ws["A13"]
c.value = "数据 281/1000  →  标注（AI 预标 + 人工复核）  →  训练（TF-IDF / TextCNN / fine-tune）  →  调参（6×2）  →  部署（ONNX 11021）  →  系统（WGC / OCR / 三模式 / TTS）  →  演示（chat / decision / special）"
c.fill = PatternFill("solid", fgColor="F8FAFF")
c.font = Font(name="微软雅黑", size=10.5, color="222222")
c.alignment = Alignment(wrap_text=True, vertical="center")
c.border = BORDER
ws.row_dimensions[13].height = 54

ws.merge_cells("A15:F15")
c = ws["A15"]
c.value = "互测顺序（每人 3 分钟）"
c.fill = PatternFill("solid", fgColor=DARK)
c.font = Font(name="微软雅黑", size=11, bold=True, color=WHITE)
c.alignment = Alignment(vertical="center")

steps = [
    ("A → B", "数据/标注 → TextCNN", "为什么 1000 和 281 不一样"),
    ("B → C", "模型 → 调参/指标", "为什么 TextCNN 低于 TF-IDF"),
    ("C → D", "调参 → 部署", "为什么不用 fine-tune 上线"),
    ("D → E", "部署 → 系统/演示", "窗口被覆盖/最小化"),
    ("你", "完整流程", "每块一句话，不展开"),
]
for i, (who, what, question) in enumerate(steps, 16):
    ws.cell(row=i, column=1, value=who).font = Font(name="微软雅黑", size=10, bold=True)
    ws.cell(row=i, column=2, value=what).font = Font(name="微软雅黑", size=10)
    ws.merge_cells(start_row=i, start_column=3, end_row=i, end_column=6)
    ws.cell(row=i, column=3, value=question).font = Font(name="微软雅黑", size=10, color="555555")
    for j in range(1, 7):
        ws.cell(row=i, column=j).border = BORDER
        ws.cell(row=i, column=j).fill = PatternFill("solid", fgColor="FFFFFF" if i % 2 else "F8FAFF")
    ws.row_dimensions[i].height = 28

ws.freeze_panes = "A5"
ws.print_area = "A1:F22"
ws.page_setup.orientation = "landscape"
ws.page_setup.fitToWidth = 1
ws.page_setup.fitToHeight = 0
ws.sheet_properties.pageSetUpPr.fitToPage = True
ws.oddFooter.center.text = "小零答辩 · 五人分工记背表"

# polish block sheets
tab_colors = {
    "01_数据与标注": "3DD69A",
    "02_模型与训练": "5B8CFF",
    "03_调参与实验": "FFB36B",
    "04_部署与推理": "3DD69A",
    "05_系统与演示": "5B8CFF",
    "06_高频问答库": "FF6B6B",
}
for name, color in tab_colors.items():
    if name not in wb.sheetnames:
        continue
    s = wb[name]
    s.sheet_properties.tabColor = color
    s.page_setup.orientation = "landscape"
    s.page_setup.fitToWidth = 1
    s.page_setup.fitToHeight = 0
    s.sheet_properties.pageSetUpPr.fitToPage = True
    s.oddFooter.center.text = "小零答辩 · " + name.split("_", 1)[-1]
    # color priority column
    for row in range(4, s.max_row + 1):
        val = str(s.cell(row=row, column=9).value or "")
        if val == "必背":
            s.cell(row=row, column=9).fill = PatternFill("solid", fgColor=GREEN)
            s.cell(row=row, column=9).font = Font(name="微软雅黑", size=10, bold=True, color="1F6B45")
        elif val == "理解":
            s.cell(row=row, column=9).fill = PatternFill("solid", fgColor=YELLOW)
            s.cell(row=row, column=9).font = Font(name="微软雅黑", size=10, color="8A5A00")
    s.print_area = f"A1:I{s.max_row}"

# QA sheet widths/colors
if "06_高频问答库" in wb.sheetnames:
    s = wb["06_高频问答库"]
    s.column_dimensions["A"].width = 8
    s.column_dimensions["B"].width = 34
    s.column_dimensions["C"].width = 14
    s.column_dimensions["D"].width = 78
    for row in range(4, s.max_row + 1):
        owner = str(s.cell(row=row, column=3).value or "")
        color = {"A": GREEN, "B": LIGHT, "C": YELLOW, "D": GREEN, "E": LIGHT, "你": "F2F4F7"}.get(owner, "FFFFFF")
        s.cell(row=row, column=3).fill = PatternFill("solid", fgColor=color)
        s.cell(row=row, column=4).alignment = Alignment(wrap_text=True, vertical="top")

wb.save(OUT)
print("polished", OUT)


