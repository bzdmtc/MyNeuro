"""Build the five-person defense memory workbook.

Each teammate gets one block; the project owner gets the overview / end-to-end
flow. All numbers are the real project numbers (281 main pool, 1,000 reviewed
candidate pool, TextCNN/TF-IDF/RoBERTa fine-tune).
"""
from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "defense" / "五人分工记背表.xlsx"

DARK = "0F1117"
BLUE = "2F5BEA"
LIGHT = "EAF0FF"
GREEN = "E8F7EE"
WARN = "FFF4E5"
GREY = "F2F4F7"
WHITE = "FFFFFF"

THIN = Side(style="thin", color="D5DAE3")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)


def style_sheet(ws, title: str, subtitle: str, headers: list[str], rows: list[list[str]], color: str):
    ws.sheet_view.showGridLines = False
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=len(headers))
    c = ws.cell(row=1, column=1, value=title)
    c.fill = PatternFill("solid", fgColor=DARK)
    c.font = Font(name="微软雅黑", size=16, bold=True, color=WHITE)
    c.alignment = Alignment(vertical="center")
    ws.row_dimensions[1].height = 34

    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=len(headers))
    c = ws.cell(row=2, column=1, value=subtitle)
    c.fill = PatternFill("solid", fgColor=color)
    c.font = Font(name="微软雅黑", size=10.5, color="333333")
    c.alignment = Alignment(wrap_text=True, vertical="center")
    ws.row_dimensions[2].height = 34

    for j, h in enumerate(headers, 1):
        c = ws.cell(row=3, column=j, value=h)
        c.fill = PatternFill("solid", fgColor=BLUE)
        c.font = Font(name="微软雅黑", size=10.5, bold=True, color=WHITE)
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = BORDER
    ws.row_dimensions[3].height = 30

    for i, row in enumerate(rows, 4):
        for j, val in enumerate(row, 1):
            c = ws.cell(row=i, column=j, value=val)
            c.font = Font(name="微软雅黑", size=10)
            c.alignment = Alignment(wrap_text=True, vertical="top")
            c.border = BORDER
            if i % 2 == 0:
                c.fill = PatternFill("solid", fgColor=GREY)
        ws.row_dimensions[i].height = 58

    widths = [8, 16, 30, 30, 34, 34, 18, 10]
    for j, w in enumerate(widths[:len(headers)], 1):
        ws.column_dimensions[get_column_letter(j)].width = w
    ws.freeze_panes = "A4"
    ws.auto_filter.ref = f"A3:{get_column_letter(len(headers))}{3 + len(rows)}"


wb = Workbook()
wb.remove(wb.active)

# 00 overview
ws = wb.create_sheet("00_总览与串讲")
rows = [
    ["A", "数据与标注", "189 人工 + 79 合成 + 13 OCR；281 主集；1,000 候选全部复核", "数据来源、标签口径、GUI 操作", "第 7 页", "数据怎么来、怎么标、1000 和 281 的关系"],
    ["B", "模型与训练", "char TF-IDF、char TextCNN、RoBERTa 编码器 + 3 类头", "模型结构、损失、类别权重、早停", "第 8 页", "TextCNN 是什么、为什么训练、为什么比 TF-IDF 低"],
    ["C", "调参与实验", "6 组超参 × 2 seeds；best emb64/filters96/dropout0.5；5 seeds 测试", "调参表格、验证集/测试集、macro-F1", "第 9 页", "怎么调参、为什么用 macro-F1、57 条 test 怎么解释"],
    ["D", "部署与推理", "ONNX → 11021；/health、/predict；Web 前置预检/兜底", "ONNX、FastAPI、端口、请求/响应", "第 9 页", "模型怎么上线、为什么不用 fine-tune 上线、挂了怎么办"],
    ["E", "系统与演示", "WGC 捕获、OCR、左右气泡、三模式、TTS、Web 控制台", "WGC/OCR、self 边界、去重、演示顺序", "第 3–6、10–11 页", "现场怎么演示、窗口被覆盖/最小化、重复消息怎么处理"],
    ["你", "串讲与兜底", "把 A→B→C→D→E 串成一条线；不深入任何单点", "总分总：数据→训练→调参→部署→系统→演示", "全场", "任何一块答不上来，转给对应组员"],
]
style_sheet(
    ws, "五人分工记背表 · 总览", "每个人只背自己的一块；你只背“流程 + 每块一句话”，不背细节。",
    ["人", "负责块", "项目里实际做了什么", "必须记住", "对应 PPT", "老师最可能问"], rows, LIGHT,
)

