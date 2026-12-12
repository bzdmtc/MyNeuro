"""Generate the 15-slide defense deck."""
from __future__ import annotations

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


def bullets(slide, x, y, w, h, items, size=16):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    for i, item in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(8)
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
    text(slide, 0.7, 0.45, 11.8, 0.4, kicker, 12, ACCENT, True)
    text(slide, 0.7, 0.8, 11.8, 0.8, title, 28, TEXT, True)
    line = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.7), Inches(1.62), Inches(1.2), Inches(0.05))
    line.fill.solid()
    line.fill.fore_color.rgb = ACCENT
    line.line.fill.background()


def footer(slide, n):
    text(slide, 11.8, 7.05, 1.0, 0.3, str(n), 10, MUTED, align=PP_ALIGN.RIGHT)


def table(slide, x, y, w, h, rows, col_widths=None, size=12, header_color=ACCENT):
    shape = slide.shapes.add_table(len(rows), len(rows[0]), Inches(x), Inches(y), Inches(w), Inches(h))
    tbl = shape.table
    if col_widths:
        for i, cw in enumerate(col_widths):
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


# 1 cover
s = prs.slides.add_slide(BLANK)
bg(s)
text(s, 0.9, 1.5, 11.5, 0.5, "《人工智能原理与实践》期末大作业", 18, ACCENT, True)
text(s, 0.9, 2.15, 11.5, 1.6, "会“读空气”的聊天回复助手", 46, TEXT, True)
text(s, 0.9, 3.6, 11.5, 0.8, "面向早期关系的窗口消息理解与回复决策系统", 22, MUTED)
text(s, 0.9, 5.4, 11.5, 0.5, "姓名：________　　学号：________　　2026-11", 14, MUTED)
text(s, 0.9, 6.3, 11.5, 0.4, "ZerolanLiveRobot v2.3.0 + SenseVoice + DeepSeek + RoBERTa + ONNX", 12, MUTED)

# 2 background
s = prs.slides.add_slide(BLANK)
header(s, "01 / 背景", "为什么改造 ZerolanLiveRobot")
panel(s, 0.7, 1.9, 5.8, 2.2, "原项目的优点", [
    "事件驱动 + HTTP Pipeline，工程完整",
    "窗口捕获 / OCR / 语音链路齐全",
    "MIT 协议，适合二次开发",
])
panel(s, 6.9, 1.9, 5.7, 2.2, "问题：模型栈停留在 2023–2024", [
    "ASR：Paraformer / Whisper-1（中文标点弱）",
    "TTS：GPT-SoVITS 2023 fork（部署重）",
    "LLM：ChatGLM3 / Qwen-7B（本地质量一般）",
], WARN)
bullets(s, 0.9, 4.5, 11.5, 2.0, [
    "课程要求：改造已有项目必须新增/显著增强 AI 模块",
    "直接部署 = 工程集成，AI 工作量为 0；必须自己训练、评估、优化",
    "策略：不重写框架，旁路 sidecar + 6 个文件补丁，核心 AI 自研",
], 16)
footer(s, 2)

# 3 strategy
s = prs.slides.add_slide(BLANK)
header(s, "02 / 方案", "三件事：换模型、训模型、接决策")
panel(s, 0.7, 1.9, 3.8, 3.9, "① 换模型栈", [
    "ASR → SenseVoice-Small int8",
    "TTS → CosyVoice2-0.5B（本地）",
    "LLM → DeepSeek API",
    "VAD → pre-roll/hangover",
])
panel(s, 4.8, 1.9, 3.8, 3.9, "② 训一个模型", [
    "DanmakuAffect",
    "RoBERTa 多任务",
    "20k 银标",
    "ONNX + hybrid4",
], OK)
panel(s, 8.9, 1.9, 3.7, 3.9, "③ 接三个决策点", [
    "TTS 情感选择",
    "弹幕门控",
    "意图路由（已接）",
], WARN)
text(s, 0.9, 6.2, 11.5, 0.5, "原则：能用 HTTP 旁路解决的，不改原仓库；必须改的 ≤150 行。", 14, MUTED)

