"""Generate the three system documents and the dataset/model note.

Run with the bundled Office Python (python-docx available).
"""
from __future__ import annotations

from datetime import date
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor

ROOT = Path(r"D:\AI_Pri_Ass")
OUT = ROOT / "docs" / "final" / "系统文档"
OUT.mkdir(parents=True, exist_ok=True)
PROJECT = "小零 · 会“读空气”的聊天回复助手"
VERSION = "V1.0"
TODAY = date.today().isoformat()
DARK = RGBColor(0x16, 0x1A, 0x23)
BLUE = RGBColor(0x2F, 0x5B, 0xEA)
MUTED = RGBColor(0x5E, 0x66, 0x75)
RED = RGBColor(0xB4, 0x23, 0x18)


def set_cn(run, size=10.5, bold=False, color=DARK, font="微软雅黑"):
    run.font.name = font
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), font)
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color


def shade(cell, hex_color: str):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), hex_color)
    tcPr.append(shd)


def page_number(paragraph):
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run()
    fld_begin = OxmlElement("w:fldChar"); fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText"); instr.set(qn("xml:space"), "preserve"); instr.text = " PAGE "
    fld_end = OxmlElement("w:fldChar"); fld_end.set(qn("w:fldCharType"), "end")
    run._r.append(fld_begin); run._r.append(instr); run._r.append(fld_end)


def setup(doc: Document, title: str):
    sec = doc.sections[0]
    sec.top_margin = Cm(2.2)
    sec.bottom_margin = Cm(2.0)
    sec.left_margin = Cm(2.3)
    sec.right_margin = Cm(2.1)
    style = doc.styles["Normal"]
    style.font.name = "微软雅黑"
    style.font.size = Pt(10.5)
    style.element.rPr.rFonts.set(qn("w:eastAsia"), "微软雅黑")
    style.paragraph_format.line_spacing = 1.35
    style.paragraph_format.space_after = Pt(5)
    # header
    hp = sec.header.paragraphs[0]
    hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    set_cn(hp.add_run(f"{PROJECT}  ·  {title}"), 8.5, color=MUTED)
    # footer page
    fp = sec.footer.paragraphs[0]
    set_cn(fp.add_run(f"{title}  ·  {VERSION}  ·  "), 8.5, color=MUTED)
    page_number(fp)


def cover(doc: Document, title: str, subtitle: str = "课程期末作品提交材料"):
    for _ in range(4):
        doc.add_paragraph()
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_cn(p.add_run("《人工智能原理与实践》"), 18, True, BLUE)
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_cn(p.add_run(title), 26, True, DARK)
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_cn(p.add_run(subtitle), 12, False, MUTED)
    doc.add_paragraph()
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_cn(p.add_run(f"项目：{PROJECT}"), 11, False, MUTED)
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_cn(p.add_run("项目组：小零项目组　　组员：________　________　________　________　________"), 10.5, False, MUTED)
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_cn(p.add_run(f"版本：{VERSION}　　日期：{TODAY}"), 10.5, False, MUTED)
    doc.add_page_break()


def heading(doc: Document, text: str, level=1):
    p = doc.add_paragraph(style=f"Heading {level}")
    set_cn(p.add_run(text), 15 if level == 1 else 12, True, BLUE if level == 1 else DARK)
    p.paragraph_format.space_before = Pt(10 if level == 1 else 7)
    p.paragraph_format.space_after = Pt(5)
    return p


def para(doc: Document, text: str, bold=False, color=DARK, indent=True):
    p = doc.add_paragraph()
    if indent:
        p.paragraph_format.first_line_indent = Pt(21)
    set_cn(p.add_run(text), 10.5, bold, color)
    return p


def bullet(doc: Document, text: str):
    p = doc.add_paragraph(style="List Bullet")
    set_cn(p.add_run(text), 10.5)


def numbered(doc: Document, text: str):
    p = doc.add_paragraph(style="List Number")
    set_cn(p.add_run(text), 10.5)


def table(doc: Document, rows: list[list[str]], widths: list[float] | None = None, header=True, size=9):
    t = doc.add_table(rows=len(rows), cols=len(rows[0]))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for r, row in enumerate(rows):
        for c, val in enumerate(row):
            cell = t.cell(r, c)
            cell.text = ""
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(2)
            run = p.add_run(str(val))
            set_cn(run, size, r == 0 and header, RGBColor(0xFF, 0xFF, 0xFF) if r == 0 and header else DARK)
            if r == 0 and header:
                shade(cell, "2F5BEA")
            elif r % 2 == 0:
                shade(cell, "F5F7FB")
    if widths:
        for i, w in enumerate(widths):
            for row in t.rows:
                row.cells[i].width = Cm(w)
    doc.add_paragraph()
    return t


