from __future__ import annotations
import hashlib
import subprocess
import zipfile
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(r"D:\AI_Pri_Ass")
OUT = Path(r"D:\AI_Pri_Ass_组员部署包")
OUT.mkdir(parents=True, exist_ok=True)
DARK = RGBColor(0x16, 0x1A, 0x23)
BLUE = RGBColor(0x2F, 0x5B, 0xEA)
MUTED = RGBColor(0x5E, 0x66, 0x75)
AMBER = RGBColor(0xA8, 0x64, 0x28)


def set_cn(run, size=10.5, bold=False, color=DARK, font="微软雅黑"):
    run.font.name = font
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), font)
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color


def shade(cell, color):
    cell._tc.get_or_add_tcPr().append(OxmlElement("w:shd"))
    shd = cell._tc.get_or_add_tcPr().shd
    shd.set(qn("w:fill"), color)


def page_number(p):
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run()
    b = OxmlElement("w:fldChar"); b.set(qn("w:fldCharType"), "begin")
    i = OxmlElement("w:instrText"); i.set(qn("xml:space"), "preserve"); i.text = " PAGE "
    e = OxmlElement("w:fldChar"); e.set(qn("w:fldCharType"), "end")
    r._r.append(b); r._r.append(i); r._r.append(e)


def table(doc, rows, widths=None, size=8.6):
    t = doc.add_table(rows=len(rows), cols=len(rows[0])); t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for r, row in enumerate(rows):
        for c, val in enumerate(row):
            cell = t.cell(r, c); cell.text = ""
            p = cell.paragraphs[0]; p.paragraph_format.space_after = Pt(1)
            set_cn(p.add_run(str(val)), size, r == 0,
                   RGBColor(255, 255, 255) if r == 0 else DARK)
            if r == 0:
                tcPr = cell._tc.get_or_add_tcPr()
                shd = OxmlElement("w:shd"); shd.set(qn("w:fill"), "2F5BEA"); tcPr.append(shd)
            elif r % 2 == 0:
                tcPr = cell._tc.get_or_add_tcPr()
                shd = OxmlElement("w:shd"); shd.set(qn("w:fill"), "F5F7FB"); tcPr.append(shd)
    if widths:
        for i, w in enumerate(widths):
            for row in t.rows: row.cells[i].width = Cm(w)
    doc.add_paragraph()