# 4 architecture
s = prs.slides.add_slide(BLANK)
header(s, "03 / 架构", "旁路增强：原框架只做编排")
boxes = [
    ("说话/弹幕", 0.7, 2.2, 2.2, 0.9),
    ("VAD + ASR\n11001", 3.2, 2.2, 2.2, 0.9),
    ("DanmakuAffect\n11020", 5.7, 2.2, 2.2, 0.9),
    ("策略\n门控/情感", 8.2, 2.2, 2.0, 0.9),
    ("DeepSeek", 10.5, 2.2, 2.0, 0.9),
    ("TTS\n11005", 5.7, 4.2, 2.2, 0.9),
    ("语音 +\n扬声器", 8.2, 4.2, 2.2, 0.9),
    ("看板 11030", 10.5, 4.2, 2.0, 0.9),
]
for label, x, y, w, h in boxes:
    shp = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shp.fill.solid(); shp.fill.fore_color.rgb = PANEL
    shp.line.color.rgb = ACCENT
    tf = shp.text_frame; tf.word_wrap = True
    p = tf.paragraphs[0]; p.alignment = PP_ALIGN.CENTER
    r = p.add_run(); r.text = label; r.font.size = Pt(13); r.font.color.rgb = TEXT; r.font.name = "微软雅黑"
text(s, 0.9, 5.8, 11.5, 0.5, "每个 sidecar 独立 venv，HTTP 隔离；任一服务挂掉都有降级。", 14, MUTED)

# 5 model replacement table
s = prs.slides.add_slide(BLANK)
header(s, "04 / 替换", "模型栈替换清单")
rows = [
    ["模块", "原方案", "新方案", "理由"],
    ["ASR", "Paraformer / Whisper-1", "SenseVoice-Small int8", "中文/粤语强、带标点、CPU 快"],
    ["LLM", "ChatGLM3 / Qwen-7B", "DeepSeek-chat", "中文强、便宜、低延迟"],
    ["TTS", "GPT-SoVITS 2023", "CosyVoice2-0.5B（本地）", "克隆/情感，首句 1.8 s"],
    ["VAD", "webrtcvad", "+pre-roll/hangover", "减少吞字"],
    ["情感", "LLM 每次调用", "本地 RoBERTa ONNX", "0.6–1.5s → 15–21ms"],
]
table(s, 0.7, 1.9, 11.9, 4.2, rows, [1.4, 3.2, 3.2, 4.1], 13)
text(s, 0.9, 6.3, 11.5, 0.4, "注：CosyVoice2 用 torch 2.11+cu128 跑通；启动加载 15 s，首句 1.8 s；edge-tts 保留兜底。", 11, MUTED)

# 6 data
s = prs.slides.add_slide(BLANK)
header(s, "05 / 数据", "20,270 条语料 + 20k 银标")
panel(s, 0.7, 1.9, 5.7, 2.5, "采集与清洗", [
    "B 站公开视频弹幕 XML（无登录、无 UID）",
    "20,270 条去重文本，20 个视频，平均 10.2 字",
    "长度 2–40、去 URL、去纯符号、保留中文",
])
panel(s, 6.8, 1.9, 5.8, 2.5, "标注", [
    "规范：情感/意图/攻击性 + 边界例子",
    "DeepSeek 银标 19,997 条（两遍一致优先）",
    "定向补样 391 条（指挥/提问/求互动）",
], OK)
text(s, 0.9, 4.8, 11.5, 0.4, "合规：只处理公开文本、去标识、不二次分发、仅课程研究。", 13, MUTED)
bullets(s, 0.9, 5.3, 11.5, 1.4, [
    "人工抽检 50 条：约 92% 标注可接受；争议集中在反讽/玩梗",
    "切分：随机分层 8:1:1，2,001 条测试集",
], 14)