def doc_control(doc: Document, title: str):
    heading(doc, "文档控制", 1)
    table(doc, [
        ["项目", PROJECT],
        ["文档名称", title],
        ["版本", VERSION],
        ["日期", TODAY],
        ["编写", "项目组"],
        ["适用范围", "课程期末作品提交、答辩与后续维护"],
    ], [4.0, 11.0], header=False, size=9.5)
    heading(doc, "目录", 1)
    for line in ["1 引言", "2 项目概述", "3 功能需求", "4 非功能需求", "5 数据需求",
                 "6 约束与假设", "7 验收标准", "8 需求追踪"]:
        bullet(doc, line)
    doc.add_page_break()


# ---------------------------------------------------------------------------
# 1. 需求分析文档
# ---------------------------------------------------------------------------
doc = Document()
setup(doc, "需求分析文档")
cover(doc, "需求分析文档", "系统文档 01")
doc_control(doc, "需求分析文档")

heading(doc, "1 引言")
heading(doc, "1.1 编写目的", 2)
para(doc, "本文定义小零聊天回复助手的功能需求、非功能需求、数据需求与验收标准，作为系统设计、开发、测试和答辩验收的共同依据。")
heading(doc, "1.2 项目范围", 2)
para(doc, "系统面向 Windows 桌面聊天场景：读取 QQ/微信聊天窗口，区分对方与自己消息，判断 chat / decision / special 三种处理模式，给出建议或提示，并由用户确认是否发送。")
heading(doc, "1.3 术语", 2)
table(doc, [
    ["术语", "说明"],
    ["HUD", "桌面悬浮回复台，负责窗口捕获、识别结果展示、语音与发送确认"],
    ["WGC", "Windows Graphics Capture，Windows 窗口捕获接口"],
    ["OCR", "把窗口截图转换为文字，本项目使用 RapidOCR"],
    ["chat", "日常聊天，可生成建议，用户可确认发送"],
    ["decision", "涉及邀约、时间、承诺，需要用户本人决定"],
    ["special", "涉及钱、安全、隐私、威胁等风险，不自动回复"],
    ["high", "重要度，不是类别；high 仍然可能是 chat"],
], [3.0, 11.5])

heading(doc, "2 项目概述")
heading(doc, "2.1 背景", 2)
para(doc, "用户打游戏或忙别的事情时，聊天消息会打断当前操作。切回聊天软件回复会丢失游戏节奏；完全不回又可能造成关系问题。项目目标不是替用户聊天，而是降低切换成本，同时保留用户的决定权。")
heading(doc, "2.2 用户角色", 2)
table(doc, [
    ["角色", "权限/职责"],
    ["普通用户", "登录、使用 HUD、查看回复记录、重要消息、修改语气人设、提交反馈"],
    ["管理员", "用户管理、反馈处理、审计日志、服务状态、系统配置"],
    ["桌面 HUD", "捕获窗口、调用 AI、显示建议、语音播报、确认发送"],
], [3.0, 11.5])

