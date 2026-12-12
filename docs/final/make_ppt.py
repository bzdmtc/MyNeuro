"""Generate the focused 10-minute defense deck (12 slides).

The deck is about the
current product: window capture, reply modes, data, model, deployment, tests.
"""
from __future__ import annotations

import os
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Inches, Pt

BG = RGBColor(0x0F, 0x11, 0x17)
PANEL = RGBColor(0x18, 0x1B, 0x24)
ACCENT = RGBColor(0x5B, 0x8C, 0xFF)
TEXT = RGBColor(0xE6, 0xE6, 0xE6)
MUTED = RGBColor(0x8B, 0x93, 0xA7)
OK = RGBColor(0x38, 0xD9, 0x96)
WARN = RGBColor(0xFF, 0x9F, 0x43)
ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs"

prs = Presentation()
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)
BLANK = prs.slide_layouts[6]


def bg(slide):
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = BG


def text(slide, x, y, w, h, s, size=18, color=TEXT, bold=False, align=PP_ALIGN.LEFT):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.alignment = align
    r = p.add_run()
    r.text = s
    r.font.size = Pt(size)
    r.font.bold = bold
    r.font.color.rgb = color
    r.font.name = "微软雅黑"
    return box


def bullets(slide, x, y, w, h, items, size=15):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    for i, item in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(7)
        r = p.add_run()
        r.text = "· " + item
        r.font.size = Pt(size)
        r.font.color.rgb = TEXT
        r.font.name = "微软雅黑"
    return box


def panel(slide, x, y, w, h, title, lines, accent=ACCENT):
    shp = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shp.fill.solid()
    shp.fill.fore_color.rgb = PANEL
    shp.line.color.rgb = RGBColor(0x26, 0x2B, 0x38)
    text(slide, x + 0.2, y + 0.15, w - 0.4, 0.4, title, 15, accent, True)
    bullets(slide, x + 0.2, y + 0.62, w - 0.4, h - 0.7, lines, 13)


def header(slide, kicker, title):
    bg(slide)
    text(slide, 0.7, 0.42, 11.8, 0.4, kicker, 12, ACCENT, True)
    text(slide, 0.7, 0.78, 11.8, 0.8, title, 28, TEXT, True)
    line = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.7), Inches(1.6), Inches(1.2), Inches(0.05))
    line.fill.solid()
    line.fill.fore_color.rgb = ACCENT
    line.line.fill.background()


def footer(slide, n):
    text(slide, 11.9, 7.08, 0.8, 0.3, str(n), 10, MUTED, align=PP_ALIGN.RIGHT)


def table(slide, x, y, w, h, rows, widths=None, size=12, header_color=ACCENT):
    shape = slide.shapes.add_table(len(rows), len(rows[0]), Inches(x), Inches(y), Inches(w), Inches(h))
    tbl = shape.table
    if widths:
        for i, cw in enumerate(widths):
            tbl.columns[i].width = Inches(cw)
    for r, row in enumerate(rows):
        for c, val in enumerate(row):
            cell = tbl.cell(r, c)
            cell.text = str(val)
            cell.margin_left = Inches(0.08)
            cell.margin_right = Inches(0.08)
            cell.margin_top = Inches(0.03)
            cell.margin_bottom = Inches(0.03)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.fill.solid()
            cell.fill.fore_color.rgb = PANEL if r > 0 else header_color
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.CENTER if c > 0 else PP_ALIGN.LEFT
            for run in p.runs:
                run.font.size = Pt(size)
                run.font.name = "微软雅黑"
                run.font.color.rgb = BG if r == 0 else TEXT
                run.font.bold = r == 0
    return tbl


def picture(slide, name, x, y, width, max_h=4.2):
    path = DOCS / name
    if not path.is_file():
        return
    shp = slide.shapes.add_picture(str(path), Inches(x), Inches(y), width=Inches(width))
    if shp.height > Inches(max_h):
        ratio = max_h / (shp.height / 914400)
        shp.height = Inches(max_h)
        shp.width = Inches(width * ratio)
    try:
        shp.line.color.rgb = RGBColor(0x2A, 0x30, 0x40)
    except Exception:
        pass