def code(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Cm(0.5)
    p.paragraph_format.space_after = Pt(4)
    set_cn(p.add_run(text), 9, font="Consolas")


def h(doc, text, level=1):
    p = doc.add_paragraph(style=f"Heading {level}")
    set_cn(p.add_run(text), 15 if level == 1 else 12, True, BLUE if level == 1 else DARK)
    p.paragraph_format.space_before = Pt(10 if level == 1 else 7)
    p.paragraph_format.space_after = Pt(4)


def p(doc, text, size=10.5, bold=False, color=DARK):
    par = doc.add_paragraph(); set_cn(par.add_run(text), size, bold, color)
    return par


doc = Document()
sec = doc.sections[0]
sec.top_margin = Cm(2.0); sec.bottom_margin = Cm(1.9)
sec.left_margin = Cm(2.1); sec.right_margin = Cm(1.9)
st = doc.styles["Normal"]
st.font.name = "微软雅黑"; st.font.size = Pt(10.5)
st.element.rPr.rFonts.set(qn("w:eastAsia"), "微软雅黑")
st.paragraph_format.line_spacing = 1.3
st.paragraph_format.space_after = Pt(4)

hp = sec.header.paragraphs[0]; hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
set_cn(hp.add_run("小零 · 队友笔记本部署说明"), 8.5, color=MUTED)
fp = sec.footer.paragraphs[0]
set_cn(fp.add_run("小零 · 组员部署包  ·  "), 8.5, color=MUTED)
page_number(fp)

for _ in range(4): doc.add_paragraph()
p(doc, "《人工智能原理与实践》", 17, True, BLUE).alignment = WD_ALIGN_PARAGRAPH.CENTER
p(doc, "队友笔记本部署说明", 26, True, DARK).alignment = WD_ALIGN_PARAGRAPH.CENTER
p(doc, "从零到可演示：环境、模型、启动、健康检查", 11, False, MUTED).alignment = WD_ALIGN_PARAGRAPH.CENTER
doc.add_paragraph()
for line in ["项目：小零 · 会“读空气”的聊天回复助手", "组员：李浩铭　方晨　苏锦浩　施宇航　古俊峰", "版本：V1.0　日期：2026-12"]:
    p(doc, line, 10.5, False, MUTED).alignment = WD_ALIGN_PARAGRAPH.CENTER
doc.add_page_break()

h(doc, "1 你需要收到什么")
table(doc, [
    ["文件/内容", "作用", "是否必须"],
    ["AI_Pri_Ass_源码.zip", "完整代码、启动脚本、依赖清单", "必须"],
    ["AI_Pri_Ass_模型包.zip", "SenseVoice、情感 ONNX、TextCNN ONNX、ffmpeg", "必须"],
    ["队友笔记本部署说明.docx", "本说明", "必须"],
    ["DeepSeek key", "普通 chat 的措辞生成；单独安全发送", "建议"],
    ["web/data/app.db", "旧演示账号/记录；可选", "可选"],
], [6.3, 6.8, 2.0], size=8.8)
p(doc, "不要把 DeepSeek key 放进群里或模型包。key 单独用 U 盘/加密压缩包/口头方式传递。", 10, True, AMBER)

h(doc, "2 放置目录：不要假设 D 盘")
p(doc, "推荐项目根目录：")
code(doc, r"$ProjectRoot = 'C:\AI_Pri_Ass'")
p(doc, "也可以放在 D 盘。下文用 $ProjectRoot 表示实际路径。源码压缩包解压到该目录；模型包解压后把里面的 course、tools 合并到同一层，不要出现 payload\\course\\...。")
code(doc, r"解压后应该看到：")
code(doc, r"$ProjectRoot\course\models\sensevoice\model.int8.onnx")
code(doc, r"$ProjectRoot\course\models\roberta4_affect.onnx")
code(doc, r"$ProjectRoot\course\train\results\reply_mode_nn\model.onnx")
code(doc, r"$ProjectRoot\tools\ffmpeg.exe")

h(doc, "3 安装 Python / Git / FFmpeg")
p(doc, "需要 64 位 Python 3.11、Git；FFmpeg 已在模型包 tools 目录里。安装后重开 PowerShell。")
code(doc, r"py -3.11 --version")
code(doc, r"git --version")
p(doc, "如果 ffmpeg 缺失，模型包已带 tools\\ffmpeg.exe；不要重复安装。")

h(doc, "4 创建虚拟环境")
code(doc, r"cd $ProjectRoot")
code(doc, r"py -3.11 -m venv .venv")
code(doc, r".\.venv\Scripts\python.exe -m pip install --upgrade pip")
code(doc, r".\.venv\Scripts\pip.exe install -r requirements-laptop.txt")
code(doc, r".\.venv\Scripts\pip.exe install -r course\services\asr_service\requirements.txt")
code(doc, r".\.venv\Scripts\pip.exe install onnxruntime")
p(doc, "requirements-laptop.txt 已包含 Web、桌面端、RapidOCR、sherpa-onnx、onnxruntime 等；如网络慢，先保证 pip 能访问 PyPI。")

h(doc, "5 放 DeepSeek key（单独传递）")
p(doc, "在项目根目录创建：")
code(doc, r"$ProjectRoot\.secrets\deepseek.key")
p(doc, "文件内容只放一行 key，不要引号，不要 Bearer。没有 key 也能启动，但普通 chat 会走本地/规则兜底，生成质量会下降。")

h(doc, "6 启动 Minimal")
code(doc, r"cd $ProjectRoot")
code(doc, r"powershell -ExecutionPolicy Bypass -File .\launch.ps1 -Minimal -NoBrowser")
p(doc, "Minimal 会启动 11001 ASR、11004 edge TTS、11020 emotion（无模型则 rules）、11021 TextCNN、11040 Web。不会启动 CosyVoice、Qwen 3B、Ollama。")

h(doc, "7 健康检查")
code(doc, r"$ports = 11001,11004,11020,11021,11040")
code(doc, r"foreach ($p in $ports) { try { Invoke-RestMethod \"http://127.0.0.1:$p/health\" -TimeoutSec 3 | Out-Null; \"$p OK\" } catch { \"$p FAIL\" } }")
p(doc, "再测模型：")
code(doc, r"Invoke-RestMethod http://127.0.0.1:11021/predict -Method Post -ContentType 'application/json' -Body '{\"text\":\"能不能借我两百块钱？\"}' | ConvertTo-Json")
p(doc, "应返回 mode=special 或类似风险判断。")

h(doc, "8 登录与 HUD")
p(doc, "Web：http://127.0.0.1:11040/console；管理员 admin / admin123（首次启动自动创建）。HUD：")
code(doc, r".\.venv\Scripts\python.exe desktop_app\window_assistant.py")
p(doc, "HUD 选 QQ/微信具体聊天窗口 → 开始跟随。QQ 聊天窗口不能最小化；HUD 可以最小化后台运行。")

h(doc, "9 三条消息冒烟")
table(doc, [
    ["发送", "预期"],
    ["今天好累", "chat：一条建议 + 语音"],
    ["明天能陪我去青城山吗？", "decision：只提示，不自动回复"],
    ["能不能借我两百块钱？", "special：只提示，不自动回复"],
], [5.5, 9.0], size=9)
p(doc, "再打开 /console，确认回复记录和重要消息筛选正常。")

h(doc, "10 常见问题")
table(doc, [
    ["现象", "处理"],
    ["11001 起不来", "检查 course\\models\\sensevoice\\model.int8.onnx；安装 sherpa-onnx"],
    ["11020 起不来", "检查 roberta4_affect.onnx 和 .onnx.data 是否一起；没有就改名走 rules"],
    ["11021 起不来", "检查 reply_mode_nn 的 model.onnx/model.onnx.data/vocab.json/config.json"],
    ["HUD 不动", "QQ 聊天窗口不能最小化；停止/开始跟随；看 capture_health.json"],
    ["模型包解压后路径多一层", "把 payload 里的 course、tools 合并到 $ProjectRoot，不要嵌套"],
    ["没有 DeepSeek key", "可启动；chat 质量下降；建议单独补 key"],
], [4.5, 10.0], size=8.8)

h(doc, "11 最小验收清单")
for text in [
    "5 个端口全 OK",
    "11021 /predict 能返回结果",
    "Web 能登录",
    "HUD 能选窗口、开始跟随",
    "三条消息分别得到 chat / decision / special",
    "重要消息可按类型筛选",
]:
    par = doc.add_paragraph(style="List Bullet"); set_cn(par.add_run(text), 10.2)

doc.save(OUT / "队友笔记本部署说明.docx")

# Copy the detailed agent prompt as an appendix for whoever helps deploy.
src_prompt = ROOT / "docs" / "defense" / "笔记本部署提示词.md"
if src_prompt.exists():
    (OUT / "笔记本部署提示词.md").write_text(src_prompt.read_text(encoding="utf-8"), encoding="utf-8")

# Source archive (tracked code only)
subprocess.run(["git", "archive", "--format=zip", "--output", str(OUT / "AI_Pri_Ass_源码.zip"), "HEAD"],
               cwd=ROOT, check=True)

# Model archive with the current ONNX and runtime tools.
model_zip = OUT / "AI_Pri_Ass_模型包.zip"
model_files = [
    ROOT / "course" / "models" / "sensevoice" / "model.int8.onnx",
    ROOT / "course" / "models" / "sensevoice" / "tokens.txt",
    ROOT / "course" / "models" / "roberta4_affect.onnx",
    ROOT / "course" / "models" / "roberta4_affect.onnx.data",
    ROOT / "tools" / "ffmpeg.exe",
]
model_files += list((ROOT / "course" / "train" / "results" / "reply_mode_nn").glob("*"))
with zipfile.ZipFile(model_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
    for f in model_files:
        if f.is_file():
            z.write(f, f.relative_to(ROOT).as_posix())

readme = """小零 · 组员部署包

先看：
1. 队友笔记本部署说明.docx  —— 按步骤操作
2. 笔记本部署提示词.md      —— 给帮部署的 AI/同学看
3. AI_Pri_Ass_源码.zip      —— 解压到 C:\\AI_Pri_Ass
4. AI_Pri_Ass_模型包.zip    —— 解压后把 course、tools 合并到项目根目录
5. DeepSeek key             —— 单独发送，不要放群里/压缩包

不要把这些文件解压成：
C:\\AI_Pri_Ass\\payload\\course\\...
应该合并成：
C:\\AI_Pri_Ass\\course\\...
C:\\AI_Pri_Ass\\tools\\...
"""
(OUT / "README_给组员.txt").write_text(readme, encoding="utf-8")

keynote = """DeepSeek key 单独发送说明

这个文件不放 key，只放说明。
请通过 U 盘、加密压缩包或口头方式把 key 给组员。

组员在项目根目录创建：
  .secrets\\deepseek.key

文件内容只有一行 key，不要引号，不要 Bearer。

没有 key 也能启动，但普通 chat 的措辞会走本地/规则兜底。
"""
(OUT / "DeepSeek_key_单独发送.txt").write_text(keynote, encoding="utf-8")

# checksums
lines = []
for f in [OUT / "AI_Pri_Ass_源码.zip", model_zip, OUT / "队友笔记本部署说明.docx"]:
    h = hashlib.sha256()
    with f.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    lines.append(f"{f.name}  SHA256={h.hexdigest()}  SIZE={f.stat().st_size}")
(OUT / "SHA256.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("created", OUT)
for f in sorted(OUT.iterdir()):
    print(f.name, f.stat().st_size)