heading(doc, "3 功能需求")
table(doc, [
    ["编号", "需求", "验收标准", "优先级"],
    ["FR-01", "账号登录/注册", "用户名密码登录；密码使用 Argon2id 哈希；错误提示明确", "必须"],
    ["FR-02", "会话与权限", "Session、CSRF、角色权限生效；未登录不能访问控制台", "必须"],
    ["FR-03", "HUD 选择窗口源", "能列出 QQ/微信窗口并选择具体聊天窗口", "必须"],
    ["FR-04", "窗口捕获", "WGC 捕获窗口内容；被其他窗口覆盖仍可读；最小化不可读", "必须"],
    ["FR-05", "OCR 与气泡解析", "识别文字，按左右位置/颜色区分 self/other", "必须"],
    ["FR-06", "只读对方新消息", "只取最后一条自己消息之后的对方消息；旧消息不进入当前回合", "必须"],
    ["FR-07", "三模式判断", "chat/decision/special 分类；decision/special 不生成自动回复", "必须"],
    ["FR-08", "聊天建议与语音", "chat 生成一条短建议；可复制；TTS 失败不阻塞文字", "必须"],
    ["FR-09", "用户确认发送", "只有 chat + 用户确认才发送；decision/special 禁止自动发送", "必须"],
    ["FR-10", "回复记录", "Web 可回看每次建议、模式、动作和时间", "必须"],
    ["FR-11", "重要消息", "high 单独记录；每条显示 chat/decision/special；支持类型筛选", "必须"],
    ["FR-12", "语气人设", "称呼/风格可配置，影响生成措辞", "应该"],
    ["FR-13", "反馈", "用户提交反馈；管理员可处理", "应该"],
    ["FR-14", "管理后台", "用户、反馈、审计、服务健康", "应该"],
    ["FR-15", "服务健康与降级", "11021 失败时 Web 可回退规则；TTS 失败文字仍可用", "必须"],
    ["FR-16", "本地模型部署", "ONNX 11021 提供 /health /predict；Web 生成前可调用", "必须"],
], [1.6, 4.0, 7.8, 2.0], size=8.5)

heading(doc, "4 非功能需求")
table(doc, [
    ["类别", "要求"],
    ["性能", "HUD 每 2 秒抓帧；文本建议通常 1–3 秒；本地 ONNX 单条毫秒级；语音首次 2–8 秒可接受"],
    ["可靠性", "服务独立启动；11021/LLM/TTS 失败有降级；窗口抓取失败有明确提示"],
    ["安全", "密码哈希；Session/CSRF；本地存储；不读取聊天数据库；不 hook 客户端；不自动发送"],
    ["隐私", "聊天截图仅本地处理；不二次分发；用户可删除重要消息"],
    ["兼容性", "Windows 10/11；QQ/微信窗口；Python 3.11；Edge/Chrome"],
    ["可维护性", "模块分层；启动脚本；健康检查；日志；代码注释；GitHub 版本管理"],
    ["易用性", "HUD 只展示一条建议；快捷键确认；Web 中文界面；失败提示可理解"],
], [3.0, 11.5])

heading(doc, "5 数据需求")
para(doc, "中心训练集 768 条，全部 reviewed=1：281 条核心（人工 189 / 定向合成 79 / OCR 13）+ 487 条扩样复核。候选池 1,000 + 487 = 1,487 条，全部复核。")
table(doc, [
    ["项目", "值"],
    ["中心集", "768（chat 417 / decision 199 / special 152）"],
    ["high", "97"],
    ["核心测试", "281 条核心集；TextCNN 0.812 / 0.745"],
    ["扩样", "487 条模板改写；TextCNN 0.907 / 0.896，偏高，不作独立泛化结论"],
], [4.0, 10.5])
para(doc, "说明：扩样为模板改写，与主集同源；正式答辩同时保留 281 核心的保守指标，避免把随机切分的高分当成泛化能力。")

heading(doc, "6 约束与假设")
for x in [
    "系统运行在 Windows 桌面，依赖 WGC；最小化、独占全屏为明确边界。",
    "不 hook 聊天客户端，不注入消息协议，不自动发送。",
    "普通 chat 的措辞使用 DeepSeek；decision/special 不走自动生成。",
    "大模型/语音服务依赖本机环境与网络；不可用时必须有降级路径。",
    "项目演示需要 QQ/微信测试账号；不得使用真实私人聊天录屏。",
]:
    bullet(doc, x)

heading(doc, "7 验收标准")
for x in [
    "11001/11004/11020/11021/11040 健康检查通过。",
    "HUD 能选择 QQ/微信聊天窗口并开始跟随。",
    "发“今天好累”得到 chat 建议；发“明天能陪我去青城山吗”得到 decision 提示；发“能不能借我两百块钱”得到 special 提示。",
    "Web 能登录、查看回复记录、按 chat/decision/special 筛选重要消息。",
    "11021 /health 与 /predict 可访问；Web 服务失败时仍能给出规则提示。",
]:
    numbered(doc, x)

