"""Final 14-slide, white-background defense deck.

Narrative:
  pain -> existing solutions -> no-hook constraint -> reply-correctness risk
  -> progressive evolution -> product/features -> data/model/deploy -> demo.
"""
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


def bubble(slide, x, y, w, h, s, size=14, fill=SOFT):
    shp = card(slide, x, y, w, h, fill, LINE)
    tf = shp.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.18)
    tf.margin_right = Inches(0.18)
    tf.margin_top = Inches(0.12)
    tf.margin_bottom = Inches(0.1)
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.LEFT
    r = p.add_run()
    r.text = s
    r.font.size = Pt(size)
    r.font.color.rgb = INK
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


PAGE = 1


def footer(slide, n=None):
    global PAGE
    PAGE += 1
    text(slide, 0.75, 7.23, 9.5, 0.22, "小零 · 会读空气的聊天回复助手", 8.5, MUTED)
    text(slide, 11.9, 7.23, 0.7, 0.22, str(PAGE), 8.5, MUTED, align=PP_ALIGN.RIGHT)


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
    return tbl


# 1 cover
s = prs.slides.add_slide(BLANK)
bg(s)
text(s, 0.75, 0.38, 11.8, 0.3, "《人工智能原理与实践》期末作品", 11, BLUE, True)
text(s, 0.75, 1.15, 11.8, 0.9, "小零 · 会“读空气”的聊天回复助手", 38, INK, True)
text(s, 0.75, 2.15, 11.8, 0.4, "组员：________　________　________　________　________", 13, MUTED)
line = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.75), Inches(3.05), Inches(1.2), Inches(0.06))
line.fill.solid(); line.fill.fore_color.rgb = BLUE; line.line.fill.background()
text(s, 0.75, 3.35, 7.0, 0.55, "让工具帮你看懂消息，但不替你做决定。", 17, BLUE, True)
text(s, 0.75, 6.65, 11.8, 0.35, "从一双手的困境出发", 9, MUTED)
# decorative product tags
for i, label in enumerate(["看见", "分清", "你决定"]):
    pill(s, 8.4 + i * 1.45, 1.65, 1.25, 0.48, label, SOFT2, BLUE, 10)
text(s, 8.4, 2.35, 3.9, 0.4, "窗口捕获 / 气泡分离 / 用户确认", 9.5, MUTED)
text(s, 0.75, 7.23, 9.5, 0.22, "小零 · 会读空气的聊天回复助手", 8.5, MUTED)
text(s, 11.9, 7.23, 0.7, 0.22, "1", 8.5, MUTED, align=PP_ALIGN.RIGHT)

# 2 question
s = prs.slides.add_slide(BLANK)
header(s, "01 / 一个真实场景", "你有没有遇到过这样一个问题？", BLUE)
text(s, 0.75, 1.75, 11.8, 0.7, "打团到最关键的时候，对象突然连发三条消息。", 20, INK)
bubble(s, 0.75, 2.75, 3.55, 0.85, "在吗？", 15)
bubble(s, 4.6, 2.75, 3.55, 0.85, "怎么不回我？", 15)
bubble(s, 8.45, 2.75, 3.55, 0.85, "你是不是不在乎我？", 15)
text(s, 0.75, 4.0, 11.8, 0.6, "大部分人会切回手机，老老实实回消息；心里想：要是有个不用切走、还能帮我把消息回了的工具就好了。", 14, MUTED)
text(s, 0.75, 4.95, 11.8, 0.5, "可是切回去，团战就输了。", 21, ORANGE, True)
card(s, 0.75, 5.8, 11.8, 0.9, RGBColor(0xFF, 0xF7, 0xEC), RGBColor(0xFF, 0xD1, 0xA6))
text(s, 1.02, 6.0, 11.2, 0.45, "真正的矛盾不是“不会回消息”，而是只有一双手，不能同时做两件事。", 15, INK, True)
footer(s)