# 1 cover
s = prs.slides.add_slide(BLANK)
bg(s)
text(s, 0.9, 1.25, 11.5, 0.5, "《人工智能原理与实践》期末作品", 18, ACCENT, True)
text(s, 0.9, 1.9, 11.5, 1.5, "小零 · 会“读空气”的聊天回复助手", 40, TEXT, True)
text(s, 0.9, 3.25, 11.5, 0.7, "面向早期关系的窗口消息理解与回复决策系统", 21, MUTED)
text(s, 0.9, 4.6, 11.5, 0.5, "Windows 捕获 + OCR + 三模式决策 + 语音 + Web 控制台", 15, TEXT)
text(s, 0.9, 6.2, 11.5, 0.4, "姓名：________    学号：________    2026-12", 13, MUTED)

# 2 background
s = prs.slides.add_slide(BLANK)
header(s, "01 / 问题与目标", "为什么做“只给建议、不替你恋爱”的助手")
panel(s, 0.7, 1.85, 3.8, 3.5, "用户问题", [
    "聊天消息多，容易漏回",
    "AI 自动回复容易替用户答应",
    "借钱、隐私、冲突不适合自动回",
], WARN)
panel(s, 4.75, 1.85, 3.8, 3.5, "我们的做法", [
    "先判断消息属于哪种流程",
    "chat 只给一条可编辑建议",
    "decision / special 只提示",
], OK)
panel(s, 8.8, 1.85, 3.8, 3.5, "产品目标", [
    "不替用户做承诺",
    "重要的消息能被看见",
    "桌面端可演示、Web 可管理",
])
text(s, 0.9, 5.7, 11.5, 0.8, "核心句子：AI 不是替用户聊天，而是帮用户判断“这条消息要不要自己处理”。", 15, MUTED)

# 3 functions
s = prs.slides.add_slide(BLANK)
header(s, "02 / 功能", "六个可演示的核心功能")
cards = [
    ("窗口捕获", "WGC 抓 QQ/微信窗口\n被覆盖也能抓，不能最小化"),
    ("三模式", "chat / decision / special\ndecision、special 不自动回复"),
    ("一条建议", "短、口语、可编辑\n默认复制，不自动发送"),
    ("重要消息", "high 高亮记录\n重要但不阻断聊天"),
    ("语音播报", "edge-tts 兜底\n失败重试，不重复播报"),
    ("Web 控制台", "回复记录/人设/反馈\n快捷键偏好界面"),
]
for i, (title, body) in enumerate(cards):
    x = 0.7 + (i % 3) * 4.05
    y = 1.8 + (i // 3) * 2.15
    shp = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(3.75), Inches(1.85))
    shp.fill.solid(); shp.fill.fore_color.rgb = PANEL
    shp.line.color.rgb = RGBColor(0x2A, 0x30, 0x40)
    text(s, x + 0.2, y + 0.15, 3.35, 0.4, title, 16, ACCENT, True)
    text(s, x + 0.2, y + 0.65, 3.35, 0.95, body, 12.5, TEXT)

# 4 user flow
s = prs.slides.add_slide(BLANK)
header(s, "03 / 使用流程", "从窗口到建议：四步完成")
steps = [
    ("01", "选择窗口", "QQ/微信聊天窗口"),
    ("02", "只读对方", "左右气泡分离，自己消息不进上下文"),
    ("03", "判断模式", "chat / decision / special"),
    ("04", "用户决定", "chat 复制/发送；其余自己处理"),
]
for i, (num, title, body) in enumerate(steps):
    x = 0.7 + i * 3.05
    shp = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(2.0), Inches(2.75), Inches(2.5))
    shp.fill.solid(); shp.fill.fore_color.rgb = PANEL
    shp.line.color.rgb = ACCENT
    text(s, x + 0.2, 2.15, 0.8, 0.5, num, 26, ACCENT, True)
    text(s, x + 0.2, 2.85, 2.35, 0.4, title, 16, TEXT, True)
    text(s, x + 0.2, 3.35, 2.35, 0.8, body, 11.5, MUTED)
text(s, 0.9, 5.35, 11.5, 0.6, "默认 Alt+Ctrl+Enter 确认发送，Ctrl+Alt+Space 重播；Web 可修改快捷键偏好（界面演示）。", 13, MUTED)