# 7 reply-mode labeling
s = prs.slides.add_slide(BLANK)
header(s, "06 / 人工标注", "281 条回复决策数据：AI 预标 + 人工复核")
rows = [
    ["来源", "条数", "用途"],
    ["人工整理", "189", "真实聊天场景，人工给标签"],
    ["定向合成", "79", "难例/边界，仅训练与验证"],
    ["OCR 日志", "13", "桌面真实识别样本"],
    ["合计 / 已复核", "281 / 281", "reviewed=1，CSV 为唯一真源"],
]
table(s, 0.7, 1.85, 7.2, 2.15, rows, [1.8, 1.8, 3.6], 12)
panel(s, 8.2, 1.85, 4.3, 2.15, "标签口径", [
    "chat：日常闲聊/情绪",
    "decision：需要本人决定",
    "special：钱/安全/隐私等风险",
    "high 是重要度，不等于阻断",
], OK)
bullets(s, 0.9, 4.35, 11.6, 1.5, [
    "流程：DeepSeek 预标 label_llm → 人工确认 label → reviewed=1；GUI 支持 1/2/3、h、r 快捷键",
    "分布：chat 174 / decision 57 / special 50；high 66 条",
    "候选池 1,000：281 已复核 + 719 待人工审批（GUI 可继续审）",
    "模型：char TF-IDF + 类别加权 LogisticRegression，5 seeds；accuracy 0.849±0.023，macro-F1 0.809±0.030",
    "规则基线：accuracy 0.753，macro-F1 0.611；测试 85 条含合成难例，special recall 仍有限",
], 13)
text(s, 0.9, 6.45, 11.5, 0.4, "诚实口径：281 条全部人工复核，但不是 281 条全人工原创；79 条为定向合成难例。", 10.5, WARN)

# 8 model
s = prs.slides.add_slide(BLANK)
header(s, "07 / 训练与部署", "从 281 条到 ONNX：训练、调参、部署")
rows = [
    ["模型", "accuracy", "macro-F1"],
    ["规则基线", "0.753", "0.611"],
    ["TF-IDF + LR", "0.849 ± 0.023", "0.809 ± 0.030"],
    ["TextCNN（神经）", "0.812 ± 0.022", "0.745 ± 0.037"],
]
table(s, 0.7, 1.85, 7.2, 2.15, rows, [2.6, 2.3, 2.3], 13)
panel(s, 8.2, 1.85, 4.3, 2.15, "调参与部署", [
    "6 组超参 × 2 seeds 选验证集",
    "最佳：emb64 / filters96 / dropout0.5",
    "5 seeds 最终测试",
    "ONNX → 11021 /predict",
], OK)
bullets(s, 0.9, 4.35, 11.6, 1.8, [
    "切分：分层 train / validation / test；字符级 TextCNN，类别权重处理 special 稀缺",
    "训练：AdamW、早停；调参：验证集 macro-F1；最终：5 seeds 均值 ± 标准差",
    "部署：ONNX Runtime sidecar 11021，/health 与 /predict 已实测；生产仍由 LLM + 安全规则决定",
    "诚实结论：281 条小数据下 TextCNN 没有超过 TF-IDF；保留两条路线，不伪造神经模型优势",
], 13)
text(s, 0.9, 6.55, 11.6, 0.3, "完整记录：docs/神经网络流程_训练调参部署.md", 10.5, MUTED)

# 9 model
s = prs.slides.add_slide(BLANK)
header(s, "08 / 模型", "DanmakuAffect：一个编码器，三个任务")
rows = [
    ["任务", "类别", "用途"],
    ["情感", "开心 / 平静 / 生气 / 惊讶", "TTS 情感语音"],
    ["意图", "提问 / 求互动 / 指挥 / 吐槽", "回不回、要不要调工具"],
    ["攻击性", "正常 / 攻击", "过滤、降级、避免激化"],
]
table(s, 0.7, 1.9, 11.9, 2.4, rows, [1.6, 5.3, 5.0], 14)
bullets(s, 0.9, 4.7, 11.5, 1.8, [
    "主干：hfl/chinese-roberta-wwm-ext（12 层，768 维）",
    "结构：共享编码器 + 3 个任务头；sqrt 类别权重；8–10 epochs，lr 1e-5",
    "长尾合并：难过→平静、打招呼→吐槽（4+4+2）",
], 15)

# 8 training/optimization
s = prs.slides.add_slide(BLANK)
header(s, "09 / 优化", "从 4.7k 到 20k：指标怎么涨的")
rows = [
    ["版本", "数据", "sentiment F1", "intent F1", "toxic F1"],
    ["RoBERTa 4.7k", "4.7k 银标", "0.647", "0.673", "0.720"],
    ["RoBERTa 8.7k + 4 类", "8.7k + 定向补样", "0.683", "0.718", "0.632"],
    ["RoBERTa 20k + 4 类", "19,997 银标", "0.689", "0.695", "0.704"],
]
table(s, 0.7, 1.9, 11.9, 2.6, rows, [3.2, 3.4, 1.9, 1.7, 1.7], 13)
bullets(s, 0.9, 4.9, 11.5, 1.8, [
    "长尾合并解决 macro-F1 被 3% 类别拖死的问题",
    "sqrt 类别权重 + 定向补样，缓解“指挥/提问”稀缺",
    "hybrid4：模型置信度 <0.6 时回退规则（“太菜了”→生气）",
], 14)

