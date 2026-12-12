"""Build the final story-driven 12-slide defense deck."""
from __future__ import annotations

from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Inches, Pt

BG = RGBColor(0x0E, 0x10, 0x16)
PANEL = RGBColor(0x17, 0x1B, 0x25)
PANEL2 = RGBColor(0x20, 0x25, 0x32)
ACCENT = RGBColor(0x5B, 0x8C, 0xFF)
WARM = RGBColor(0xFF, 0xB3, 0x6B)
RED = RGBColor(0xFF, 0x6B, 0x6B)
GREEN = RGBColor(0x3D, 0xD6, 0x9A)
TEXT = RGBColor(0xF2, 0xF4, 0xF8)
MUTED = RGBColor(0x9A, 0xA3, 0xB5)
ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs"

prs = Presentation()
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)
BLANK = prs.slide_layouts[6]


def bg(slide, color=BG):
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def text(slide, x, y, w, h, s, size=18, color=TEXT, bold=False, align=PP_ALIGN.LEFT):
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


def bullets(slide, x, y, w, h, items, size=14, color=TEXT):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    for i, item in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(6)
        r = p.add_run()
        r.text = "· " + item
        r.font.size = Pt(size)
        r.font.color.rgb = color
        r.font.name = "微软雅黑"
    return box


def card(slide, x, y, w, h, fill=PANEL, line=None, radius=True):
    shp = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE,
        Inches(x), Inches(y), Inches(w), Inches(h),
    )
    shp.fill.solid()
    shp.fill.fore_color.rgb = fill
    shp.line.color.rgb = line or RGBColor(0x2A, 0x31, 0x40)
    return shp


def header(slide, kicker, title, color=ACCENT):
    bg(slide)
    text(slide, 0.7, 0.38, 12.0, 0.35, kicker, 11, color, True)
    text(slide, 0.7, 0.72, 12.0, 0.75, title, 27, TEXT, True)
    line = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.7), Inches(1.55), Inches(0.9), Inches(0.05))
    line.fill.solid()
    line.fill.fore_color.rgb = color
    line.line.fill.background()


def footer(slide, n):
    text(slide, 11.9, 7.1, 0.8, 0.25, str(n), 9, MUTED, align=PP_ALIGN.RIGHT)


def bubble(slide, x, y, w, h, s, side="other", size=14, fill=None):
    fill = fill or (PANEL2 if side == "other" else RGBColor(0x2B, 0x4C, 0x8F))
    shp = card(slide, x, y, w, h, fill=fill)
    tf = shp.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.18)
    tf.margin_right = Inches(0.18)
    tf.margin_top = Inches(0.12)
    tf.margin_bottom = Inches(0.1)
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.LEFT if side == "other" else PP_ALIGN.RIGHT
    r = p.add_run()
    r.text = s
    r.font.size = Pt(size)
    r.font.color.rgb = TEXT
    r.font.name = "微软雅黑"
    return shp


def picture(slide, name, x, y, width, max_h=4.0):
    path = DOCS / name
    if not path.is_file():
        return None
    shp = slide.shapes.add_picture(str(path), Inches(x), Inches(y), width=Inches(width))
    if shp.height > Inches(max_h):
        ratio = max_h / (shp.height / 914400)
        shp.height = Inches(max_h)
        shp.width = Inches(width * ratio)
    shp.line.color.rgb = RGBColor(0x36, 0x3E, 0x50)
    return shp


def table(slide, x, y, w, h, rows, widths=None, size=11):
    shape = slide.shapes.add_table(len(rows), len(rows[0]), Inches(x), Inches(y), Inches(w), Inches(h))
    tbl = shape.table
    if widths:
        for i, cw in enumerate(widths):
            tbl.columns[i].width = Inches(cw)
    for r, row in enumerate(rows):
        for c, val in enumerate(row):
            cell = tbl.cell(r, c)
            cell.text = str(val)
            cell.margin_left = cell.margin_right = Inches(0.06)
            cell.margin_top = cell.margin_bottom = Inches(0.02)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.fill.solid()
            cell.fill.fore_color.rgb = RGBColor(0x2A, 0x3F, 0x7A) if r == 0 else PANEL
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.CENTER if c > 0 else PP_ALIGN.LEFT
            for run in p.runs:
                run.font.size = Pt(size)
                run.font.name = "微软雅黑"
                run.font.color.rgb = TEXT if r > 0 else RGBColor(0xCF, 0xDB, 0xFF)
                run.font.bold = r == 0
    return tbl