# 5 architecture
s = prs.slides.add_slide(BLANK)
header(s, "04 / 架构", "桌面端负责看见，Web 负责判断与展示")
boxes = [
    ("QQ / 微信窗口", 0.7, 2.2, 2.3, 0.9, ACCENT),
    ("WGC + OCR\nHUD", 3.3, 2.2, 2.3, 0.9, ACCENT),
    ("Web API\n11040", 5.9, 2.2, 2.3, 0.9, OK),
    ("规则 + LLM\n三模式", 8.5, 2.2, 2.3, 0.9, OK),
    ("TTS\n11004", 5.9, 4.2, 2.3, 0.9, WARN),
    ("语音 / 浏览器播放", 8.5, 4.2, 2.3, 0.9, WARN),
    ("reply-mode ONNX\n11021（辅助）", 3.3, 4.2, 2.3, 0.9, MUTED),
]
for label, x, y, w, h, color in boxes:
    shp = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shp.fill.solid(); shp.fill.fore_color.rgb = PANEL
    shp.line.color.rgb = color
    tf = shp.text_frame; tf.word_wrap = True
    p = tf.paragraphs[0]; p.alignment = PP_ALIGN.CENTER
    r = p.add_run(); r.text = label
    r.font.size = Pt(12.5); r.font.color.rgb = TEXT; r.font.name = "微软雅黑"
text(s, 0.9, 5.7, 11.5, 0.7, "桌面端不依赖虚拟人/动画；任一 sidecar 挂掉仍有降级路径。", 14, MUTED)

# 6 interface screenshot
s = prs.slides.add_slide(BLANK)
header(s, "05 / 界面", "桌面 HUD 与 Web 控制台")
picture(s, "hud-auto.png", 0.55, 1.8, 6.1, 4.0)
picture(s, "console-overview-final.png", 6.85, 1.8, 5.9, 4.0)
text(s, 0.7, 6.15, 5.9, 0.4, "HUD：对方消息 / 建议 / 发送确认", 11, MUTED)
text(s, 7.0, 6.15, 5.6, 0.4, "Web：回复记录 / 重要消息 / 人设 / 桌面连接", 11, MUTED)

# 7 data
s = prs.slides.add_slide(BLANK)
header(s, "06 / 数据与标注", "281 条已复核 + 1000 条候选池")
rows = [
    ["来源", "数量", "说明"],
    ["人工整理", "189", "真实场景，人工给标签"],
    ["定向合成", "79", "难例/边界，训练与验证"],
    ["OCR 日志", "13", "桌面真实识别样本"],
    ["已复核合计", "281", "reviewed=1"],
]
table(s, 0.7, 1.8, 6.7, 2.4, rows, [1.8, 1.3, 3.6], 12)
picture(s, "label-review-ui.png", 7.65, 1.8, 4.9, 2.9)
text(s, 0.8, 4.55, 11.6, 0.6, "候选池：1,000 条，全部人工复核；正式训练/指标仍用 281 条主集，避免模板同源泄漏。", 13, WARN)
bullets(s, 0.8, 5.2, 11.6, 1.3, [
    "标签：chat 174 / decision 57 / special 50；high 66",
    "AI 预标 label_llm → 人工确认 label → reviewed=1；GUI 支持 1/2/3、h、r",
    "诚实口径：281 条全部复核，不是 281 条全部人工原创；79 条为合成难例",
], 12)

# 8 model
s = prs.slides.add_slide(BLANK)
header(s, "07 / 模型", "两条路线：TF-IDF 基线 + TextCNN 神经")
rows = [
    ["模型", "accuracy", "macro-F1"],
    ["规则基线", "0.753", "0.611"],
    ["TF-IDF + LR", "0.849 ± 0.023", "0.809 ± 0.030"],
    ["TextCNN", "0.812 ± 0.022", "0.745 ± 0.037"],
    ["RoBERTa fine-tune*", "0.860", "0.841"],
]
table(s, 0.7, 1.85, 7.0, 2.4, rows, [2.6, 2.2, 2.2], 13)
panel(s, 8.0, 1.85, 4.5, 2.4, "结论", [
    "281 条小数据，TF-IDF 更稳",
    "TextCNN 容量过剩，没有更高",
    "保留两条路线，不伪造结果",
], OK)
bullets(s, 0.9, 4.65, 11.6, 1.6, [
    "TextCNN：字符 embedding + 2/3/4 卷积 + Dropout + 类别权重",
    "分层 train/val/test；special 只有 50 条，macro-F1 更能暴露问题",
    "测试 85 条含合成难例；* fine-tune test 仅 57 条，不可直接横向比较",
], 13)