# A data
ws = wb.create_sheet("01_数据与标注")
rows = [
    ["A1", "数据规模", "course/eval/reply_mode_pool.csv；reply_mode_candidates.csv", "281 条主集；1,000 条候选池全部人工复核", "281 主集：189 人工/79 合成/13 OCR；候选池 1,000", "数据多少？", "281 主集，1,000 候选池；不是 1,000 全人工原创", "A", "必背"],
    ["A2", "标签口径", "docs/人工标注素材_答辩.md", "chat 闲聊；decision 要本人决定；special 风险；high 只是重要度", "chat 174 / decision 57 / special 50；high 66", "high 和 special 区别？", "high 只是提醒，special 才不自动回复", "A", "必背"],
    ["A3", "标注流程", "scripts/label_reply_mode_gui.py", "AI 预标 label_llm，人工确认 label，reviewed=1", "GUI 里 1/2/3 选标签，h 标 high，r 确认", "AI 预标算人工吗？", "不算；label_llm 和 label 分开，人工确认后才 reviewed=1", "A", "必背"],
    ["A4", "清洗/切分", "train_reply_mode_nn.py L141-150", "去重、去噪声、分层 train/val/test", "TextCNN：train/val/test；TF-IDF：5 seeds 70/30", "怎么切分？", "分层切分，测试集只在最后用", "A", "理解"],
    ["A5", "1000 vs 281", "candidates.csv；pool.csv", "719 条模板候选与 281 同源，不能随机混切", "候选池展示标注规模；正式指标用 281 主集", "为什么不用 1000 训？", "会泄漏，指标虚高；正式指标用 281", "A", "必背"],
    ["A6", "数据合规", "docs/人工标注素材_答辩.md", "只处理聊天文本，去标识；不二次分发", "本地 CSV，不上传原始聊天", "数据哪来的？", "公开/自采聊天和 OCR 日志，去标识后本地使用", "A", "理解"],
    ["A7", "标注证据", "docs/label-review-ui.png", "能指出 GUI 的 1/2/3、h、r", "现场打开截图，指一行", "能看标注界面吗？", "可以，这是 GUI 和 CSV 字段", "A", "必背"],
]
style_sheet(ws, "A · 数据与人工标注", "最低要求：记住 3 句——281 主集、三个标签、AI 预标+人工复核。", ["编号", "知识点", "项目位置/证据", "必须记住（1–2 句）", "项目里怎么做", "可能问题", "一句话回答", "人", "优先级"], rows, GREEN)

