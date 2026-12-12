"""Final white-background, full-layout defense deck (12 slides)."""
from __future__ import annotations

from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Inches, Pt

BG = RGBColor(0xFF, 0xFF, 0xFF)
INK = RGBColor(0x16, 0x1A, 0x23)
MUTED = RGBColor(0x5E, 0x66, 0x75)
LINE = RGBColor(0xE1, 0xE6, 0xEF)
SOFT = RGBColor(0xF5, 0xF7, 0xFB)
SOFT2 = RGBColor(0xED, 0xF2, 0xFE)
BLUE = RGBColor(0x2F, 0x5B, 0xEA)
BLUE_DARK = RGBColor(0x1E, 0x3F, 0xA8)
ORANGE = RGBColor(0xE8, 0x89, 0x2B)
RED = RGBColor(0xD6, 0x45, 0x45)
GREEN = RGBColor(0x17, 0x8A, 0x5B)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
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


def text(slide, x, y, w, h, s, size=18, color=INK, bold=False, align=PP_ALIGN.LEFT):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = 0
    tf.margin_top = tf.margin_bottom = 0
    p = tf.paragraphs[0]
    p.alignment = align
    r = p.add_run()
    r.text = s
    r.font.size = Pt(size)
    r.font.bold = bold
    r.font.color.rgb = color
    r.font.name = "微软雅黑"
    return box


def bullets(slide, x, y, w, h, items, size=15, color=INK):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    for i, item in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(7)
        r = p.add_run()
        r.text = "· " + item
        r.font.size = Pt(size)
        r.font.color.rgb = color
        r.font.name = "微软雅黑"
    return box


def card(slide, x, y, w, h, fill=SOFT, line=LINE, radius=True):
    shp = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE,
        Inches(x), Inches(y), Inches(w), Inches(h),
    )
    shp.fill.solid()
    shp.fill.fore_color.rgb = fill
    shp.line.color.rgb = line
    return shp


def pill(slide, x, y, w, h, s, fill=SOFT2, color=BLUE, size=10.5):
    shp = card(slide, x, y, w, h, fill, fill)
    tf = shp.text_frame
    tf.margin_left = Inches(0.15)
    tf.margin_right = Inches(0.15)
    tf.margin_top = Inches(0.06)
    tf.margin_bottom = Inches(0.04)
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = s
    r.font.size = Pt(size)
    r.font.bold = True
    r.font.name = "微软雅黑"
    r.font.color.rgb = color
    return shp


def bubble(slide, x, y, w, h, s, size=14, color=INK, fill=SOFT, align=PP_ALIGN.LEFT):
    shp = card(slide, x, y, w, h, fill, LINE)
    tf = shp.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.18)
    tf.margin_right = Inches(0.18)
    tf.margin_top = Inches(0.12)
    tf.margin_bottom = Inches(0.1)
    p = tf.paragraphs[0]
    p.alignment = align
    r = p.add_run()
    r.text = s
    r.font.size = Pt(size)
    r.font.color.rgb = color
    r.font.name = "微软雅黑"
    return shp


def header(slide, kicker, title, color=BLUE):
    bg(slide)
    text(slide, 0.75, 0.38, 11.8, 0.3, kicker, 11, color, True)
    text(slide, 0.75, 0.68, 11.8, 0.62, title, 27, INK, True)
    line = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.75), Inches(1.36), Inches(0.9), Inches(0.06))
    line.fill.solid()
    line.fill.fore_color.rgb = color
    line.line.fill.background()
    footer_line = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.75), Inches(7.16), Inches(11.8), Inches(0.02))
    footer_line.fill.solid()
    footer_line.fill.fore_color.rgb = LINE
    footer_line.line.fill.background()


def footer(slide, n, label="小零 · 会读空气的聊天回复助手"):
    text(slide, 0.75, 7.23, 9.5, 0.22, label, 8.5, MUTED)
    text(slide, 11.9, 7.23, 0.7, 0.22, str(n), 8.5, MUTED, align=PP_ALIGN.RIGHT)


def picture(slide, name, x, y, width, max_h=4.8):
    path = DOCS / name
    if not path.is_file():
        return None
    shp = slide.shapes.add_picture(str(path), Inches(x), Inches(y), width=Inches(width))
    if shp.height > Inches(max_h):
        ratio = max_h / (shp.height / 914400)
        shp.height = Inches(max_h)
        shp.width = Inches(width * ratio)
    shp.line.color.rgb = LINE
    return shp


