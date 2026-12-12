# 小零 · 会“读空气”的聊天回复助手（期末大作业）

基于 [ZerolanLiveRobot](https://github.com/AkagawaTsurunaki/ZerolanLiveRobot) v2.3.0 的思路改造：
**Windows Graphics Capture + RapidOCR + DeepSeek + CosyVoice2 / edge-tts + Web 控制台**。

> 虚拟人 / Live2D / 桌宠 / Electron 动画已从主链路和仓库中移除；只保留文字建议、语音和对话能力。

## 功能

- **窗口回复助手**：选择 QQ/微信聊天窗口，窗口被其他程序覆盖也可持续 OCR，不用最小化、不用切前台
- **两种输出**：普通聊天给一条可复制的建议；需要本人决定 / 敏感消息只提示，不自动回复
- **重要消息**：高情感消息高亮记录，不阻断聊天；可在 Web「重要消息」里回看
- **语音**：edge-tts 免费兜底，CosyVoice2 可选；失败自动重试，不重复播报
- **Web 控制台**：登录/注册、回复记录、语气人设、反馈、桌面连接、快捷键偏好界面
- **管理后台**：`/admin`，仅管理员；用户/反馈/审计/服务状态

## 快速开始

```powershell
# 启动服务：ASR / TTS / emotion / web
powershell -ExecutionPolicy Bypass -File .\launch.ps1 -NoBrowser

# 浏览器打开
# http://127.0.0.1:11040/console

# 停止
powershell -ExecutionPolicy Bypass -File .\launch.ps1 -Stop
```

窗口助手：

```powershell
# 服务启动后，双击或运行
.\启动窗口助手.bat
```

选择 QQ/微信聊天窗口 → 开始跟随。窗口可以被其他程序覆盖，但不要最小化。
默认 `Alt+Ctrl+Enter` 确认发送，`Ctrl+Alt+Space` 重播；Web 端的快捷键绑定目前是界面演示，实际热键仍为默认组合。

## 目录

```
desktop_app/         # 窗口源回复助手（WGC + HUD + 热键）
web/                 # 控制台 + API（11040）
course/services/     # ASR / TTS / CosyVoice / emotion
course/eval/         # 情感标注/评测、ASR、延迟
course/train/        # 回复模式分类实验
docs/                # 状态、排障、接口、答辩材料
scripts/             # 环境与数据工具
```

## AI 流程：数据 → 标注 → 训练 → 调参 → 部署

### 1. 数据与人工标注

```text
281 条回复决策数据，全部 reviewed=1
  人工整理     189
  定向合成      79（难例/边界，仅训练与验证）
  OCR 日志      13
标签：chat 174 / decision 57 / special 50
重要度：high 66
```

标注口径：

```text
chat      日常闲聊/情绪
decision  需要本人决定，系统不自动答应
special   钱/安全/隐私/威胁等风险，不自动回复
high      重要度，不等于阻断
```

工具：`scripts/label_reply_mode_gui.py`（AI 预标 + 人工复核，快捷键 `1/2/3`、`h`、`r`）。\n\n候选池：`course/eval/reply_mode_candidates.csv`，共 1,000 条；其中 281 条已复核，719 条待人工审批。审批命令：\n\n```powershell\n.\\.envs\\zlr\\python.exe scripts\\label_reply_mode_gui.py --csv course\\eval\\reply_mode_candidates.csv\n```

### 2. 训练与调参

```powershell
# 轻量基线：char TF-IDF + 类别加权 LogisticRegression
.\.envs\zlr\python.exe course\train\train_reply_mode.py --seeds 5

# 神经网络：char TextCNN（PyTorch）
.\.envs\cosy\Scripts\python.exe course\train\train_reply_mode_nn.py
```

TextCNN 做了：

```text
字符级 embedding
2/3/4 卷积核
Dropout
类别权重（special 稀缺）
训练/验证/测试分层切分
6 组超参数 × 2 seeds 网格搜索
5 seeds 最终评测
导出 ONNX
```

结果（同一 281 条数据，测试含合成难例）：

| 模型 | accuracy | macro-F1 |
|---|---|---|
| 规则基线 | 0.753 | 0.611 |
| char TF-IDF + LR | 0.849 ± 0.023 | 0.809 ± 0.030 |
| char TextCNN（神经） | 0.812 ± 0.022 | 0.745 ± 0.037 |

神经模型没有超过轻量 TF-IDF，这是小数据（281 条、special 仅 50 条）下的真实结果；保留两条路线是为了说明“不是只跑了一个模型”，而不是把神经网络结果包装成更高。

### 3. 部署

TextCNN 导出为 ONNX，独立 sidecar：

```text
course/services/reply_mode_service/app.py
端口 11021
GET  /health
POST /predict  {"text":"明天能陪我去青城山吗？"}
```

`course/start_all.py` 已注册 `reply-mode` 服务。生产回复仍以 **LLM + 安全规则**为主，神经模型作为可替换的辅助分类器，不直接决定是否发送。

详细实验记录：

- [神经网络流程：训练/调参/部署](docs/神经网络流程_训练调参部署.md)
- [人工标注素材](docs/人工标注素材_答辩.md)


## 关键指标

| 项 | 结果 |
|---|---|
| ASR CER | 2.11%（50 条合成），P50 78.5 ms |
| 情感/意图/攻击 F1 | 0.689 / 0.695 / 0.704 |
| 回复模式（TF-IDF + LR） | n=281，accuracy 0.849 ± 0.023，macro-F1 0.809 ± 0.030 |
| 回复模式（TextCNN） | accuracy 0.812 ± 0.022，macro-F1 0.745 ± 0.037 |
| Web 端到端 | 文字约 0.7 s / 语音约 2–8 s（edge 首次） |

## 文档

- [当前状态](PROJECT_STATE.md)
- [窗口助手说明](desktop_app/README.md)
- [运行排障](docs/运行排障.md)
- [接口契约](docs/01_接口契约.md)
- [最终答辩一页纸](docs/最终答辩一页纸.md)
- [部署手册](docs/部署手册.md)

## 模型/环境文件（不在 git 中）

GitHub 仓库只放代码和网页资源；以下大文件/私密文件未上传：

- `.envs/`、`.cache/`、`.secrets/`（DeepSeek key）
- `course/models/`（SenseVoice、RoBERTa、Qwen2.5-3B，共约 6.5 GB）
- `course/third_party/CosyVoice/`（模型 5.3 GB）
- `tools/ffmpeg.exe`（本地工具）

原 ZerolanLiveRobot 为 MIT；本项目已移除其 Live2D/虚拟人运行部分。