# 3 Bilibili search transition
s = prs.slides.add_slide(BLANK)
header(s, "02 / 我开始找工具", "于是我去 B 站搜了一圈", BLUE)
oval = s.shapes.add_shape(MSO_SHAPE.OVAL, Inches(0.75), Inches(1.7), Inches(0.72), Inches(0.72))
oval.fill.solid(); oval.fill.fore_color.rgb = SOFT2; oval.line.color.rgb = BLUE
text(s, 0.94, 1.82, 0.35, 0.35, "?", 20, BLUE, True)
text(s, 1.6, 1.77, 4.2, 0.45, "我在想：有没有一个工具，能让我不切走？", 12, BLUE_DARK, True)
text(s, 0.75, 2.55, 4.7, 0.55, "于是打开 B 站，搜：", 14, INK)
card(s, 0.75, 3.05, 4.6, 0.55, SOFT, LINE)
text(s, 0.98, 3.17, 4.2, 0.3, "微信自动回复工具", 13, BLUE, True)
bullets(s, 0.75, 3.85, 4.6, 2.1, [
    "AI 接入、ClawBot、微信机器人……很多",
    "要么改客户端，要么面向群管",
    "自动回复有封号风险",
], 11.5)
text(s, 0.75, 6.0, 4.7, 0.5, "但没有一个适合“个人聊天 + 不切走”。", 11, RED, True)
picture(s, "bili-search-crop.png", 5.5, 1.62, 7.0, 4.8)
text(s, 5.55, 6.5, 6.9, 0.3, "B 站搜索结果（现场截屏）", 8.5, MUTED)
footer(s)

# 2 existing solutions / real need
s = prs.slides.add_slide(BLANK)
header(s, "04 / 现有方案", "市面上的“自动回复”，为什么不是我们想要的", ORANGE)
items = [
    ("Hook / 自动回复", "改客户端、监听消息\n有封号风险", "不是个人用户的首选"),
    ("群管 / 机器人", "自动回复、群发、管理\n个人聊天根本用不上", "需求不匹配"),
    ("真正想要的东西", "不切走、双手不离键盘\n只把回复这一步省掉", "这才是核心"),
]
for i, (title, body, note) in enumerate(items):
    x = 0.75 + i * 4.12
    card(s, x, 1.7, 3.85, 3.7, SOFT)
    text(s, x + 0.28, 1.95, 3.2, 0.4, title, 18, ORANGE if i < 2 else BLUE, True)
    text(s, x + 0.28, 2.65, 3.2, 1.0, body, 13, INK)
    detail = ["封号 / 改客户端 / 维护成本", "群发 / 管理 / 个人不需要", "不切屏 / 不离开键盘 / 只省一步"][i]
    text(s, x + 0.28, 3.65, 3.2, 0.5, detail, 10.5, MUTED)
    text(s, x + 0.28, 4.25, 3.2, 0.4, note, 10.5, BLUE_DARK)
    conclusion = ["结论：不碰", "结论：不做", "结论：只省回复这一步"][i]
    text(s, x + 0.28, 4.75, 3.2, 0.4, conclusion, 13, INK, True)
text(s, 0.75, 5.75, 11.8, 0.55, "真正的矛盾不是“不会回消息”，而是只有一双手，不能同时做两件事。", 17, INK, True)
card(s, 0.75, 6.4, 11.8, 0.55, RGBColor(0xFF, 0xF3, 0xE5), RGBColor(0xFF, 0xD1, 0xA6))
text(s, 0.98, 6.52, 11.3, 0.3, "我们要省掉的不是“回复”，而是切到微信、找到对话、再切回来的那几步。", 12, ORANGE, True)
footer(s, 2)