def table(slide, x, y, w, h, rows, widths=None, size=11, first_color=BLUE):
    shape = slide.shapes.add_table(len(rows), len(rows[0]), Inches(x), Inches(y), Inches(w), Inches(h))
    tbl = shape.table
    if widths:
        for i, cw in enumerate(widths):
            tbl.columns[i].width = Inches(cw)
    for r, row in enumerate(rows):
        for c, val in enumerate(row):
            cell = tbl.cell(r, c)
            cell.text = str(val)
            cell.margin_left = cell.margin_right = Inches(0.08)
            cell.margin_top = cell.margin_bottom = Inches(0.04)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.fill.solid()
            cell.fill.fore_color.rgb = first_color if r == 0 else (WHITE if r % 2 else SOFT)
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.CENTER if c > 0 else PP_ALIGN.LEFT
            for run in p.runs:
                run.font.size = Pt(size)
                run.font.name = "微软雅黑"
                run.font.color.rgb = WHITE if r == 0 else INK
                run.font.bold = r == 0
            cell.border = None
    return tbl


# 1 title + story hook
s = prs.slides.add_slide(BLANK)
bg(s)
text(s, 0.75, 0.38, 11.8, 0.3, "《人工智能原理与实践》期末作品", 11, BLUE, True)
text(s, 0.75, 0.78, 11.8, 0.75, "小零 · 会“读空气”的聊天回复助手", 34, INK, True)
text(s, 0.75, 1.58, 11.8, 0.35, "组员：________　________　________　________　________", 12, MUTED)
# game badge
card(s, 9.3, 0.72, 3.3, 0.62, RGBColor(0xFF, 0xF3, 0xE5), RGBColor(0xFF, 0xD1, 0xA6))
text(s, 9.52, 0.86, 2.9, 0.3, "排位赛 · 团战倒计时 00:42", 11, ORANGE, True)
text(s, 0.75, 2.45, 11.8, 0.55, "你有没有遇到过这样一个问题？", 25, BLUE, True)
text(s, 0.75, 3.05, 11.8, 0.9, "打团到最关键的时候，对象突然连发三条消息。\n回，团战要输；不回，感情要输。", 17, INK)
bubble(s, 0.75, 4.35, 3.55, 0.85, "在吗？", 15)
bubble(s, 4.6, 4.35, 3.55, 0.85, "怎么不回我？", 15)
bubble(s, 8.45, 4.35, 3.55, 0.85, "你是不是不在乎我？", 15)
text(s, 0.75, 5.55, 11.8, 0.55, "三条消息，0 条敢不回。", 13, MUTED)
text(s, 0.75, 6.05, 11.8, 0.7, "但你真的要让 AI 替你回吗？", 24, RED, True)
text(s, 0.75, 7.23, 9.0, 0.22, "小零 · 会读空气的聊天回复助手", 8.5, MUTED)
text(s, 11.9, 7.23, 0.7, 0.22, "1", 8.5, MUTED, align=PP_ALIGN.RIGHT)

# 2 wrong reply
s = prs.slides.add_slide(BLANK)
header(s, "01 / 如果直接让 AI 回", "最危险的不是不会回，而是替你做了决定", RED)
items = [
    ("“明天见”", "你明天要加班，AI 已经替你答应了"),
    ("“行，我转你”", "对方只是试探借钱，AI 先替你松口了"),
    ("“别生气了”", "对方真正想说的是“你根本不在乎我”"),
]
for i, (head, body) in enumerate(items):
    x = 0.75 + i * 4.12
    card(s, x, 1.7, 3.85, 3.55, SOFT)
    text(s, x + 0.28, 1.95, 3.2, 0.6, head, 27, RED, True)
    text(s, x + 0.28, 2.8, 3.2, 0.9, body, 13.5, INK)
    asks = ["AI 应该先问：你明天有空吗？", "AI 应该先问：借多少、多久还？", "AI 应该先问：你现在最在意什么？"]
    text(s, x + 0.28, 3.62, 3.2, 0.55, asks[i], 10.5, BLUE_DARK)
    text(s, x + 0.28, 4.22, 3.2, 0.35, "AI 直接回复", 10.5, MUTED)
text(s, 0.75, 5.65, 11.8, 0.8, "大模型很会“说人话”，但它不知道：你有没有空、你愿不愿意、这笔钱该不该借。", 15, MUTED)
card(s, 0.75, 6.35, 11.8, 0.62, RGBColor(0xFF, 0xF0, 0xF0), RGBColor(0xF2, 0xB8, 0xB8))
text(s, 0.98, 6.47, 11.3, 0.35, "所以我们不做“自动回复”，先做“该不该回、该谁来定”。", 15, RED, True)
footer(s, 2)