heading(doc, "8 需求追踪")
table(doc, [
    ["需求", "实现位置", "验证方式"],
    ["FR-03/04/05/06", "desktop_app/window_assistant.py, web/chat_parser.py", "桌面全流程 / OCR 日志"],
    ["FR-07/08/09/15", "web/app.py, desktop_app/window_assistant.py", "三条消息演示 / API 测试"],
    ["FR-10/11/12/13/14", "web/app.py, web/static/console.*, db.py", "Web 控制台 / 重要消息筛选"],
    ["FR-16", "course/services/reply_mode_service/app.py", "11021 /health /predict"],
    ["数据需求", "course/eval/*.csv, scripts/*.py", "数据统计 / 复核记录"],
], [3.0, 7.0, 5.0], size=8.5)
doc.save(OUT / "01_需求分析文档.docx")
print("saved 01")


# ---------------------------------------------------------------------------
# 2. 系统设计说明文档
# ---------------------------------------------------------------------------
doc = Document()
setup(doc, "系统设计说明文档")
cover(doc, "系统设计说明文档", "系统文档 02")
doc_control(doc, "系统设计说明文档")

heading(doc, "1 设计概述")
para(doc, "系统采用“桌面 HUD + Web 控制台 + 独立 AI sidecar”的分层结构。HUD 负责捕获与交互，Web 负责账号、记录、配置与复盘，AI 服务负责 OCR/ASR/情感/分类/TTS，DeepSeek 只负责普通 chat 的措辞生成。")
heading(doc, "1.1 设计目标", 2)
for x in ["端到端可运行：捕获→识别→判断→建议/提示→语音/记录", "用户决定权：decision/special 不自动回复，发送需确认", "可降级：LLM/TTS/本地模型失败不阻塞主流程", "可维护：模块边界清晰、启动脚本与健康检查齐全"]:
    bullet(doc, x)

heading(doc, "2 总体架构")
table(doc, [
    ["层", "组件", "职责"],
    ["展示层", "桌面 HUD", "窗口选择、WGC 捕获、建议/提示、语音、确认发送"],
    ["展示层", "Web 控制台", "登录、回复记录、重要消息、人设、反馈、桌面连接、管理后台"],
    ["服务层", "FastAPI Web 11040", "认证、权限、CSRF、编排、TTS 调用、数据持久化"],
    ["AI 服务层", "ASR 11001 / TTS 11004 / emotion 11020 / reply 11021", "语音识别、语音合成、情感/意图、回复模式分类"],
    ["可选 AI", "CosyVoice 11005 / local-llm 11435", "音色与本地大模型；非主链路必需"],
    ["模型层", "DeepSeek API", "普通 chat 的措辞生成；失败回退规则"],
    ["数据层", "SQLite + CSV", "用户/会话/记录/反馈/审计；训练与标注数据"],
], [2.4, 5.4, 8.0], size=8.5)

heading(doc, "3 技术选型")
table(doc, [
    ["领域", "选型", "理由"],
    ["桌面 UI", "Python + Tkinter", "轻量、易打包、适合 HUD"],
    ["窗口捕获", "Windows Graphics Capture", "被覆盖仍可抓，不抓整屏"],
    ["OCR", "RapidOCR（ONNX）", "本地、无需外部 API、中文可用"],
    ["Web", "FastAPI + Uvicorn", "异步、接口清晰、易与 Python AI 服务集成"],
    ["数据库", "SQLite + SQLAlchemy", "单机演示零部署；WAL 支持并发读写"],
    ["认证", "Argon2id + Session + CSRF", "本地账号安全基线"],
    ["模型", "TF-IDF / TextCNN / RoBERTa 编码器+头", "基线、从零神经模型、真实微调对比"],
    ["部署", "ONNX Runtime + 11021 sidecar", "CPU 友好、与 Web 解耦"],
    ["LLM", "DeepSeek API + 规则兜底", "普通 chat 质量与可用性平衡"],
], [2.7, 5.4, 7.8], size=8.8)

heading(doc, "4 模块设计")
table(doc, [
    ["模块", "文件", "设计要点"],
    ["HUD/捕获", "desktop_app/window_assistant.py, wgc_capture.py", "2 秒抓帧；刷新重绑 HWND；WGC 关闭检测；文本指纹去重"],
    ["气泡解析", "web/chat_parser.py", "左右位置 + 颜色 + self 截断；单字符/UI 噪声过滤"],
    ["Web API", "web/app.py", "认证、CSRF、三模式、TTS、回复记录、重要消息、健康检查"],
    ["认证", "web/auth.py, routes_auth.py, security.py", "Argon2id、Session、CSRF、角色权限"],
    ["数据", "web/db.py", "SQLAlchemy 模型；SQLite WAL；重要消息 mode 迁移"],
    ["模型训练", "course/train/*.py", "TF-IDF/TextCNN/fine-tune；调参；ONNX 导出"],
    ["模型服务", "course/services/reply_mode_service/app.py", "ONNX Runtime；/health /predict"],
    ["启动编排", "launch.ps1, course/start_all.py", "按端口注册、健康等待、停止"],
], [2.7, 6.9, 6.0], size=8.5)