# B model
ws = wb.create_sheet("02_模型与训练")
rows = [
    ["B1", "模型总览", "course/train/train_reply_mode.py；train_reply_mode_nn.py", "三条线：TF-IDF 基线 / TextCNN 从零训练 / RoBERTa 编码器 fine-tune", "TF-IDF 0.849；TextCNN 0.812；fine-tune 0.860（57 test）", "你用了什么模型？", "TF-IDF 基线、char TextCNN、RoBERTa 编码器+3类头 fine-tune", "B", "必背"],
    ["B2", "TextCNN 结构", "train_reply_mode_nn.py L40", "字符 Embedding + 2/3/4 卷积 + ReLU/max pool + Dropout + Linear", "字符级，不依赖分词；三种卷积核抓不同长度", "TextCNN 是什么？", "字符级卷积文本分类器；2/3/4 卷积核提取局部片段", "B", "必背"],
    ["B3", "训练目标", "train_reply_mode_nn.py L87-130", "CrossEntropy + 类别权重 + AdamW + 验证集早停", "special 少，给更大权重", "类别不平衡怎么办？", "class weight balanced；special 权重更高", "B", "必背"],
    ["B4", "数据切分", "train_reply_mode_nn.py L141", "分层 train/val/test；验证集选模型，测试集最后用", "每 seed 切一次；5 seeds 取均值", "会不会泄漏？", "vocab 只在训练集建，测试集不参与调参", "B", "理解"],
    ["B5", "TF-IDF 基线", "train_reply_mode.py", "char 1–3 gram + 类别加权 LogisticRegression", "5 seeds，70/30", "为什么还要 TF-IDF？", "强基线；小数据下比神经模型稳", "B", "理解"],
    ["B6", "RoBERTa fine-tune", "finetune_reply_roberta.py", "已有中文 BERT 编码器 + 新 3 类头，3 epochs", "train190/val34/test57；0.860/0.841", "微调怎么做的？", "编码器+新头，类别权重，验证集早停；test 只有 57 条", "B", "必背"],
    ["B7", "ONNX", "reply_mode_service/app.py L36", "训练后导出 ONNX；ONNX Runtime 加载推理", "model.onnx + vocab.json + config.json", "ONNX 是什么？", "跨框架的推理格式；部署不用带 PyTorch", "B", "理解"],
]
style_sheet(ws, "B · 模型与训练", "最低要求：TextCNN 三件套（字符 Embedding、2/3/4 卷积、分类头）+ 类别权重。", ["编号", "知识点", "项目位置/证据", "必须记住（1–2 句）", "项目里怎么做", "可能问题", "一句话回答", "人", "优先级"], rows, LIGHT)

# C tuning
ws = wb.create_sheet("03_调参与实验")
rows = [
    ["C1", "调参方式", "train_reply_mode_nn.py L175", "6 组超参 × 2 seeds；验证集 macro-F1 选最佳", "emb/filters/dropout/lr 四类", "怎么调参？", "网格搜索，验证集选，测试集最后评", "C", "必背"],
    ["C2", "最佳参数", "tuning.json", "emb64 / filters96 / dropout0.5 / lr0.002", "验证集 macro-F1 0.838", "最佳参数是多少？", "emb64、filters96、dropout0.5、lr0.002", "C", "必背"],
    ["C3", "指标", "metrics.json", "accuracy + macro-F1；special 看 recall", "TextCNN 0.812/0.745；TF-IDF 0.849/0.809", "为什么用 macro-F1？", "类别不均衡，macro 更看 special/decision", "C", "必背"],
    ["C4", "测试集", "metrics.json", "主集 281，测试 85；含合成难例", "5 seeds 均值±标准差", "为什么不只看 accuracy？", "chat 多，accuracy 会被大类主导", "C", "理解"],
    ["C5", "fine-tune 结果", "reply_mode_roberta_ft/metrics.json", "0.860 / 0.841；test 57", "3 epochs，验证集 0.900", "为什么 test 只有 57？", "281 的 20% 分层测试；小，不敢吹稳定", "C", "必背"],
    ["C6", "TextCNN 为何低", "train_reply_mode_nn.py；train_reply_mode.py", "281 条小数据、special 50；TextCNN 容量过剩", "没有伪造更高指标", "神经网络为什么不如 TF-IDF？", "小数据线性基线更稳，这是真实 trade-off", "C", "必背"],
    ["C7", "调参证据", "tuning.json；PPT 第 9 页", "能指出 6 行配置和 val_f1", "现场打开 JSON", "能看调参记录吗？", "可以，这是每组配置的验证集分数", "C", "必背"],
]
style_sheet(ws, "C · 调参与实验", "最低要求：6 组 × 2 seeds；验证集选；最佳 emb64/filters96/dropout0.5。", ["编号", "知识点", "项目位置/证据", "必须记住（1–2 句）", "项目里怎么做", "可能问题", "一句话回答", "人", "优先级"], rows, WARN)