# 9 deployment
s = prs.slides.add_slide(BLANK)
header(s, "10 / 部署", "ONNX + FastAPI：CPU 15–21 ms")
panel(s, 0.7, 1.9, 3.8, 3.6, "模型", [
    "RoBERTa 4 类 → ONNX",
    "407 MB（FP32）",
    "CPU 单条 15–21 ms",
    "INT8 尝试：shape inference 失败，列为后续",
])
panel(s, 4.8, 1.9, 3.8, 3.6, "服务", [
    "FastAPI /emotion/predict",
    "11020，独立 venv",
    "hybrid4 一键切换",
    "健康检查 + 规则兜底",
], OK)
panel(s, 8.9, 1.9, 3.7, 3.6, "系统", [
    "agent/api.py 情感 hook",
    "bot.py 弹幕门控",
    "看板 11030",
    "TTS 缓存预热",
], WARN)

# 10 three hooks
s = prs.slides.add_slide(BLANK)
header(s, "11 / 接入", "模型不是挂件：三个决策点")
panel(s, 0.7, 1.9, 3.8, 3.9, "① 情感 → TTS", [
    "原：每次回复多调一次 LLM",
    "现：本地模型 15–21 ms",
    "收益：token=0，延迟 -0.6~1.5s",
])
panel(s, 4.8, 1.9, 3.8, 3.9, "② 弹幕门控", [
    "提问/指挥/求互动/攻击/生气必回",
    "开心 50% 抽样，其他 8%",
    "5 s 限流；服务挂掉默认回",
], OK)
panel(s, 8.9, 1.9, 3.7, 3.9, "③ 意图路由", [
    "“打开浏览器” → 指挥",
    "“你会打开浏览器吗” → 提问 → 聊天",
    "服务挂掉回退关键词",
], WARN)

# 11 results
s = prs.slides.add_slide(BLANK)
header(s, "12 / 结果", "关键指标")
rows = [
    ["指标", "结果", "对比"],
    ["ASR CER（50 条合成）", "2.11%", "P50 78.5 ms"],
    ["情感选择", "15–21 ms", "原 LLM 0.6–1.5 s"],
    ["端到端首句", "2.57–3.38 s", "<3 s 目标"],
    ["模型测试", "sent 0.689 / intent 0.695", "2,001 条"],
    ["显存/设备", "CPU（ASR/情感）", "5070Ti 只跑训练"],
]
table(s, 0.7, 1.9, 11.9, 3.4, rows, [4.2, 4.2, 3.5], 13)
text(s, 0.9, 5.7, 11.5, 0.6, "LLM 0.7–2.1 s；Cosy 首句 1.8 s；edge 缓存 1.15 s。", 13, MUTED)

# 12 demo
s = prs.slides.add_slide(BLANK)
header(s, "13 / 演示", "3 分钟脚本")
rows = [
    ["时间", "动作", "看点"],
    ["0:00", "窗口助手待机", "系统活着"],
    ["0:20", "弹幕“主播好可爱”", "开心 → 表情 + 道谢"],
    ["0:40", "弹幕“这操作也太菜了吧”", "生气 → 委屈/化解"],
    ["1:00", "弹幕“能唱首歌吗”", "求互动 → 回应"],
    ["1:20", "语音“今天弹幕气氛怎么样”", "ASR + 情感汇总"],
    ["1:50", "看板", "延迟/服务状态"],
]
table(s, 0.7, 1.9, 11.9, 4.1, rows, [1.3, 5.5, 5.1], 13)