heading(doc, "5 关键流程")
heading(doc, "5.1 消息处理流程", 2)
para(doc, "QQ/微信窗口 → WGC 抓帧 → RapidOCR → 左右气泡分离 → 只取最后一条自己消息之后的对方消息 → 规则/本地 TextCNN 判断 → chat 生成建议/decision、special 只提示 → TTS/记录 → 用户确认发送。")
heading(doc, "5.2 登录流程", 2)
para(doc, "登录表单 → /api/auth/login → 校验 Argon2id → 创建 Session → 写入 HttpOnly Cookie + CSRF Cookie → 前端携带 X-CSRF-Token 调用写接口。")
heading(doc, "5.3 失败降级", 2)
table(doc, [
    ["失败点", "降级"],
    ["11021 未启动/超时", "Web 回退规则/LLM；HUD 仍显示文字"],
    ["DeepSeek 超时", "Ollama/本地 Qwen；再失败规则"],
    ["TTS 失败", "重试；失败保留文字建议"],
    ["WGC 不可读", "明确提示；可框选聊天区；不伪造画面"],
], [4.0, 10.5], size=9)

heading(doc, "6 数据库设计")
table(doc, [
    ["表", "关键字段", "用途"],
    ["users", "id, username, password_hash, role_id, display_name", "账号"],
    ["roles / permissions", "code, name", "角色权限"],
    ["auth_sessions", "token_hash, user_id, expires_at", "登录会话"],
    ["conversations / messages", "user_id, role, content, created_at", "对话记录"],
    ["reply_events", "mode, action, suggestion, created_at", "回复记录"],
    ["important_events", "incoming, reply, mode, importance, favorite, note", "重要消息"],
    ["feedback", "category, content, status, admin_reply", "反馈"],
    ["audit_logs", "user_id, action, target, ip", "审计"],
], [3.2, 7.0, 5.0], size=8.5)

heading(doc, "7 接口设计")
table(doc, [
    ["接口", "方法", "说明"],
    ["/api/auth/login", "POST", "登录，返回用户与 CSRF"],
    ["/api/auth/me", "GET", "当前用户"],
    ["/api/assistant/suggest", "POST", "核心建议接口：文本→模式/建议/提示"],
    ["/api/assistant/status", "GET", "HUD 心跳/状态"],
    ["/api/reply-events", "GET", "回复记录"],
    ["/api/important-events", "GET/PATCH/DELETE", "重要消息，含 mode 过滤依据"],
    ["/api/status", "GET", "服务健康汇总"],
    ["/health", "GET", "Web 健康检查"],
    ["11021 /health", "GET", "ONNX 模型服务健康"],
    ["11021 /predict", "POST", "三分类推理"],
], [4.2, 2.4, 8.0], size=8.5)

heading(doc, "8 AI 模型设计")
para(doc, "数据：768 条中心集；281 核心 + 487 扩样。标注：DeepSeek 预标 label_llm → 人工确认 label → reviewed=1。切分：分层 train/val/test；调参只看验证集，测试集最后使用。")
table(doc, [
    ["模型", "数据", "accuracy", "macro-F1", "说明"],
    ["TF-IDF + LR", "281", "0.849", "0.809", "强基线"],
    ["TextCNN 281", "281", "0.812", "0.745", "字符级从零训练"],
    ["TextCNN 768", "768 扩样", "0.907", "0.896", "模板同源，指标偏高"],
    ["RoBERTa + 3 类头", "281", "0.860", "0.841", "真实 fine-tune，57 test"],
], [4.0, 2.5, 2.8, 2.8, 4.0], size=8.5)
para(doc, "部署：TextCNN 导出 model.onnx，ONNX Runtime 加载，端口 11021；Web 在生成建议前调用 /predict 做安全预检，LLM 失败时兜底。")

