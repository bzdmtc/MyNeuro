"""Build the defense deck for 小零.

Run with the Office runtime Python (has python-pptx):
  & "C:\\Users\\bzdmtc\\AppData\\Local\\Programs\\DSH Desktop\\resources\\office-runtime\\primary-runtime\\dependencies\\python\\python.exe" scripts\\make_defense_ppt.py
"""
from __future__ import annotations

from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "小零_答辩.pptx"

BG = RGBColor(0x0B, 0x0C, 0x0E)
PANEL = RGBColor(0x17, 0x18, 0x1C)
PANEL2 = RGBColor(0x20, 0x21, 0x27)
LINE = RGBColor(0x2D, 0x2E, 0x35)
TEXT = RGBColor(0xF3, 0xF0, 0xE9)
MUTED = RGBColor(0x99, 0x95, 0x8D)
DIM = RGBColor(0x6D, 0x6B, 0x67)
ACCENT = RGBColor(0xFF, 0x5A, 0x4D)
GOLD = RGBColor(0xFF, 0xB0, 0x7C)
GREEN = RGBColor(0x71, 0xD9, 0xA1)

FONT = "Microsoft YaHei"
TITLE_FONT = "Cambria"
W, H = 13.333, 7.5


def rgb(hex_value: str) -> RGBColor:
    return RGBColor.from_string(hex_value)


def add_bg(slide):
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = BG


def text(slide, x, y, w, h, value, size=16, color=TEXT, bold=False,
         font=FONT, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, spacing=1.1):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.clear()
    tf.word_wrap = True
    tf.margin_left = 0
    tf.margin_right = 0
    tf.margin_top = 0
    tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    p = tf.paragraphs[0]
    p.alignment = align
    p.line_spacing = spacing
    run = p.add_run()
    run.text = value
    run.font.name = font
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    return box


def card(slide, x, y, w, h, fill=PANEL, line=LINE, radius=True):
    shape = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE,
        Inches(x), Inches(y), Inches(w), Inches(h),
    )
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill
    shape.line.color.rgb = line
    shape.line.width = Pt(0.8)
    if radius:
        shape.adjustments[0] = 0.08
    return shape


def eyebrow(slide, label):
    text(slide, 0.72, 0.38, 5.8, 0.25, label, 9, GOLD, True)
    text(slide, 0.72, 0.64, 11.8, 0.62, "", 30)


def title(slide, label, subtitle=None, accent=None):
    text(slide, 0.72, 0.35, 6.5, 0.25, "AI COMPANION / 2026", 9, GOLD, True)
    text(slide, 0.72, 0.62, 11.8, 0.6, label, 30, TEXT, True, TITLE_FONT)
    if subtitle:
        text(slide, 0.74, 1.24, 10.9, 0.34, subtitle, 11.5, MUTED)


def footer(slide, n):
    text(slide, 0.72, 7.12, 6.0, 0.2, "小零 · 聊天截图情感军师", 8, DIM)
    text(slide, 12.1, 7.12, 0.5, 0.2, f"{n:02d}", 8, DIM, align=PP_ALIGN.RIGHT)


def notes(slide, value):
    slide.notes_slide.notes_text_frame.text = value


def picture_contain(slide, path, x, y, w, h):
    if not path.is_file():
        card(slide, x, y, w, h, PANEL2)
        text(slide, x + .3, y + .3, w - .6, .3, "截图占位", 10, DIM)
        return
    slide.shapes.add_picture(str(path), Inches(x), Inches(y), width=Inches(w), height=Inches(h))
    # crop to fit 16:9-ish box without distortion
    pic = slide.shapes[-1]
    # python-pptx crop works in fractions of the source image
    target_ratio = w / h
    pic_ratio = pic.width / pic.height
    if pic_ratio > target_ratio:
        over = 1 - (target_ratio / pic_ratio)
        pic.crop_left = over / 2
        pic.crop_right = over / 2
    elif pic_ratio < target_ratio:
        over = 1 - (pic_ratio / target_ratio)
        pic.crop_top = over / 2
        pic.crop_bottom = over / 2