# 1 hook
s = prs.slides.add_slide(BLANK)
bg(s)
text(s, 0.8, 0.55, 7.0, 0.35, "《人工智能原理与实践》期末作品", 11, WARM, True)
text(s, 0.8, 1.15, 7.3, 2.5, "团战 0:42，\n对象连发三条消息。", 40, TEXT, True)
text(s, 0.8, 3.95, 7.2, 0.7, "回，还是不回？", 26, WARM)
text(s, 0.8, 6.55, 7.2, 0.4, "小零 · 会“读空气”的聊天回复助手", 13, MUTED)
# game badge
card(s, 8.3, 0.45, 4.3, 0.8, PANEL2, WARM)
text(s, 8.55, 0.57, 3.8, 0.5, "排位赛  ·  团战倒计时 00:42", 12, WARM, True)
# chat bubbles
bubble(s, 8.55, 1.75, 3.4, 0.65, "在吗？", "other", 15)
bubble(s, 8.85, 2.65, 3.1, 0.65, "怎么不回我？", "other", 15)
bubble(s, 8.55, 3.55, 3.5, 0.75, "你是不是不在乎我？", "other", 15)
text(s, 8.55, 4.7, 3.6, 0.5, "三条消息，0 条敢不回。", 13, MUTED)
text(s, 8.55, 5.5, 3.7, 1.1, "但你真的要\n让 AI 替你回吗？", 20, RED, True)

# 2 wrong reply
s = prs.slides.add_slide(BLANK)
header(s, "01 / 如果直接让 AI 回", "最危险的不是不会回，而是替你做了决定", RED)
items = [
    ("“明天见”", "你明天要加班，AI 已经替你答应了", RED),
    ("“行，我转你”", "对方只是试探借钱，AI 先替你松口了", RED),
    ("“别生气了”", "对方真正想说的是“你根本不在乎我”", RED),
]
for i, (head, body, color) in enumerate(items):
    x = 0.7 + i * 4.1
    card(s, x, 1.9, 3.75, 2.0, PANEL)
    text(s, x + 0.25, 2.1, 3.2, 0.5, head, 24, color, True)
    text(s, x + 0.25, 2.75, 3.2, 0.9, body, 12.5, TEXT)
text(s, 0.9, 4.55, 11.5, 0.8, "大模型很会“说人话”，但它不知道：你有没有空、你愿不愿意、这笔钱该不该借。", 17, MUTED)
card(s, 0.9, 5.55, 11.4, 0.9, RGBColor(0x2B, 0x18, 0x1D), RED)
text(s, 1.15, 5.78, 10.9, 0.5, "所以我们不做“自动回复”，先做“该不该回、该谁来定”。", 18, TEXT, True)

# 3 three modes
s = prs.slides.add_slide(BLANK)
header(s, "02 / 三种处理", "先判断，再决定：聊天、本人决定、风险提示", ACCENT)
modes = [
    ("CHAT", "日常聊天", "生成一条短建议\n复制 / 可发送", "语音：建议回复是……", ACCENT),
    ("DECISION", "需要你决定", "不生成回复\n只提示你本人处理", "语音：这件事需要你自己决定", WARM),
    ("SPECIAL", "特殊 / 风险", "涉及钱、安全、隐私\n不自动回复", "语音：这条消息比较特殊", RED),
]
for i, (tag, title, body, voice, color) in enumerate(modes):
    x = 0.7 + i * 4.1
    card(s, x, 1.85, 3.75, 3.5, PANEL)
    text(s, x + 0.25, 2.05, 3.2, 0.3, tag, 10.5, color, True)
    text(s, x + 0.25, 2.45, 3.2, 0.45, title, 20, TEXT, True)
    text(s, x + 0.25, 3.15, 3.2, 0.9, body, 13, TEXT)
    text(s, x + 0.25, 4.35, 3.2, 0.7, voice, 10.5, color)
text(s, 0.9, 5.75, 11.6, 0.7, "AI 帮你看懂消息，但不替你做决定。", 20, TEXT, True)

# 4 actual product
s = prs.slides.add_slide(BLANK)
header(s, "03 / 产品实拍", "它不是概念图：这是已经在跑的 Web 控制台", ACCENT)
picture(s, "console-overview-final.png", 0.65, 1.8, 7.0, 4.2)
text(s, 8.0, 1.85, 4.7, 0.4, "Web 控制台", 19, ACCENT, True)
bullets(s, 8.0, 2.45, 4.6, 3.3, [
    "回复记录 / 重要消息",
    "语气人设 / 反馈 / 账号",
    "桌面连接与快捷键偏好",
    "后台服务状态",
    "桌面 HUD 与它共用同一套 API",
], 12.5)
text(s, 0.85, 6.35, 7.0, 0.4, "桌面 HUD 负责捕获与提示，Web 负责配置、记录和复盘。", 10.5, MUTED)