heading(doc, "9 安全与可靠性")
for x in ["密码 Argon2id；登录 Session；写接口 CSRF 双提交校验。", "权限按角色控制；管理员接口独立路由。", "聊天截图本地处理；不接聊天数据库；不二次分发。", "服务独立端口、健康检查、日志、失败降级。", "重要消息可删除；用户数据可管理。"]:
    bullet(doc, x)

heading(doc, "10 部署拓扑")
table(doc, [
    ["端口", "服务", "说明"],
    ["11001", "ASR", "SenseVoice"],
    ["11004", "edge TTS", "默认语音"],
    ["11005", "CosyVoice", "可选音色"],
    ["11020", "情感/意图", "RoBERTa4 或 rules"],
    ["11021", "reply-mode", "TextCNN ONNX"],
    ["11040", "Web", "控制台/API"],
    ["11435", "local-llm", "可选 Qwen 3B"],
], [2.0, 3.5, 9.0], size=8.5)

heading(doc, "11 可扩展性")
for x in ["场景：情侣 → 家人/朋友/同事；替换 high 词表与话术。", "模型：扩样、按模板分组切分、引入更强编码器。", "部署：笔记本 Minimal；远程桌面；模型文件按需下载。", "工程：跨平台、安装包、快捷键全局化、权限细化。"]:
    bullet(doc, x)
doc.save(OUT / "02_系统设计说明文档.docx")
print("saved 02")


# ---------------------------------------------------------------------------
# 3. 操作手册
# ---------------------------------------------------------------------------
doc = Document()
setup(doc, "操作手册")
cover(doc, "操作手册", "系统文档 03")
doc_control(doc, "操作手册")

heading(doc, "1 适用范围")
para(doc, "本手册面向课程验收、答辩演示和后续维护人员，说明如何启动、登录、操作 HUD、使用 Web 控制台、检查模型服务以及处理常见问题。")

heading(doc, "2 运行环境")
table(doc, [
    ["项目", "要求"],
    ["操作系统", "Windows 10/11 64 位"],
    ["Python", "3.11（64 位）"],
    ["显卡", "可选；本项目 ONNX/CPU 可运行；3050 Ti 4GB 显存足够小模型"],
    ["网络", "DeepSeek / edge-tts 需要网络；离线时规则兜底"],
    ["账号", "QQ/微信测试账号；管理员 + 演示用户"],
    ["代码", r"D:\AI_Pri_Ass（或笔记本 C:\AI_Pri_Ass）"],
], [3.0, 11.5])

heading(doc, "3 首次安装")
heading(doc, "3.1 获取代码", 2)
para(doc, "从 GitHub 拉取，或在提交包中解压源码：")
for x in ["git clone https://github.com/bzdmtc/MyNeuro.git D:\\AI_Pri_Ass", "cd D:\\AI_Pri_Ass"]:
    p = doc.add_paragraph(); set_cn(p.add_run(x), 9.5, font="Consolas")
heading(doc, "3.2 安装依赖", 2)
for x in ["py -3.11 -m venv .venv", r".\.venv\Scripts\pip install -r requirements-laptop.txt", r".\.venv\Scripts\pip install -r course\services\asr_service\requirements.txt", r".\.venv\Scripts\pip install onnxruntime"]:
    p = doc.add_paragraph(); set_cn(p.add_run(x), 9.5, font="Consolas")
heading(doc, "3.3 准备模型与 key", 2)
table(doc, [
    ["文件/目录", "用途", "是否必须"],
    ["course/models/sensevoice/", "ASR", "Minimal 需要"],
    ["course/models/roberta4_affect.onnx + .data", "情感", "可选；缺失降级 rules"],
    ["course/train/results/reply_mode_nn/", "回复模式 ONNX", "必须"],
    ["course/train/results/reply_mode_roberta_ft/", "fine-tune 结果", "答辩证据"],
    [".secrets/deepseek.key", "DeepSeek", "联网生成需要"],
    ["tools/ffmpeg.exe", "TTS", "需要"],
], [7.0, 4.5, 3.0], size=8.5)

heading(doc, "4 启动与停止")
for x in [r"cd D:\AI_Pri_Ass", r"powershell -ExecutionPolicy Bypass -File .\launch.ps1 -NoBrowser", r".\启动窗口助手.bat"]:
    p = doc.add_paragraph(); set_cn(p.add_run(x), 9.5, font="Consolas")
para(doc, "停止：")
p = doc.add_paragraph(); set_cn(p.add_run(r"powershell -ExecutionPolicy Bypass -File .\launch.ps1 -Stop"), 9.5, font="Consolas")