# 9 training/deploy
s = prs.slides.add_slide(BLANK)
header(s, "08 / 训练、调参与部署", "代码、调参、ONNX 服务都有落点")
rows = [
    ["阶段", "做法", "证据"],
    ["训练", "TextCNN，5 seeds", "train_reply_mode_nn.py"],
    ["调参", "6 组 × 2 seeds", "tuning.json，最佳 0.838"],
    ["部署", "ONNX → 11021", "reply_mode_service/app.py"],
]
table(s, 0.7, 1.85, 8.0, 2.35, rows, [1.5, 3.0, 3.3], 12)
panel(s, 9.0, 1.85, 3.5, 2.35, "现场可验证", [
    "GET /health",
    "POST /predict",
    "start_all 启动 reply-mode",
], OK)
text(s, 0.9, 4.55, 11.5, 0.5, "部署定位：Web 前置安全预检 + LLM 失败兜底；最终发送仍由规则/用户确认。", 14, WARN)
text(s, 0.9, 5.2, 11.5, 1.0, "代码位置：\ncourse/train/train_reply_mode_nn.py（TextCNN / 训练 / ONNX）\ncourse/services/reply_mode_service/app.py（/health / /predict）", 12, MUTED)

# 10 engineering
s = prs.slides.add_slide(BLANK)
header(s, "09 / 工程难点", "不是“跑通一次”，而是处理真实桌面问题")
panel(s, 0.7, 1.8, 5.8, 2.2, "覆盖捕获", [
    "WGC 抓窗口，不靠屏幕截图",
    "被其他窗口覆盖仍可读",
    "最小化 / 独占全屏是边界",
])
panel(s, 6.9, 1.8, 5.6, 2.2, "只读对方", [
    "左右气泡分离",
    "自己的消息作为截断点",
    "旧消息不进入下一轮",
], OK)
panel(s, 0.7, 4.35, 5.8, 2.2, "不重复", [
    "文本指纹锁",
    "同一句不重复分析/播报",
    "发送后不把自己消息当新消息",
], WARN)
panel(s, 6.9, 4.35, 5.6, 2.2, "语音稳定", [
    "TTS 失败重试",
    "并发临时文件隔离",
    "失败显示文字仍可用",
], OK)

# 11 testing/limitations
s = prs.slides.add_slide(BLANK)
header(s, "10 / 测试与边界", "能跑、能演示，也知道哪里不行")
rows = [
    ["测试", "结果"],
    ["API 5 模式", "chat / decision / special / high 通过"],
    ["TTS 并发", "5/5 返回 audio_url"],
    ["桌面全流程", "普通/decision/special 可演示"],
    ["部署", "11021 /health /predict 通过"],
]
table(s, 0.7, 1.8, 7.2, 2.7, rows, [2.4, 4.4], 12)
panel(s, 8.2, 1.8, 4.3, 2.7, "限制", [
    "special 召回有限",
    "281 条不是大数据",
    "最小化/独占全屏抓不到",
    "快捷键 UI 仍为演示",
], WARN)
text(s, 0.9, 5.1, 11.6, 1.2, "评分对应：系统 20 / AI 30 / 效果 20 / 答辩 15 / 文档 15。\n答辩重点：功能完整、数据与训练有证据、指标诚实、现场能演示。", 13, MUTED)

# 12 thanks
s = prs.slides.add_slide(BLANK)
bg(s)
text(s, 0.9, 1.5, 11.5, 0.5, "总结", 16, ACCENT, True)
text(s, 0.9, 2.1, 11.5, 1.4, "让 AI 帮你看懂消息，\n但不替你做决定。", 34, TEXT, True)
text(s, 0.9, 4.1, 11.5, 0.7, "小零 · 聊天回复助手", 20, ACCENT)
text(s, 0.9, 5.6, 11.5, 0.5, "代码 / 数据 / 实验记录：D:\\AI_Pri_Ass", 12, MUTED)
text(s, 0.9, 6.15, 11.5, 0.5, "谢谢老师，欢迎提问", 16, TEXT)

out = ROOT / "docs" / "final" / "答辩PPT.pptx"
prs.save(str(out))
print(f"saved {out}, slides={len(prs.slides)}")