# 3 constraint: no hook
s = prs.slides.add_slide(BLANK)
header(s, "05 / 项目约束", "自动回复有封号风险，所以第一步就排除了 Hook", RED)
card(s, 0.75, 1.7, 5.8, 3.8, RGBColor(0xFF, 0xF0, 0xF0), RGBColor(0xF2, 0xB8, 0xB8))
text(s, 1.0, 1.92, 5.2, 0.4, "不能做的事", 17, RED, True)
bullets(s, 1.0, 2.45, 5.1, 2.7, [
    "不 hook 聊天客户端",
    "不注入消息协议",
    "不自动发送",
    "不替用户做承诺",
], 13)
card(s, 6.85, 1.7, 5.7, 3.8, SOFT2, RGBColor(0xC9, 0xD7, 0xFF))
text(s, 7.1, 1.92, 5.1, 0.4, "我们选的路", 17, BLUE, True)
bullets(s, 7.1, 2.45, 5.1, 2.7, [
    "纯视觉：WGC 抓窗口",
    "OCR 读屏幕文字",
    "像人一样看聊天窗口",
    "快捷键确认，用户保留发送权",
], 13)
text(s, 1.0, 4.45, 5.1, 0.45, "风险：封号 / 数据泄露 / 不可控", 10.5, RED, True)
text(s, 7.1, 4.45, 5.1, 0.45, "结果：只读屏幕 / 不自动发 / 用户确认", 10.5, BLUE_DARK, True)
text(s, 0.75, 5.85, 11.8, 0.55, "这是第一个工程选择：不碰底层，不赌封号。", 15, INK, True)
footer(s, 3)

# 4 reply correctness
s = prs.slides.add_slide(BLANK)
header(s, "06 / 回复正确性", "就算读到了，AI 帮你回的，真的是你想回的吗？", RED)
items = [
    ("对方：明天能陪我去青城山吗？", "AI：好的，明天见。", "你明天要加班，AI 已经替你答应了"),
    ("对方：能借我两千吗？", "AI：行，我转你。", "对方只是试探借钱，AI 先替你松口了"),
    ("对方：你是不是不在乎我？", "AI：别生气了。", "对方真正想说的是“你根本不在乎我”"),
]
for i, (question, head, body) in enumerate(items):
    x = 0.75 + i * 4.12
    card(s, x, 1.7, 3.85, 3.55, SOFT)
    text(s, x + 0.28, 1.9, 3.3, 0.5, question, 10.5, MUTED)
    text(s, x + 0.28, 2.35, 3.2, 0.5, head, 23, RED, True)
    text(s, x + 0.28, 3.1, 3.2, 0.8, body, 12.5, INK)
    asks = ["AI 应该先问：你明天有空吗？", "AI 应该先问：借多少、多久还？", "AI 应该先问：你现在最在意什么？"]
    text(s, x + 0.28, 4.0, 3.2, 0.5, asks[i], 9.5, BLUE_DARK)
text(s, 0.75, 5.5, 11.8, 0.7, "回复错了，不像搜索错了可以重来；消息发出去，可能就撤不回了。", 14, MUTED)
card(s, 0.75, 6.3, 11.8, 0.62, RGBColor(0xFF, 0xF0, 0xF0), RGBColor(0xF2, 0xB8, 0xB8))
text(s, 0.98, 6.42, 11.3, 0.35, "所以不能让 AI 直接替用户发送，必须先让用户确认。", 14, RED, True)
footer(s)

# 5 progressive solution
s = prs.slides.add_slide(BLANK)
header(s, "07 / 我们怎么走到今天", "不是一上来就 AI 自动回复，而是一步步收窄问题", BLUE)
steps = [
    ("01", "切屏回复", "打断游戏\n一双手做不了两件事"),
    ("02", "Hook 自动回复", "封号风险\n个人用户不需要群管"),
    ("03", "纯视觉读取", "WGC + OCR\n不碰客户端底层"),
    ("04", "AI 建议 + 确认", "只给建议\n用户按快捷键才发送"),
]
for i, (num, title, body) in enumerate(steps):
    x = 0.75 + i * 3.12
    card(s, x, 1.7, 2.85, 3.2, SOFT)
    text(s, x + 0.22, 1.88, 0.6, 0.5, num, 22, BLUE, True)
    text(s, x + 0.22, 2.4, 2.45, 0.4, title, 16.5, INK, True)
    text(s, x + 0.22, 2.95, 2.45, 0.85, body, 11.5, MUTED)
    result = ["结果：游戏输了，回复也慢", "拒绝：封号风险 > 自动化收益", "选择：只读屏幕，不碰协议", "边界：建议≠代发，用户确认"][i]
    text(s, x + 0.22, 3.75, 2.45, 0.55, result, 9.5, BLUE_DARK, True)
    if i < 3:
        text(s, x + 2.87, 2.85, 0.28, 0.4, "→", 18, BLUE, True)