heading(doc, "5 登录与双窗口")
para(doc, "浏览器 Cookie 按 host 共享，管理端和用户端必须用不同 host：")
table(doc, [
    ["窗口", "地址", "账号"],
    ["管理端", "http://127.0.0.1:11040/admin", "admin / admin123"],
    ["用户端", "http://localhost:11040/console", "demo / demo12345"],
], [3.0, 8.5, 4.5], size=9)
para(doc, "同一 host 开两个角色会串号；如仍串号，用 InPrivate 或另一个浏览器 Profile。")

heading(doc, "6 HUD 操作")
numbered(doc, "打开 QQ/微信具体聊天窗口，不要最小化。")
numbered(doc, "HUD 点“刷新”，选择“小号 · QQ.exe”等窗口源。")
numbered(doc, "点“开始跟随”；HUD 显示捕获状态。")
numbered(doc, "把 HUD 最小化可后台运行；QQ 聊天窗口不能最小化。")
numbered(doc, "游戏使用无边框窗口；HUD 置顶会遮挡游戏，最小化后只靠语音和快捷键。")
para(doc, "快捷键：Alt+Ctrl+Enter 确认发送；Ctrl+Alt+Space 重播语音。")

heading(doc, "7 Web 控制台")
table(doc, [
    ["页面", "操作"],
    ["总览", "查看桌面连接、当前建议、服务健康"],
    ["回复记录", "回看建议、模式、动作和时间"],
    ["重要消息", "查看 high 记录；顶部按 chat/decision/special 筛选；每条显示模式"],
    ["语气与人设", "设置称呼/风格；影响生成"],
    ["反馈", "提交问题/建议；管理员可处理"],
    ["桌面连接", "查看 HUD 状态、启动桌面端、快捷键偏好（演示）"],
    ["管理后台", "用户、反馈、审计、服务监控"],
], [3.2, 11.0], size=9)

heading(doc, "8 模型服务检查")
for x in [r"Invoke-RestMethod http://127.0.0.1:11021/health", r"Invoke-RestMethod http://127.0.0.1:11021/predict -Method Post -ContentType 'application/json' -Body '{\"text\":\"能不能借我两百块钱？\"}'"]:
    p = doc.add_paragraph(); set_cn(p.add_run(x), 9.5, font="Consolas")

heading(doc, "9 验收演示脚本")
table(doc, [
    ["步骤", "操作", "预期"],
    ["1", "登录用户端", "进入控制台"],
    ["2", "HUD 选窗口并跟随", "显示窗口源"],
    ["3", "发“今天好累”", "chat 建议 + 语音"],
    ["4", "发“明天能陪我去青城山吗”", "decision 只提示"],
    ["5", "发“能不能借我两百块钱”", "special 只提示"],
    ["6", "打开重要消息", "按 chat/decision/special 筛选"],
    ["7", "打开 11021/health", "ONNX 服务正常"],
], [1.5, 6.5, 6.0], size=9)

heading(doc, "10 常见问题")
table(doc, [
    ["现象", "处理"],
    ["HUD 一直等待/不动", "看 capture_health.json 的 grabber_closed；停止/开始跟随或重启 HUD"],
    ["HUD 找不到窗口", "打开具体聊天窗口，不要最小化；刷新"],
    ["decision 不显示", "HUD 最小化/被游戏盖住；恢复 HUD 或听语音"],
    ["语音没声", "检查语音勾选、输出设备、11004 /health、TTS 日志"],
    ["11021 起不来", "检查 model.onnx/vocab.json/config.json"],
    ["Web 串号", "管理端 127，用户端 localhost；或 InPrivate"],
    ["笔记本性能不足", "launch.ps1 -Minimal；不要装 Ollama/Qwen/Cosy"],
], [4.2, 10.0], size=9)

heading(doc, "11 文件位置")
table(doc, [
    ["内容", "位置"],
    ["数据集", "course/eval/reply_mode_pool.csv 等"],
    ["回复模型", "course/train/results/reply_mode_nn/"],
    ["fine-tune", "course/train/results/reply_mode_roberta_ft/"],
    ["Web", "web/"],
    ["HUD", "desktop_app/"],
    ["文档", "docs/"],
], [4.0, 10.5], size=9)
doc.save(OUT / "03_操作手册.docx")
print("saved 03")