# 13 difficulties
s = prs.slides.add_slide(BLANK)
header(s, "14 / 难点", "踩过的坑与解决")
bullets(s, 0.9, 2.0, 11.5, 4.5, [
    "System32 的 onnxruntime.dll（1.17.1）覆盖新版 → 显式预加载新 DLL",
    "netifaces / webrtcvad 无 cp311 Windows wheel → socket 替换 / webrtcvad-wheels",
    "DeepSeek 无长度限制 → 1058 字/7.5 s；加 max_tokens=160 后 0.7–2.1 s",
    "长尾类别拖垮 macro-F1 → 合并 + 定向补样 + sqrt 权重",
    "5070Ti（Blackwell）与 CosyVoice2 官方 torch 2.3.1 不兼容 → torch 2.11 + diffusers 0.29 + soundfile，最终本地跑通",
], 16)

# 14 limitations
s = prs.slides.add_slide(BLANK)
header(s, "15 / 不足", "诚实地说：还没做完的")
panel(s, 0.7, 1.9, 5.8, 3.8, "不足", [
    "CosyVoice2 启动加载 15 s",
    "人工金标只有 50 条抽检",
    "攻击性样本仅 1%，F1 不稳",
    "INT8 量化未落地",
])
panel(s, 6.9, 1.9, 5.7, 3.8, "下一步", [
    "CosyVoice2 流式 / 克隆音色",
    "金标 500–1,000 条",
    "定向补“攻击/指挥”样本",
    "级联：置信度低回退 LLM",
], OK)

# 15 thanks
s = prs.slides.add_slide(BLANK)
bg(s)
text(s, 1.0, 2.6, 11.3, 1.0, "谢谢，请提问", 40, TEXT, True)
text(s, 1.0, 3.8, 11.3, 0.6, "会“读空气”的聊天回复助手 · DanmakuAffect", 18, ACCENT)
text(s, 1.0, 5.6, 11.3, 0.5, "代码：D:\\AI_Pri_Ass　|　报告/数据/实验记录见 docs/", 12, MUTED)

# appendix A: labeling evidence
s = prs.slides.add_slide(BLANK)
header(s, "附录 A / 证据", "标注界面与数据口径")
pic = r"D:\AI_Pri_Ass\docs\label-review-ui.png"
try:
    s.shapes.add_picture(pic, Inches(0.7), Inches(1.9), width=Inches(6.1))
except Exception:
    text(s, 0.7, 2.2, 6.0, 0.5, "[标注界面截图]", 14, MUTED)
bullets(s, 7.1, 1.9, 5.5, 3.8, [
    "281 条已复核；候选池共 1,000 条",
    "人工整理 189 / 合成难例 79 / OCR 13",
    "chat 174 / decision 57 / special 50",
    "AI 预标 label_llm；人工确认 label",
    "GUI：1/2/3 选标签，h 标 high，r 确认",
], 13)
text(s, 0.9, 6.05, 11.5, 0.45, "证据：scripts/label_reply_mode_gui.py + course/eval/reply_mode_pool.csv", 10, MUTED)

# appendix B: code + deployment evidence
s = prs.slides.add_slide(BLANK)
header(s, "附录 B / 证据", "训练、调参、部署的真实代码与指标")
code = """class TextCNN(nn.Module):
  emb = nn.Embedding(vocab, emb, padding_idx=0)
  convs = [Conv1d(emb, filters, k) for k in (2,3,4)]
  pooled = max(relu(conv(emb)), dim=2)
  logits = fc(dropout(concat(pooled)))

# tune: 6 configs x 2 seeds
# best: emb64 / filters96 / dropout0.5
# export: model.onnx -> 11021 /predict"""
text(s, 0.7, 1.9, 6.3, 3.7, code, 11, MUTED)
rows = [
    ["模型", "acc", "macro-F1"],
    ["TF-IDF", "0.849", "0.809"],
    ["TextCNN", "0.812", "0.745"],
    ["规则", "0.753", "0.611"],
]
table(s, 7.2, 1.9, 5.2, 2.3, rows, [1.7, 1.6, 1.9], 12)
text(s, 7.3, 4.65, 5.2, 1.4, "ONNX Runtime 11021\n/health /predict 已实测\n生产仍由 LLM + 安全规则兜底", 12, OK)
text(s, 0.9, 6.05, 11.5, 0.45, "证据：course/train/train_reply_mode_nn.py、tuning.json、reply_mode_service/app.py", 10, MUTED)

out = r"D:\AI_Pri_Ass\docs\final\答辩PPT.pptx"
prs.save(out)
print(f"saved {out}, slides={len(prs.slides)}")