# D deployment
ws = wb.create_sheet("04_部署与推理")
rows = [
    ["D1", "部署形态", "reply_mode_service/app.py", "ONNX → FastAPI sidecar → 11021", "启动时 _load 加载 model.onnx", "模型怎么部署？", "ONNX Runtime + FastAPI，端口 11021", "D", "必背"],
    ["D2", "健康检查", "app.py L58", "GET /health 返回 status/model/backend", "start_all 健康检查会等 11021", "怎么知道服务活着？", "/health 返回 status=ok", "D", "必背"],
    ["D3", "预测接口", "app.py L68", "POST /predict，字符 tokenize → ONNX → softmax", "返回 mode/confidence/probs", "输入输出是什么？", "输入 text，输出三类概率", "D", "必背"],
    ["D4", "服务注册", "start_all.py L102", "reply-mode 端口 11021；model 不存在则跳过", "launch.ps1 一键启动", "怎么启动？", "launch.ps1 自动起；或 uvicorn 单独起", "D", "理解"],
    ["D5", "Web 集成", "web/app.py L528/L578", "生成建议前先问 11021；高置信度 decision/special 前置；LLM 失败兜底", "返回 local_model 字段", "本地模型参与了吗？", "参与，前置安全预检和兜底", "D", "必背"],
    ["D6", "为什么不用 fine-tune 上线", "finetune_reply_roberta.py", "400MB 编码器 vs 轻量 TextCNN ONNX", "fine-tune 作为对比实验", "微调模型上线了吗？", "没有；桌面 CPU 用轻量 ONNX，微调是实验", "D", "必背"],
    ["D7", "异常处理", "reply_mode_service/app.py；web/app.py", "模型缺失 503；请求超时/失败走规则", "HUD 仍可给文字建议", "服务挂了怎么办？", "Web 回退规则/LLM，HUD 仍能提示", "D", "理解"],
]
style_sheet(ws, "D · 部署与推理", "最低要求：ONNX + 11021 + /health + /predict；知道 Web 会调用它。", ["编号", "知识点", "项目位置/证据", "必须记住（1–2 句）", "项目里怎么做", "可能问题", "一句话回答", "人", "优先级"], rows, GREEN)

# E system
ws = wb.create_sheet("05_系统与演示")
rows = [
    ["E1", "窗口捕获", "desktop_app/window_assistant.py；wgc_capture.py", "WGC 抓窗口，不抓屏幕；覆盖可抓，最小化不行", "每 2 秒抓帧，变化才 OCR", "窗口被挡住能抓吗？", "能；WGC 抓窗口内容；最小化不行", "E", "必背"],
    ["E2", "OCR/左右气泡", "web/chat_parser.py", "只读对方；自己的气泡作为截断点", "左/右几何 + 颜色；pending 只取最后自己消息之后", "怎么区分自己和对方？", "左右位置 + 气泡颜色；自己消息不进 LLM", "E", "必背"],
    ["E3", "三模式", "web/app.py assistant_suggest", "chat 给建议；decision 要本人决定；special 不自动回", "规则快路径 + LLM + 本地 11021", "decision 和 special 区别？", "decision 是选择/承诺；special 是钱/风险/隐私", "E", "必背"],
    ["E4", "不重复/不带旧", "window_assistant.py；chat_parser.py", "文本指纹 + self 边界 + seen 集合", "同一句不重复分析；旧消息不进下一轮", "画面变了会重复吗？", "不会；文字没变就不重新生成/播报", "E", "必背"],
    ["E5", "语音", "course/services/tts_service/app.py；web/app.py", "edge-tts 兜底；失败重试；并发临时文件", "TTS 失败文字仍可用", "语音失败怎么办？", "HUD 提示语音失败，文字建议仍可用", "E", "理解"],
    ["E6", "Web 控制台", "web/static/console.html；console.js", "回复记录、重要消息、人设、桌面连接、快捷键偏好", "快捷键目前是界面演示", "快捷键能改吗？", "界面能改偏好；桌面实际热键仍是默认", "E", "理解"],
    ["E7", "演示顺序", "docs/defense/10分钟答辩演讲稿.md", "先功能，再三条消息，再部署", "chat/decision/special 各一条", "现场怎么演示？", "打开 QQ，HUD 跟随，发三条消息", "E", "必背"],
]
style_sheet(ws, "E · 系统与演示", "最低要求：WGC、只读对方、三模式、不重复；现场按三条消息演示。", ["编号", "知识点", "项目位置/证据", "必须记住（1–2 句）", "项目里怎么做", "可能问题", "一句话回答", "人", "优先级"], rows, LIGHT)