text(s, 0.75, 5.35, 11.8, 0.5, "最后不是“自动回复”，而是分级处理：", 14, INK)
pill(s, 0.75, 5.95, 3.4, 0.55, "CHAT：一条建议 + 语音", SOFT2, BLUE)
pill(s, 4.45, 5.95, 3.4, 0.55, "DECISION：你自己决定", RGBColor(0xFF, 0xF3, 0xE5), ORANGE)
pill(s, 8.15, 5.95, 3.4, 0.55, "SPECIAL：不自动回", RGBColor(0xFF, 0xF0, 0xF0), RED)
footer(s, 5)

# 6 actual interface
s = prs.slides.add_slide(BLANK)
header(s, "08 / 真实界面", "它不是概念图：Web 控制台已经在跑", BLUE)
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
footer(s, 6)

# 7 features
s = prs.slides.add_slide(BLANK)
header(s, "09 / 功能", "不止一条回复：记录、重要消息、语音、控制台", BLUE)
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
footer(s, 7)

# 8 flow
s = prs.slides.add_slide(BLANK)
header(s, "10 / 从消息到建议", "四步，用户始终保留最后决定权", BLUE)
steps = [
    ("01", "看见", "WGC 捕获窗口\nOCR 只取文字", "WGC", "帧差异 / ROI"),
    ("02", "分清", "左右气泡分离\n自己消息截断", "OCR", "last_self_y 截断"),
    ("03", "判断", "规则 + LLM + 本地模型\nchat / decision / special", "AI", "规则 + 本地 ONNX"),
    ("04", "你决定", "chat 复制/发送\ndecision、special 本人处理", "USER", "确认键才发送"),
]
for i, (num, title, body, code, extra) in enumerate(steps):
    x = 0.75 + i * 3.12
    card(s, x, 1.7, 2.85, 3.55, SOFT)
    text(s, x + 0.22, 1.88, 0.6, 0.5, num, 22, BLUE, True)
    text(s, x + 0.22, 2.45, 2.45, 0.4, title, 18, INK, True)
    text(s, x + 0.22, 3.0, 2.45, 0.85, body, 11.5, MUTED)
    text(s, x + 0.22, 3.95, 2.45, 0.35, extra, 9.5, BLUE_DARK, True)
    pill(s, x + 0.22, 4.45, 1.1, 0.38, code, SOFT2, BLUE, 9)
    if i < 3:
        text(s, x + 2.87, 2.9, 0.28, 0.4, "→", 18, BLUE, True)
text(s, 0.75, 5.65, 11.8, 0.5, "只读对方；没有新文字就不重复分析/播报。", 14, INK, True)
text(s, 0.75, 6.25, 11.8, 0.35, "desktop_app/window_assistant.py → web/chat_parser.py → web/app.py", 10.5, MUTED)
footer(s, 8)

# 9 data
s = prs.slides.add_slide(BLANK)
header(s, "11 / 数据与标注", "281 条主集 + 1,000 条候选：不是拍脑袋", GREEN)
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
footer(s, 9)

# 10 model
s = prs.slides.add_slide(BLANK)
header(s, "12 / 模型", "两条路线 + 一次真实 fine-tune", BLUE)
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
footer(s, 10)

# 11 tuning/deploy
s = prs.slides.add_slide(BLANK)
header(s, "13 / 调参与部署", "调参不是口号：每组参数、每个端口都能查", ORANGE)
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
footer(s, 11)

# 12 engineering
s = prs.slides.add_slide(BLANK)
header(s, "14 / 为什么不是只调 API", "真正难的是：让桌面系统在真实场景下稳定", BLUE)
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
footer(s, 12)