# 3 three modes
s = prs.slides.add_slide(BLANK)
header(s, "02 / 三种处理", "先判断，再决定：聊天、本人决定、风险提示", BLUE)
modes = [
    ("CHAT", "日常聊天", "生成一条短建议\n复制 / 可发送", "语音：建议回复是……", BLUE),
    ("DECISION", "需要你决定", "不生成回复\n只提示你本人处理", "语音：这件事需要你自己决定", ORANGE),
    ("SPECIAL", "特殊 / 风险", "涉及钱、安全、隐私\n不自动回复", "语音：这条消息比较特殊", RED),
]
for i, (tag, title, body, voice, color) in enumerate(modes):
    x = 0.75 + i * 4.12
    card(s, x, 1.7, 3.85, 4.15, SOFT)
    text(s, x + 0.28, 1.92, 3.2, 0.3, tag, 10.5, color, True)
    text(s, x + 0.28, 2.35, 3.2, 0.45, title, 22, INK, True)
    text(s, x + 0.28, 3.05, 3.2, 0.8, body, 14, INK)
    example = ["今天好累", "明天陪我去青城山吗？", "能不能借我两百？"][i]
    text(s, x + 0.28, 3.7, 3.2, 0.35, "例：" + example, 10.5, color, True)
    line = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x + 0.28), Inches(4.25), Inches(3.2), Inches(0.03))
    line.fill.solid(); line.fill.fore_color.rgb = LINE; line.line.fill.background()
    text(s, x + 0.28, 4.45, 3.2, 0.7, voice, 11, color)
text(s, 0.75, 6.2, 11.8, 0.5, "AI 帮你看懂消息，但不替你做决定。", 21, INK, True)
footer(s, 3)

# 4 real interface
s = prs.slides.add_slide(BLANK)
header(s, "03 / 真实界面", "不是概念图：Web 控制台已经在跑", BLUE)
picture(s, "console-overview-final.png", 0.75, 1.62, 7.8, 4.65)
text(s, 8.95, 1.65, 3.6, 0.4, "Web 控制台", 18, BLUE, True)
bullets(s, 8.95, 2.15, 3.55, 3.55, [
    "回复记录 / 重要消息",
    "语气人设 / 反馈 / 账号",
    "桌面连接与快捷键偏好",
    "服务健康状态",
    "HUD 与它共用同一套 API",
], 12.5)
card(s, 8.95, 5.6, 3.55, 0.65, SOFT2, RGBColor(0xC9, 0xD7, 0xFF))
text(s, 9.12, 5.75, 3.2, 0.3, "配置、记录、复盘都在这里", 10.5, BLUE_DARK, True)
text(s, 0.8, 6.45, 11.7, 0.4, "桌面 HUD 负责捕获与提示；Web 负责配置、记录和复盘。", 11, MUTED)
footer(s, 4)

# 5 flow
s = prs.slides.add_slide(BLANK)
header(s, "04 / 从消息到建议", "四步，用户始终保留最后决定权", BLUE)
steps = [
    ("01", "看见", "WGC 捕获窗口\nOCR 只取文字", "WGC"),
    ("02", "分清", "左右气泡分离\n自己消息截断", "OCR"),
    ("03", "判断", "规则 + LLM + 本地模型\nchat / decision / special", "AI"),
    ("04", "你决定", "chat 复制/发送\ndecision、special 本人处理", "USER"),
]
for i, (num, title, body, code) in enumerate(steps):
    x = 0.75 + i * 3.12
    card(s, x, 1.75, 2.85, 3.35, SOFT)
    text(s, x + 0.22, 1.92, 0.6, 0.5, num, 23, BLUE, True)
    text(s, x + 0.22, 2.5, 2.45, 0.4, title, 19, INK, True)
    text(s, x + 0.22, 3.05, 2.45, 0.9, body, 11.5, MUTED)
    extra = ["帧差异 / ROI", "last_self_y 截断", "规则 + 本地 ONNX", "确认键才发送"][i]
    text(s, x + 0.22, 3.95, 2.45, 0.35, extra, 9.5, BLUE_DARK, True)
    pill(s, x + 0.22, 4.45, 1.1, 0.38, code, SOFT2, BLUE, 9)
    if i < 3:
        text(s, x + 2.86, 2.9, 0.3, 0.4, "→", 18, BLUE, True)