# ---------------------------------------------------------------------------
# 4. 数据集与模型文件说明
# ---------------------------------------------------------------------------
doc = Document()
setup(doc, "数据集与模型文件说明")
cover(doc, "数据集与模型文件说明", "提交材料 04")
doc_control(doc, "数据集与模型文件说明")

heading(doc, "1 数据文件")
table(doc, [
    ["文件", "条数", "说明"],
    ["course/eval/reply_mode_pool.csv", "768", "中心训练集，全部 reviewed=1；281 核心 + 487 扩样"],
    ["course/eval/reply_mode_candidates.csv", "1,000", "原候选池，全部复核"],
    ["course/eval/reply_mode_expansion_candidates.csv", "487", "扩样复核队列，全部 reviewed=1"],
    ["course/eval/emotion_pool.csv 等", "—", "情感/ASR 评测数据（如存在）"],
], [7.5, 2.5, 4.5], size=8.8)

heading(doc, "2 字段说明")
table(doc, [
    ["字段", "说明"],
    ["id", "样本编号"],
    ["text", "聊天文本（已去标识）"],
    ["label", "人工最终标签 chat/decision/special"],
    ["source", "manual/synthetic/ocr-log/reviewed-expansion"],
    ["note", "备注；扩样候选说明"],
    ["label_llm", "AI 预标建议，不是最终标签"],
    ["label_llm_reason", "预标理由"],
    ["reviewed", "1 表示人工复核"],
    ["importance", "normal/high"],
], [3.5, 10.5], size=9)

heading(doc, "3 数据来源与标注")
para(doc, "281 核心：人工 189、定向合成 79、OCR 日志 13；487 扩样：人工复核的模板候选。流程为 DeepSeek 预标 label_llm → 人工确认 label → reviewed=1。扩样包含模板改写，答辩时不得说成 768 条纯人工原创。")

heading(doc, "4 模型文件")
table(doc, [
    ["文件", "用途", "大小/说明"],
    ["course/train/results/reply_mode_nn/model.onnx", "TextCNN 部署", "约 0.4 MB（含外部 data）"],
    [".../model.onnx.data / vocab.json / config.json", "ONNX 依赖", "需一起拷贝"],
    ["course/train/results/reply_mode_nn/metrics.json / tuning.json", "指标/调参", "答辩证据"],
    ["course/train/results/reply_mode_roberta_ft/head.pt", "fine-tune 头", "约 11 KB"],
    [".../metrics.json / config.json", "fine-tune 结果", "57 test"],
    ["course/models/sensevoice/", "ASR", "约 228 MB，可下载"],
    ["course/models/roberta4_affect.onnx + .data", "情感", "约 388 MB，可选"],
    ["course/models/Qwen2.5-3B-Instruct / CosyVoice", "可选 LLM/音色", "体积大，未随轻量包"],
], [7.5, 3.0, 4.5], size=8.5)

heading(doc, "5 指标")
table(doc, [
    ["模型", "accuracy", "macro-F1", "数据"],
    ["TF-IDF + LR", "0.849", "0.809", "281"],
    ["TextCNN", "0.812", "0.745", "281 核心"],
    ["TextCNN", "0.907", "0.896", "768 扩样（偏高）"],
    ["RoBERTa + 头", "0.860", "0.841", "281，57 test"],
], [4.5, 3.0, 3.0, 5.0], size=9)

heading(doc, "6 大数据/模型获取")
for x in ["SenseVoice：course/services/asr_service/download_model.py 下载 228 MB。", "情感：从台式机拷贝 roberta4_affect.onnx 和 .data；缺失时 emotion 降级 rules。", "Qwen 3B / CosyVoice：体积大，不在 GitHub；需要时从台式机拷贝对应目录。", "DeepSeek key：单独安全传输，不放进数据包。"]:
    bullet(doc, x)

heading(doc, "7 复现命令")
for x in [r".\.venv\Scripts\python.exe course\train\train_reply_mode.py --seeds 5", r".\.venv\Scripts\python.exe course\train\train_reply_mode_nn.py", r".\.venv\Scripts\python.exe course\train\finetune_reply_roberta.py --epochs 3"]:
    p = doc.add_paragraph(); set_cn(p.add_run(x), 9.5, font="Consolas")
doc.save(OUT / "04_数据集与模型文件说明.docx")
print("saved 04")