def build() -> None:
    prs = Presentation()
    prs.slide_width = Inches(W)
    prs.slide_height = Inches(H)
    blank = prs.slide_layouts[6]

    # 1 cover
    s = prs.slides.add_slide(blank); add_bg(s)
    # soft warm circle as motif
    glow = s.shapes.add_shape(MSO_SHAPE.OVAL, Inches(9.2), Inches(-1.4), Inches(5.8), Inches(5.8))
    glow.fill.solid(); glow.fill.fore_color.rgb = rgb("2A1717"); glow.line.fill.background()
    glow2 = s.shapes.add_shape(MSO_SHAPE.OVAL, Inches(10.6), Inches(3.4), Inches(4.1), Inches(4.1))
    glow2.fill.solid(); glow2.fill.fore_color.rgb = rgb("231518"); glow2.line.fill.background()
    text(s, 0.9, 1.1, 1.0, 0.3, "零", 36, ACCENT, True, TITLE_FONT)
    text(s, 0.9, 1.65, 8.8, 0.3, "AI COMPANION · PRIVATE BETA", 10, GOLD, True)
    text(s, 0.85, 2.15, 9.6, 1.55, "把难说的话，\n先在这里说清楚。", 48, TEXT, True, TITLE_FONT, spacing=1.05)
    text(s, 0.9, 4.02, 7.5, 0.75, "小零 · 聊天截图情感军师\n从一张聊天截图，到一句可以发送的回复。", 15, MUTED, spacing=1.5)
    text(s, 0.9, 5.16, 6.6, 0.3, "人工智能原理与实践 · 期末作品", 11, GOLD)
    text(s, 0.9, 6.55, 6.8, 0.25, "答辩人：____________    日期：2026.12", 9, DIM)
    notes(s, "开场 20 秒：我是做聊天场景的情绪助手。核心链路是：截图/语音→OCR/ASR→情绪理解→建议与回复→TTS/桌宠。今天重点讲系统、模型选型、人工评测和边界。")

    # 2 problem
    s = prs.slides.add_slide(blank); add_bg(s)
    title(s, "问题不是“没话说”，是“不知道怎么接”", "真实聊天里，用户需要的不是一段分析报告，而是一个能立刻使用的下一句。")
    items = [
        ("01", "不知道怎么回", "对方发来一长段情绪，用户怕说错、怕冷场，最后只回“嗯嗯”。"),
        ("02", "截图信息过载", "聊天截图里有时间、昵称、表情、上下文，真正的情绪信号藏在小字里。"),
        ("03", "语音/桌面打断", "切到另一个页面、打开工具、复制粘贴，思路已经断了。"),
    ]
    for i, (num, head, body) in enumerate(items):
        x = 0.72 + i * 4.18
        card(s, x, 1.92, 3.82, 3.5)
        text(s, x + .28, 2.2, .7, .3, num, 12, ACCENT, True, TITLE_FONT)
        text(s, x + .28, 2.72, 3.2, .4, head, 18, TEXT, True)
        text(s, x + .28, 3.28, 3.2, 1.55, body, 12.5, MUTED, spacing=1.5)
    text(s, 0.72, 5.85, 11.9, .55, "所以小零的产品边界是：不替用户发送，不诊断心理，只做“先接住情绪，再给出可编辑的草稿”。", 13, GOLD)
    footer(s, 2)
    notes(s, "强调产品边界：不是自动回复机器人，也不是心理诊断；只给草稿。这个边界也是安全设计的一部分。")

    # 3 architecture
    s = prs.slides.add_slide(blank); add_bg(s)
    title(s, "系统架构：把模型藏在可用的产品后面", "Web 是主入口，桌面端是陪伴层；模型服务独立启停、可降级。")
    boxes = [
        (0.72, 1.92, 2.55, 1.0, "浏览器 / 桌面", "聊天 · 截图 · 语音", ACCENT),
        (3.55, 1.92, 2.55, 1.0, "FastAPI 11040", "鉴权 · 会话 · 教练", GOLD),
        (6.38, 1.92, 2.55, 1.0, "SQLite / PG", "用户 · 会话 · 审计", GREEN),
        (9.21, 1.92, 3.0, 1.0, "模型服务", "ASR · 情感 · TTS · LLM", GOLD),
    ]
    for x, y, w, h, head, sub, c in boxes:
        card(s, x, y, w, h)
        text(s, x + .2, y + .18, w - .4, .25, head, 12, c, True)
        text(s, x + .2, y + .55, w - .4, .25, sub, 9.5, MUTED)
    for x in (3.18, 5.98, 8.78):
        text(s, x, 2.3, .3, .2, "→", 16, DIM)
    card(s, 0.72, 3.55, 5.8, 2.55, PANEL2)
    text(s, 1.0, 3.78, 5.2, .3, "截图教练链路", 13, TEXT, True)
    text(s, 1.0, 4.2, 5.2, 1.55, "Ctrl+Alt+Q 框选\n→ 预览窗口标题 / 尺寸\n→ 用户确认后 OCR\n→ DeepSeek 建议 + 3 条回复", 12, MUTED, spacing=1.7)
    card(s, 6.8, 3.55, 5.82, 2.55, PANEL2)
    text(s, 7.08, 3.78, 5.2, .3, "实时陪伴链路", 13, TEXT, True)
    text(s, 7.08, 4.2, 5.2, 1.55, "按住说话 → SenseVoice ASR\n→ RoBERTa4 情绪/意图\n→ DeepSeek / Qwen 回复\n→ CosyVoice2 / edge-tts", 12, MUTED, spacing=1.7)
    footer(s, 3)
    notes(s, "讲清两个入口和一个后端：Web/桌面只是壳，模型服务独立。这样任何一个模型挂了都能降级，系统还能演示。")

    # 4 product screenshot
    s = prs.slides.add_slide(blank); add_bg(s)
    title(s, "产品：从一张截图，到下一句", "演示路径：登录 → 实时教练 → 框选 → 预览 → 分析 → 复制 / 语音。")
    picture_contain(s, ROOT / "docs" / "ui-final-welcome2.png", 0.72, 1.72, 7.35, 4.75)
    card(s, 8.38, 1.72, 4.25, 4.75)
    steps = [
        ("01", "打开实时教练", "右上角入口；热键或按钮。"),
        ("02", "框选聊天区域", "全屏变暗，拖拽；显示尺寸。"),
        ("03", "预览再确认", "窗口标题 + 尺寸；不确认不 OCR。"),
        ("04", "分析 + 语音", "情绪/建议/3 条回复；桌宠播报。"),
    ]
    y = 2.0
    for num, head, sub in steps:
        text(s, 8.65, y, .55, .25, num, 10, ACCENT, True, TITLE_FONT)
        text(s, 9.25, y - .02, 3.0, .28, head, 11.5, TEXT, True)
        text(s, 9.25, y + .28, 3.0, .36, sub, 9.5, MUTED)
        y += .98
    footer(s, 4)
    notes(s, "这张图讲产品，不讲模型。强调“预览确认”这一步：用户知道截了什么，失败也有反馈。")

    # 5 coach screenshot
    s = prs.slides.add_slide(blank); add_bg(s)
    title(s, "截图教练：看得见、选得准", "从“按了热键但不知道发生了什么”，变成可确认的截图工作流。")
    picture_contain(s, ROOT / "docs" / "ui-e2e-final.png", 0.72, 1.72, 7.55, 4.8)
    card(s, 8.55, 1.72, 4.05, 4.8)
    text(s, 8.82, 1.98, 3.4, .3, "关键设计", 12, GOLD, True)
    text(s, 8.82, 2.4, 3.45, 3.6, "区域框选 + Enter / 按钮确认\n\n窗口源：枚举可见窗口，自动裁客户区\n\n监视：3/5/8 秒，红色边框\n\nOCR 增量：只有新文字才调用 LLM\n\n隐私：预览图分析后删除", 10.5, MUTED, spacing=1.55)
    footer(s, 5)
    notes(s, "这里讲工程工作量：不是直接抓屏，而是框选、窗口枚举、客户区裁剪、预览、监视和隐私清理。")

    # 6 AI pipeline
    s = prs.slides.add_slide(blank); add_bg(s)
    title(s, "AI 链路：每个模型只做自己擅长的事", "不是一个大模型包打天下，而是 5 个模型分工 + 兜底。")
    stages = [
        ("输入", "语音 / 截图", "麦克风、聊天窗口"),
        ("感知", "SenseVoice / OCR", "语音转文字、截图转文字"),
        ("理解", "RoBERTa4", "情绪、意图、攻击性"),
        ("生成", "DeepSeek / Qwen", "建议 + 回复草稿"),
        ("表达", "CosyVoice2 / edge", "语音 + Live2D 表情"),
    ]
    xs = [0.72, 3.22, 5.72, 8.22, 10.72]
    for i, (tag, head, sub) in enumerate(stages):
        x = xs[i]
        card(s, x, 2.15, 2.18, 2.05, PANEL2)
        text(s, x + .18, 2.38, .8, .22, tag, 8.5, GOLD, True)
        text(s, x + .18, 2.76, 1.82, .35, head, 11, TEXT, True)
        text(s, x + .18, 3.28, 1.82, .55, sub, 9, MUTED)
        if i < len(stages) - 1:
            text(s, x + 2.25, 2.9, .35, .3, "→", 17, DIM)
    text(s, 0.72, 4.65, 11.9, .35, "本地推理：ASR / OCR / 情感 / TTS；云端 / 本地双通道：DeepSeek / Qwen。", 12, GOLD)
    card(s, 0.72, 5.2, 11.9, .95, PANEL)
    text(s, 0.98, 5.42, 11.35, .45, "设计原则：能本地就本地；置信度低就回退规则；TTS 失败回退 edge；LLM 失败回退 Qwen。", 11, MUTED)
    footer(s, 6)
    notes(s, "这张是老师最可能追问的：为什么不用一个多模态大模型？回答：成本、延迟、可控性、可解释性；每个模型职责单一，失败可降级。")

    # 7 models table
    s = prs.slides.add_slide(blank); add_bg(s)
    title(s, "模型选型：为什么是它们", "选型标准：中文聊天、CPU/消费级 GPU 可跑、可量化、可降级、可解释。")
    rows = [
        ("SenseVoice Small int8", "语音识别", "中文/多语种、CPU 实时、CER 2.11%"),
        ("RoBERTa4", "情绪/意图/攻击性", "中文语义强；20k 银标 + 4 类；ONNX 15–21ms"),
        ("CosyVoice2-0.5B", "语音合成", "本地音色、情感指令；失败回退 edge-tts"),
        ("DeepSeek / Qwen2.5-3B", "回复生成", "云端质量优先；本地兜底保证断网可演"),
        ("RapidOCR", "截图 OCR", "中文聊天截图、CPU、与业务共引擎"),
    ]
    y = 1.78
    for i, (model, task, why) in enumerate(rows):
        card(s, 0.72, y, 11.9, 0.72, PANEL if i % 2 == 0 else PANEL2, LINE, False)
        text(s, 0.98, y + .16, 2.65, .3, model, 11.5, TEXT, True)
        text(s, 3.8, y + .17, 2.0, .3, task, 10, GOLD)
        text(s, 5.95, y + .17, 6.35, .3, why, 10, MUTED)
        y += .82
    footer(s, 7)
    notes(s, "不要背参数；讲取舍：为什么中文聊天选 RoBERTa、为什么 ASR 选 SenseVoice、为什么 TTS 用 Cosy 加 edge 兜底。")

    # 8 metrics
    s = prs.slides.add_slide(blank); add_bg(s)
    title(s, "训练与评测：不只“跑起来”，还要有数字", "已有 20k 银标训练实验；本轮新增 40 条人工金标 seed 评测。")
    stats = [("77.5%", "accuracy", TEXT), ("0.759", "macro-F1", GOLD), ("23.6ms", "情感 P50", GREEN), ("40", "人工金标 seed", MUTED)]
    for i, (num, label, c) in enumerate(stats):
        x = 0.72 + i * 3.0
        card(s, x, 1.78, 2.68, 1.2, PANEL2)
        text(s, x + .2, 1.95, 2.2, .45, num, 22, c, True, TITLE_FONT)
        text(s, x + .2, 2.48, 2.2, .25, label, 9, MUTED)
    card(s, 0.72, 3.28, 6.25, 3.12, PANEL)
    text(s, 1.0, 3.5, 5.6, .3, "人工金标逐类指标", 11, TEXT, True)
    text(s, 1.0, 3.9, 5.65, 2.1, "开心   0.900\n平静   0.733\n生气   0.462   ← 主要短板\n惊讶   0.941\n\n生气常被判“平静”：反讽/压抑式生气", 11.5, MUTED, spacing=1.55)
    card(s, 7.18, 3.28, 5.42, 3.12, PANEL)
    text(s, 7.46, 3.5, 4.85, .3, "怎么得到这个数字", 11, TEXT, True)
    text(s, 7.46, 3.9, 4.85, 2.15, "脚本：scripts/label_emotion_gui.py\n→ 人工点选 4 类标签\n→ eval_emotion.py 调 11020\n→ accuracy / macro-F1 / 混淆矩阵\n→ 结果：course/eval/results/emotion_gold.json", 10.5, MUTED, spacing=1.55)
    text(s, 0.72, 6.6, 11.9, .25, "历史训练：E5 20k 银标 sentiment acc 0.767 / macro-F1 0.689；金标 seed 用于检查线上真实表现，不冒充大规模金标。", 8.5, DIM)
    footer(s, 8)
    notes(s, "诚实讲：40 条只是 seed，不是最终 200 条。生气 recall 0.333 是明确短板；下一步补 100–200 条，按类补样。老师更看重你知道短板和怎么改。")

    # 9 engineering/security
    s = prs.slides.add_slide(blank); add_bg(s)
    title(s, "工程与安全：让演示不靠运气", "模型之外，系统还需要账号、权限、数据隔离、降级和可重复验收。")
    cols = [
        ("账号", "Argon2 + JWT\nHttpOnly Cookie\n单会话/轮换"),
        ("权限", "RBAC: user/admin\n接口级校验\n审计日志"),
        ("数据", "会话/消息入库\nSQLite → PostgreSQL\n用户隔离"),
        ("安全", "CSRF double-submit\n登录限流\n截图不长期落盘"),
    ]
    for i, (head, body) in enumerate(cols):
        x = 0.72 + i * 3.02
        card(s, x, 1.92, 2.72, 2.25, PANEL2)
        text(s, x + .2, 2.15, 2.3, .3, head, 14, GOLD, True, TITLE_FONT)
        text(s, x + .2, 2.62, 2.3, 1.25, body, 10.5, MUTED, spacing=1.6)
    card(s, 0.72, 4.52, 11.9, 1.55, PANEL)
    text(s, 1.0, 4.75, 11.4, .3, "可重复验收", 11, TEXT, True)
    text(s, 1.0, 5.15, 11.3, .6, "scripts/smoke_web.py：服务、登录、chat、ASR→LLM→TTS、coach、account/admin、桌宠心跳全链路；当前全部 PASS。", 10.5, MUTED)
    footer(s, 9)
    notes(s, "如果老师问“AI 之外做了什么”：账号/RBAC/CSRF/会话入库/审计/限流/降级/自动化验收。这些是项目完整性的分数。")

    # 10 closing
    s = prs.slides.add_slide(blank); add_bg(s)
    text(s, 0.72, 0.55, 6.0, .25, "LIMITS / NEXT", 9, GOLD, True)
    text(s, 0.72, 1.0, 10.5, .65, "知道边界，才能继续改进", 30, TEXT, True, TITLE_FONT)
    left = "现在还不够好的地方\n\n· 生气 recall 只有 0.333\n· 红色监视边框不跟随窗口移动\n· 微信/QQ 聊天区尚未智能裁剪\n· GPU 窗口 PrintWindow 可能黑帧\n· 说话人左右/群聊未分离"
    right = "下一步（按优先级）\n\n1. 扩到 100–200 条人工金标\n2. 补生气/反讽样本 + 阈值/规则\n3. WGC 兜底 + 聊天区裁剪\n4. 监视边框跟随 + 持久化\n5. 录音/演示兜底与最终文档"
    card(s, 0.72, 1.95, 5.85, 3.55, PANEL)
    text(s, 1.0, 2.2, 5.25, 3.05, left, 11, MUTED, spacing=1.65)
    card(s, 6.75, 1.95, 5.87, 3.55, PANEL)
    text(s, 7.03, 2.2, 5.3, 3.05, right, 11, MUTED, spacing=1.65)
    text(s, 0.72, 5.82, 11.9, .45, "谢谢，欢迎提问。", 24, GOLD, True, TITLE_FONT)
    text(s, 0.72, 6.45, 11.9, .25, "小零 · 让难说的话，先有一个可以修改的版本。", 10, DIM)
    footer(s, 10)
    notes(s, "收尾不要过度承诺：承认生气 recall 和窗口捕获的边界，给出明确的下一步。老师通常会问“如果模型错了怎么办”，回答：置信度/规则兜底、人工金标、错误分析、产品只给草稿。")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(OUT))
    print("saved", OUT)


if __name__ == "__main__":
    build()