# 13 demo/test
s = prs.slides.add_slide(BLANK)
header(s, "15 / 演示与边界", "三条消息看完整个系统", GREEN)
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
footer(s, 13)

# 14 closing
s = prs.slides.add_slide(BLANK)
bg(s)
text(s, 0.8, 0.55, 11.8, 0.3, "最后，回到那个团战", 11, ORANGE, True)
text(s, 0.8, 1.15, 11.8, 1.5, "我们做的不是\n替人谈恋爱。", 36, INK, True)
card(s, 0.8, 3.0, 11.8, 0.06, BLUE, BLUE, False)
text(s, 0.8, 3.35, 11.8, 0.8, "而是在你忙不过来的时候，先帮你看一眼。", 20, BLUE, True)
text(s, 0.8, 4.55, 11.8, 0.5, "小零 · 会读空气的聊天回复助手", 14, MUTED)
text(s, 0.8, 6.25, 11.8, 0.5, "谢谢老师，欢迎提问", 17, INK, True)
footer(s, 14)

# overview: the four-step process the teacher should follow
s = prs.slides.add_slide(BLANK)
header(s, "06 / 全流程", "按这个顺序讲：标注 → TextCNN → 调参 → 部署", BLUE)
steps = [
    ("01", "标注", "281 条主集\n3 类标签\n人工复核", GREEN),
    ("02", "训练", "字符级 TextCNN\n前向 / 反向 / 更新\n测试 0.812", BLUE),
    ("03", "调参", "6 组 × 2 seeds\n验证集 macro-F1\n最佳 0.838", ORANGE),
    ("04", "部署", "ONNX\n11021 /predict\nWeb 调用", BLUE_DARK),
]
for i, (num, title, body, color) in enumerate(steps):
    x = 0.75 + i * 3.12
    card(s, x, 1.7, 2.85, 3.7, SOFT)
    text(s, x + 0.22, 1.9, 0.6, 0.45, num, 21, color, True)
    text(s, x + 0.22, 2.45, 2.45, 0.4, title, 20, INK, True)
    text(s, x + 0.22, 3.05, 2.45, 1.0, body, 12, MUTED)
    ask = ["老师可能问：数据在哪？", "老师可能问：TextCNN 是什么？", "老师可能问：调了什么？", "老师可能问：怎么部署？"][i]
    text(s, x + 0.22, 3.95, 2.45, 0.55, ask, 9.5, BLUE_DARK, True)
    if i < 3:
        text(s, x + 2.87, 2.9, 0.28, 0.4, "→", 18, BLUE, True)
text(s, 0.75, 5.75, 11.8, 0.55, "每一页只回答 2–3 个简单问题；复杂公式不在 PPT 展开。", 14, INK, True)
text(s, 0.75, 6.4, 11.8, 0.4, "老师可以顺着“数据在哪 → 用什么模型 → 调了什么 → 怎么部署”问。", 10.5, MUTED)
footer(s)

# limitations
s = prs.slides.add_slide(BLANK)
header(s, "16 / 现在的不足", "我们只做了情侣聊天，不是所有关系都验证过", RED)
limits = [
    ("场景窄", "只覆盖情侣聊天\nhigh 词表也是情侣情感词\n兄弟/家人/同事没有验证"),
    ("交互边界", "快捷键每次会闪一下\n聊天软件前台/权限抢焦点\n全局热键偏好未完全落地"),
    ("数据与模型", "281 条主集，special 只有 50 条\nfine-tune test 只有 57 条\n不能吹稳定泛化"),
]
for i, (title, body) in enumerate(limits):
    x = 0.75 + i * 4.12
    card(s, x, 1.7, 3.85, 3.8, SOFT)
    text(s, x + 0.28, 1.95, 3.2, 0.4, title, 18, RED, True)
    text(s, x + 0.28, 2.65, 3.25, 1.4, body, 12.5, INK)
    note = ["先保证一个场景闭环", "前台焦点是系统限制", "真实标注成本高"][i]
    text(s, x + 0.28, 3.75, 3.25, 0.4, note, 10, MUTED)