# 06 question bank
ws = wb.create_sheet("06_高频问答库")
rows = [
    ["Q01", "数据多少？", "A", "281 主集 + 1,000 候选池全部复核；不是 1,000 全人工原创"],
    ["Q02", "AI 预标算人工吗？", "A", "不算；label_llm 和 label 分开，人工确认才 reviewed=1"],
    ["Q03", "high 和 special 区别？", "A", "high 是重要度，不阻断；special 是风险，不自动回复"],
    ["Q04", "1000 为什么指标 281？", "A", "719 条模板候选同源，随机切分泄漏；正式指标用 281"],
    ["Q05", "TextCNN 是什么？", "B", "字符 Embedding + 2/3/4 卷积 + pooling + 分类头"],
    ["Q06", "为什么用 TextCNN？", "B", "神经网络链路；字符级不依赖分词；但 281 条下不如 TF-IDF"],
    ["Q07", "类别不平衡怎么办？", "B", "class weight balanced；special 更大权重"],
    ["Q08", "怎么防过拟合？", "B", "Dropout、早停、小模型、5 seeds；不把测试集调参"],
    ["Q09", "怎么调参？", "C", "6 组 × 2 seeds，验证集 macro-F1 选最佳"],
    ["Q10", "最佳参数？", "C", "emb64 / filters96 / dropout0.5 / lr0.002"],
    ["Q11", "为什么 macro-F1？", "C", "类别不均衡，macro 更看 special/decision"],
    ["Q12", "TextCNN 为什么低？", "C", "281 条小数据、special 50；线性基线更稳，真实 trade-off"],
    ["Q13", "微调怎么做的？", "B", "已有中文 BERT 编码器 + 新 3 类头；3 epochs"],
    ["Q14", "微调结果？", "C", "0.860 / 0.841；test 57，不能吹稳定"],
    ["Q15", "为什么不用微调上线？", "D", "400MB 编码器太重；部署轻量 TextCNN ONNX"],
    ["Q16", "ONNX 是什么？", "D", "跨框架推理格式；ONNX Runtime 加载，不用带 PyTorch"],
    ["Q17", "部署在哪？", "D", "11021 /health、/predict；start_all 注册"],
    ["Q18", "模型参与主流程吗？", "D", "Web 生成前调用 11021 做安全预检/兜底"],
    ["Q19", "窗口被覆盖能抓吗？", "E", "能，WGC 抓窗口；最小化/独占全屏不行"],
    ["Q20", "怎么只读对方？", "E", "左右位置 + 颜色；自己气泡作为截断点"],
    ["Q21", "旧消息会带进来吗？", "E", "不会；self 边界 + pending 截断 + seen 集合"],
    ["Q22", "重复画面会重复播报吗？", "E", "不会；文本指纹锁，同一句不重复"],
    ["Q23", "decision/special 怎么处理？", "E", "不生成自动回复，只提示；chat 才给建议"],
    ["Q24", "Voice 失败怎么办？", "E", "重试；失败显示文字仍可用"],
    ["Q25", "你个人做了什么？", "你", "数据/标注、TextCNN、fine-tune、ONNX 部署、HUD/Web"],
]
style_sheet(ws, "06 · 高频问答库", "每人先背自己块的 4–5 题；这张表用于互问。", ["编号", "问题", "负责块", "最短回答"], rows, GREEN)

# widths for QA sheet
ws.column_dimensions["A"].width = 8
ws.column_dimensions["B"].width = 34
ws.column_dimensions["C"].width = 16
ws.column_dimensions["D"].width = 80

wb.save(OUT)
print("saved", OUT)