text(s, 0.75, 5.65, 11.8, 0.6, "只读对方；没有新文字就不重复分析/播报。", 15, INK, True)
text(s, 0.75, 6.25, 11.8, 0.4, "desktop_app/window_assistant.py → web/chat_parser.py → web/app.py", 10.5, MUTED)
footer(s, 5)

# 6 features
s = prs.slides.add_slide(BLANK)
header(s, "05 / 功能", "不止一条回复：记录、重要消息、语音、控制台", BLUE)
features = [
    ("回复记录", "每次建议、模式、动作可回看"),
    ("重要消息", "high 情感高亮记录，不阻断"),
    ("语气人设", "称呼 / 风格影响生成"),
    ("语音", "edge-tts 兜底，失败不阻塞文字"),
    ("快捷键偏好", "Web 界面可改（演示）"),
    ("管理后台", "用户、反馈、审计、服务状态"),
]
for i, (title, body) in enumerate(features):
    x = 0.75 + (i % 3) * 4.12
    y = 1.62 + (i // 3) * 2.42
    card(s, x, y, 3.85, 2.15, SOFT)
    text(s, x + 0.25, y + 0.22, 3.3, 0.4, title, 18, BLUE, True)
    text(s, x + 0.25, y + 0.9, 3.3, 0.8, body, 12.5, INK)
text(s, 0.75, 6.55, 11.8, 0.35, "Web 负责配置、记录和复盘；HUD 和它共用同一套 API。", 10.5, MUTED)
footer(s, 6)

# 7 data
s = prs.slides.add_slide(BLANK)
header(s, "06 / 数据与标注", "281 条主集 + 1,000 条候选：不是拍脑袋", GREEN)
text(s, 0.75, 1.62, 2.2, 0.7, "281", 42, GREEN, True)
text(s, 0.75, 2.35, 3.2, 0.3, "主训练集 · 全部复核", 10.5, MUTED)
text(s, 3.55, 1.62, 2.3, 0.7, "1,000", 42, ORANGE, True)
text(s, 3.55, 2.35, 3.2, 0.3, "候选池 · 全部复核", 10.5, MUTED)
picture(s, "label-review-ui.png", 6.85, 1.55, 5.7, 3.35)
table(s, 0.75, 2.95, 5.7, 2.55, [
    ["来源", "数量"],
    ["人工整理", "189"],
    ["定向合成", "79"],
    ["OCR 日志", "13"],
], [3.0, 2.0], 11, GREEN)
text(s, 0.8, 5.75, 11.8, 0.7, "流程：DeepSeek 预标 label_llm → 人工确认 label → reviewed=1。\n标签：chat 174 / decision 57 / special 50；high 66。", 10.5, INK)
text(s, 0.8, 6.45, 11.8, 0.35, "1,000 候选全部复核；正式指标仍用 281 主集，避免模板同源泄漏。", 9.5, MUTED)
footer(s, 7)

# 8 model
s = prs.slides.add_slide(BLANK)
header(s, "07 / 模型", "两条路线 + 一次真实 fine-tune", BLUE)
table(s, 0.75, 1.65, 7.5, 3.0, [
    ["模型", "accuracy", "macro-F1"],
    ["规则基线", "0.753", "0.611"],
    ["TF-IDF + LR", "0.849", "0.809"],
    ["TextCNN（从零）", "0.812", "0.745"],
    ["RoBERTa + 新头", "0.860*", "0.841*"],
], [3.0, 2.1, 2.1], 12)
text(s, 8.65, 1.7, 3.8, 0.35, "TextCNN 怎么做的", 16, BLUE, True)
bullets(s, 8.65, 2.15, 3.7, 2.9, [
    "字符 Embedding，不依赖分词",
    "2/3/4 三种卷积核",
    "Dropout + 类别权重",
    "分层 train/val/test",
    "5 seeds 取均值",
], 12)
text(s, 0.8, 5.05, 11.8, 0.7, "* RoBERTa fine-tune 的 test 只有 57 条，不能和 85 条测试集直接横向比较。\nTextCNN 是 from scratch，不是把预训练模型说成微调。", 10, MUTED)
text(s, 0.8, 5.95, 11.8, 0.35, "代码：course/train/train_reply_mode_nn.py　/　course/train/finetune_reply_roberta.py", 10, BLUE_DARK)
footer(s, 8)

# 9 tuning/deploy
s = prs.slides.add_slide(BLANK)
header(s, "08 / 调参与部署", "调参不是口号：每组参数、每个端口都能查", ORANGE)
table(s, 0.75, 1.6, 7.7, 4.6, [
    ["emb / filters / dropout / lr", "val macro-F1"],
    ["64 / 64 / 0.3 / 2e-3", "0.787"],
    ["96 / 96 / 0.3 / 2e-3", "0.806"],
    ["64 / 64 / 0.5 / 2e-3", "0.773"],
    ["64 / 96 / 0.3 / 1e-3", "0.774"],
    ["96 / 64 / 0.5 / 2e-3", "0.809"],
    ["64 / 96 / 0.5 / 2e-3", "0.838  ← best"],
], [5.1, 2.2], 10.5)
text(s, 8.8, 1.65, 3.7, 0.35, "部署不是画图", 16, ORANGE, True)
bullets(s, 8.8, 2.1, 3.6, 3.3, [
    "ONNX → 11021",
    "GET /health",
    "POST /predict",
    "start_all 自动注册",
    "Web 前置预检 / LLM 兜底",
], 12)
text(s, 0.8, 6.45, 11.8, 0.35, "代码：train_reply_mode_nn.py（grid / fit / export）　|　reply_mode_service/app.py（_load / health / predict）", 9.5, MUTED)
footer(s, 9)

# 10 engineering
s = prs.slides.add_slide(BLANK)
header(s, "09 / 为什么不是只调 API", "真正难的是：让桌面系统在真实场景下稳定", BLUE)
engineer = [
    ("覆盖也能抓", "WGC 抓窗口，不抓屏幕\n最小化 / 独占全屏是边界"),
    ("只读对方", "左右气泡分离\n自己的回复作为截断点"),
    ("不重复", "文本指纹 + seen 集合\n同一句不重复分析/播报"),
    ("本地 AI 参与", "本地 OCR / ASR / 情感 / 分类\nLLM 只负责普通聊天生成"),
]
for i, (title, body) in enumerate(engineer):
    x = 0.75 + (i % 2) * 6.0
    y = 1.62 + (i // 2) * 2.55
    card(s, x, y, 5.7, 2.25, SOFT)
    text(s, x + 0.28, y + 0.2, 5.0, 0.4, title, 18, BLUE, True)
    text(s, x + 0.28, y + 0.85, 5.0, 1.0, body, 12.5, INK)
text(s, 0.8, 6.7, 11.8, 0.3, "外部 LLM 只做生成；判断、捕获、语音、分类都有本地模型/规则。", 10, MUTED)
footer(s, 10)

# 11 demo/test
s = prs.slides.add_slide(BLANK)
header(s, "10 / 演示与边界", "三条消息看完整个系统", GREEN)
table(s, 0.75, 1.65, 8.1, 2.8, [
    ["对方发来", "模式", "系统动作"],
    ["今天好累", "chat", "一条建议 + 语音"],
    ["明天陪我去青城山吗？", "decision", "只提示，不生成回复"],
    ["能不能借我两百块钱？", "special", "只提示，不自动回复"],
], [3.0, 2.0, 3.0], 12, GREEN)
card(s, 9.0, 1.65, 3.55, 2.8, SOFT2, RGBColor(0xC9, 0xD7, 0xFF))
text(s, 9.22, 1.85, 3.1, 0.3, "现场顺序", 12, BLUE_DARK, True)
text(s, 9.22, 2.25, 3.1, 1.9, "1 打开 QQ\n2 HUD 开始跟随\n3 发三条消息\n4 打开 /console\n5 11021 /health", 11, INK)
text(s, 0.8, 4.8, 11.8, 0.8, "测试：API 五模式 / TTS 并发 5/5 / 桌面全流程 / ONNX 11021。\n边界：special 召回有限；281 主集不是大数据；最小化抓不到。", 11, INK)
footer(s, 11)

# 12 closing
s = prs.slides.add_slide(BLANK)
bg(s)
text(s, 0.8, 0.55, 11.8, 0.3, "最后，回到那个团战", 11, ORANGE, True)
text(s, 0.8, 1.15, 11.8, 1.5, "我们做的不是\n替人谈恋爱。", 36, INK, True)
card(s, 0.8, 3.0, 11.8, 0.06, BLUE, BLUE, False)
text(s, 0.8, 3.35, 11.8, 0.8, "而是在你忙不过来的时候，先帮你看一眼。", 20, BLUE, True)
text(s, 0.8, 4.55, 11.8, 0.5, "小零 · 会“读空气”的聊天回复助手", 14, MUTED)
text(s, 0.8, 6.25, 11.8, 0.5, "谢谢老师，欢迎提问", 17, INK, True)
footer(s, 12)

out = ROOT / "docs" / "final" / "答辩PPT.pptx"
prs.save(str(out))
print(f"saved {out}, slides={len(prs.slides)}")