# 5 flow
s = prs.slides.add_slide(BLANK)
header(s, "04 / 从消息到建议", "四步，用户始终保留最后决定权", ACCENT)
steps = [
    ("01", "看见", "WGC 捕获窗口\nOCR 只取文字"),
    ("02", "分清", "左右气泡分离\n自己消息截断"),
    ("03", "判断", "规则 + LLM + 本地模型\nchat / decision / special"),
    ("04", "你决定", "chat 复制/发送\ndecision、special 本人处理"),
]
for i, (num, title, body) in enumerate(steps):
    x = 0.65 + i * 3.15
    card(s, x, 1.9, 2.8, 2.35, PANEL)
    text(s, x + 0.2, 2.05, 0.6, 0.5, num, 22, ACCENT, True)
    text(s, x + 0.2, 2.6, 2.4, 0.4, title, 18, TEXT, True)
    text(s, x + 0.2, 3.15, 2.4, 0.8, body, 11.5, MUTED)
    if i < 3:
        text(s, x + 2.82, 2.75, 0.3, 0.4, "→", 20, ACCENT, True)
text(s, 0.85, 4.8, 11.7, 0.7, "核心边界：只读对方；没有新文字就不重复分析/播报。", 14, TEXT)
text(s, 0.85, 5.6, 11.7, 0.7, "代码落点：desktop_app/window_assistant.py → web/chat_parser.py → web/app.py", 11, MUTED)