text(s, 0.75, 5.9, 11.8, 0.5, "不是不知道，是这次先做窄，保证闭环能跑通。", 16, INK, True)
text(s, 0.75, 6.45, 11.8, 0.35, "这些边界不藏，老师问到我们直接承认。", 10.5, MUTED)
footer(s)

# history
s = prs.slides.add_slide(BLANK)
header(s, "17 / 为什么变成现在这样", "原题目没变，但实现范围收窄了", ORANGE)
history = [
    ("原题目", "基于文本情感分类的陪伴虚拟人系统"),
    ("最初想做", "虚拟人 + 流式语音输出 + Live2D 表情控制"),
    ("遇到的问题", "延迟/性能不达标；外壳和神经网络结合弱"),
    ("最后的调整", "收缩到文本判断 + 建议 + 用户确认；题目保留"),
]
for i, (tag, body) in enumerate(history):
    y = 1.7 + i * 0.95
    card(s, 0.75, y, 11.8, 0.78, SOFT if i % 2 == 0 else WHITE)
    text(s, 0.98, y + 0.2, 1.6, 0.35, tag, 11, ORANGE, True)
    text(s, 2.65, y + 0.18, 9.6, 0.4, body, 12.5, INK)
text(s, 0.75, 5.85, 11.8, 0.6, "不是推翻重来，是把不可控的“壳”先拿掉，保证系统能跑通、能解释。", 14, BLUE_DARK, True)
text(s, 0.75, 6.45, 11.8, 0.35, "踩过的坑：HUD 覆盖取到黑帧 / TTS 并发 WinError 32 / 1,000 条模板泄漏 / 快捷键抢焦点闪一下。", 9.5, MUTED)
footer(s)

# future
s = prs.slides.add_slide(BLANK)
header(s, "18 / 未来展望", "从一个场景，扩展到更多关系", GREEN)
future = [
    ("场景", "情侣 → 家人 / 朋友 / 同事\n同一套捕获和判断，换 high 词表与话术"),
    ("数据与模型", "更多真实聊天数据\nhigh 标签按关系重训\n个性化语气与边界"),
    ("工程", "修权限/热键闪屏\n跨平台、安装包\n等延迟允许再考虑虚拟人外壳"),
]
for i, (title, body) in enumerate(future):
    x = 0.75 + i * 4.12
    card(s, x, 1.7, 3.85, 3.8, SOFT)
    text(s, x + 0.28, 1.95, 3.2, 0.4, title, 18, GREEN, True)
    text(s, x + 0.28, 2.65, 3.25, 1.5, body, 12.5, INK)
    note = ["词表/话术要重新做", "先补真实数据再谈泛化", "先修权限，再谈虚拟人"][i]
    text(s, x + 0.28, 3.95, 3.25, 0.4, note, 10, MUTED)
text(s, 0.75, 5.9, 11.8, 0.5, "先把一个场景做通，再复制到更多关系；不急着把壳做大。", 15, INK, True)
footer(s)

# reorder: put the process block before product pages; keep engineering as backup
order = [0, 1, 2, 3, 4, 5, 6, 16, 10, 11, 12, 7, 8, 9, 13, 14, 17, 18, 19, 15]
sld_ids = list(prs.slides._sldIdLst)
for sid in sld_ids:
    prs.slides._sldIdLst.remove(sid)
for idx in order:
    prs.slides._sldIdLst.append(sld_ids[idx])
# engineering slide is backup only; do not show unless asked
prs.slides[14]._element.set("show", "0")
# renumber page numbers after reorder
for i, slide in enumerate(prs.slides, 1):
    for shp in slide.shapes:
        if shp.has_text_frame and shp.text.strip().isdigit() and shp.top > Inches(7.0):
            run = shp.text_frame.paragraphs[0].runs[0]
            run.text = str(i)

out = ROOT / "docs" / "final" / "答辩PPT.pptx"
prs.save(str(out))
print(f"saved {out}, slides={len(prs.slides)}")