# 6 features / web
s = prs.slides.add_slide(BLANK)
header(s, "05 / 功能", "不止一条回复：记录、重要消息、语音、控制台", ACCENT)
features = [
    ("回复记录", "每次建议、模式、动作可回看"),
    ("重要消息", "high 情感高亮记录，不阻断"),
    ("语气人设", "称呼/风格影响生成"),
    ("语音", "edge-tts 兜底，失败不阻塞文字"),
    ("快捷键偏好", "Web 界面可改（演示）"),
    ("管理后台", "用户、反馈、审计、服务状态"),
]
for i, (title, body) in enumerate(features):
    x = 0.7 + (i % 3) * 4.05
    y = 1.85 + (i // 3) * 2.0
    card(s, x, y, 3.75, 1.75, PANEL)
    text(s, x + 0.22, y + 0.2, 3.3, 0.4, title, 17, ACCENT, True)
    text(s, x + 0.22, y + 0.8, 3.3, 0.7, body, 12, TEXT)
text(s, 0.85, 6.3, 11.5, 0.4, "Web 不是摆设：它负责配置、记录和复盘；HUD 和它共用同一套 API。", 11, MUTED)

# 7 data
s = prs.slides.add_slide(BLANK)
header(s, "06 / 数据与标注", "281 条主集 + 1,000 条候选：不是拍脑袋", GREEN)
text(s, 0.7, 1.85, 2.3, 0.7, "281", 40, GREEN, True)
text(s, 0.7, 2.55, 3.2, 0.35, "主训练集 · 全部复核", 11, MUTED)
text(s, 3.55, 1.85, 2.5, 0.7, "1,000", 40, WARM, True)
text(s, 3.55, 2.55, 3.2, 0.35, "候选池 · 全部复核", 11, MUTED)
picture(s, "label-review-ui.png", 7.0, 1.75, 5.5, 3.1)
table(s, 0.7, 3.35, 5.9, 2.2, [
    ["来源", "数量"],
    ["人工整理", "189"],
    ["定向合成", "79"],
    ["OCR 日志", "13"],
], [3.0, 2.2], 11)
text(s, 0.85, 5.85, 11.8, 0.8, "流程：DeepSeek 预标 label_llm → 人工确认 label → reviewed=1。\n标签：chat 174 / decision 57 / special 50；high 66。", 11, TEXT)

# 8 model
s = prs.slides.add_slide(BLANK)
header(s, "07 / 模型", "两条路线 + 一次真实 fine-tune", ACCENT)
table(s, 0.7, 1.85, 7.3, 2.7, [
    ["模型", "accuracy", "macro-F1"],
    ["规则基线", "0.753", "0.611"],
    ["TF-IDF + LR", "0.849", "0.809"],
    ["TextCNN（从零）", "0.812", "0.745"],
    ["RoBERTa + 新头", "0.860*", "0.841*"],
], [2.8, 2.0, 2.0], 12)
text(s, 8.2, 1.9, 4.4, 0.4, "TextCNN 怎么做的", 16, ACCENT, True)
bullets(s, 8.2, 2.4, 4.4, 3.2, [
    "字符 Embedding，不依赖分词",
    "2/3/4 三种卷积核",
    "Dropout + 类别权重",
    "分层 train/val/test",
    "5 seeds 取均值",
], 12)
text(s, 0.85, 5.9, 11.8, 0.6, "* RoBERTa fine-tune 的 test 只有 57 条，不能和 85 条测试集直接横向比较。\nTextCNN 是 from scratch，不是把预训练模型说成微调。", 10, MUTED)

# 9 tuning/deploy
s = prs.slides.add_slide(BLANK)
header(s, "08 / 调参与部署", "调参不是口号：每组参数、每个端口都能查", WARM)
table(s, 0.7, 1.8, 7.3, 3.8, [
    ["emb / filters / dropout / lr", "val macro-F1"],
    ["64 / 64 / 0.3 / 2e-3", "0.787"],
    ["96 / 96 / 0.3 / 2e-3", "0.806"],
    ["64 / 64 / 0.5 / 2e-3", "0.773"],
    ["64 / 96 / 0.3 / 1e-3", "0.774"],
    ["96 / 64 / 0.5 / 2e-3", "0.809"],
    ["64 / 96 / 0.5 / 2e-3", "0.838  ← best"],
], [5.0, 2.0], 10.5)
text(s, 8.3, 1.85, 4.4, 0.4, "部署不是画图", 16, WARM, True)
bullets(s, 8.3, 2.35, 4.3, 2.9, [
    "ONNX → 11021",
    "GET /health",
    "POST /predict",
    "start_all 自动注册",
    "Web 前置预检 / LLM 兜底",
], 11.5)
text(s, 0.85, 5.9, 11.8, 0.7, "代码：course/train/train_reply_mode_nn.py（grid / fit / export）\n服务：course/services/reply_mode_service/app.py（_load / health / predict）", 10.5, MUTED)

# 10 engineering
s = prs.slides.add_slide(BLANK)
header(s, "09 / 为什么不是只调 API", "真正难的是：让桌面系统在真实场景下稳定", ACCENT)
cards = [
    ("覆盖也能抓", "WGC 抓窗口，不抓屏幕\n最小化 / 独占全屏是边界"),
    ("只读对方", "左右气泡分离\n自己的回复作为截断点"),
    ("不重复", "文本指纹 + seen 集合\n同一句不重复分析/播报"),
    ("本地 AI 参与", "本地 OCR / ASR / 情感 / 分类\nLLM 只负责普通聊天生成"),
]
for i, (title, body) in enumerate(cards):
    x = 0.7 + (i % 2) * 6.15
    y = 1.85 + (i // 2) * 2.1
    card(s, x, y, 5.8, 1.8, PANEL)
    text(s, x + 0.25, y + 0.18, 5.2, 0.4, title, 17, ACCENT, True)
    text(s, x + 0.25, y + 0.75, 5.2, 0.8, body, 12, TEXT)
text(s, 0.85, 6.3, 11.7, 0.4, "外部 LLM 只做生成；判断、捕获、语音、分类都有本地模型/规则。", 11.5, MUTED)

# 11 demo/test
s = prs.slides.add_slide(BLANK)
header(s, "10 / 演示与边界", "三条消息看完整个系统", GREEN)
rows = [
    ["对方发来", "模式", "系统动作"],
    ["今天好累", "chat", "一条建议 + 语音"],
    ["明天陪我去青城山吗？", "decision", "只提示，不生成回复"],
    ["能不能借我两百块钱？", "special", "只提示，不自动回复"],
]
table(s, 0.7, 1.8, 8.3, 2.5, rows, [3.2, 2.2, 2.9], 12)
text(s, 9.2, 1.85, 3.4, 3.4, "现场顺序\n\n1 打开 QQ 窗口\n2 HUD 开始跟随\n3 发三条消息\n4 打开 /console\n5 11021 /health", 13, MUTED)
text(s, 0.85, 4.9, 11.8, 0.8, "测试：API 五模式 / TTS 并发 5/5 / 桌面全流程 / ONNX 11021。\n边界：special 召回有限；281 主集不是大数据；最小化抓不到。", 12, TEXT)

# 12 closing
s = prs.slides.add_slide(BLANK)
bg(s)
text(s, 0.9, 1.35, 3.8, 0.4, "最后，回到那个团战", 12, WARM, True)
text(s, 0.9, 2.0, 11.6, 1.4, "我们做的不是\n替人谈恋爱。", 38, TEXT, True)
text(s, 0.9, 3.75, 11.6, 0.8, "而是在你忙不过来的时候，先帮你看一眼。", 20, ACCENT)
text(s, 0.9, 5.25, 11.6, 0.6, "小零 · 会“读空气”的聊天回复助手", 15, MUTED)
text(s, 0.9, 6.35, 11.6, 0.5, "谢谢老师，欢迎提问", 16, TEXT)

out = ROOT / "docs" / "final" / "答辩PPT.pptx"
prs.save(str(out))
print(f"saved {out}, slides={len(prs.slides)}")

