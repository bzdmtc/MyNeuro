# 小零 · 会“读空气”的聊天回复助手（期末大作业）

**Windows Graphics Capture + RapidOCR + DeepSeek + CosyVoice2 / edge-tts + Web 控制台**。

这是一个独立的桌面聊天回复助手：AI 只判断消息类型并给建议，不替用户做承诺。

## 功能

- **窗口回复助手**：选择 QQ/微信聊天窗口，窗口被其他程序覆盖也可持续 OCR，不用最小化、不用切前台
- **两种输出**：普通聊天给一条可复制的建议；需要本人决定 / 敏感消息只提示，不自动回复
- **重要消息**：高情感消息高亮记录，不阻断聊天；可在 Web「重要消息」里回看
- **语音**：edge-tts 免费兜底，CosyVoice2 可选；失败自动重试，不重复播报
- **Web 控制台**：登录/注册、回复记录、语气人设、反馈、桌面连接、快捷键偏好界面
- **修正记忆**：在回复记录里把建议改成自己的说法，作为 few-shot 记忆；改模式则进入 TextCNN 候选复核队列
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
默认 `Alt+Ctrl+Enter` 确认发送，`Ctrl+Alt+Space` 重播；Web 端点击快捷键输入框后按新组合，保存后桌面 HUD 会动态重注册全局热键。

### 双窗口演示（管理员 / 普通用户）

Cookie 按 host 隔离，所以不要在同一 host 开两个账号：

```text
管理端：http://127.0.0.1:11040/admin
用户端：http://localhost:11040/console
```

两个地址指向同一个服务和数据库，但登录态各自独立；刷新不会把一个窗口变成另一个角色。

不要这样做：

```text
127.0.0.1:11040/admin
127.0.0.1:11040/console   # 同一 host，共享 cookie，会串成同一账号
```

如果浏览器仍串号，用 Edge InPrivate 窗口或另一个浏览器 Profile。

## 目录

```
desktop_app/         # 窗口源回复助手（WGC + HUD + 热键）
web/                 # 控制台 + API（11040）
course/services/     # ASR / TTS / CosyVoice / emotion
course/eval/         # 情感标注/评测、ASR、延迟
course/train/        # 回复模式分类实验
docs/                # 状态、排障、答辩材料
scripts/             # 环境与数据工具
```

## AI 流程：数据 → 标注 → 训练 → 调参 → 部署

### 1. 数据与人工标注

```text
1,068 条训练集，全部 reviewed=1
  281 条核心：人工 189 / 定向合成 79 / OCR 13
  487 条扩样复核：chat 243 / decision 142 / special 102
  300 条公开数据集：Slim-LCCC 150 + 客服任务 150（人工复核；chat 135 / decision 78 / special 87）
标签：chat 552 / decision 277 / special 239
重要度：high 97
```

标注口径：

```text
chat      日常闲聊/情绪
decision  需要本人决定，系统不自动答应
special   钱/安全/隐私/威胁等风险，不自动回复
high      重要度，不等于阻断
```

工具：`scripts/label_reply_mode_gui.py`（AI 预标 + 人工复核，快捷键 `1/2/3`、`h`、`r`）。

候选池：`course/eval/reply_mode_candidates.csv`（1,000 条已复核）+ `course/eval/reply_mode_expansion_candidates.csv`（487 条扩样复核）+ `course/eval/reply_mode_public_candidates.csv`（300 条公开数据集，Slim-LCCC 150 + 客服任务 150，全部人工复核），合计 **1,787 条**。查看命令：

```powershell
.\.envs\zlr\python.exe scripts\label_reply_mode_gui.py --csv course\eval\reply_mode_candidates.csv
```

公开数据补充（**300 条已人工复核并并入训练集**）：

```text
Slim-LCCC（Apache-2.0）：AI-ModelScope/Slim-LCCC-zh
客服任务语料（Apache-2.0，合成）：zhouyang55666/customer_json
产物：course/eval/reply_mode_public_candidates.csv（300 条，reviewed=1）
复核：scripts/label_reply_mode_gui.py --csv course\eval\reply_mode_public_candidates.csv
合并：scripts/merge_public_reviewed.py（已合并 300 条；训练集 1,068）
说明：docs/defense/公开数据来源与复核流程.md
```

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

结果（TextCNN 为 1,068 训练集随机切分；TF-IDF/fine-tune 仍为 281 核心数据）：

| 模型 | accuracy | macro-F1 |
|---|---|---|
| 规则基线（281） | 0.753 | 0.611 |
| char TF-IDF + LR（281） | 0.849 ± 0.023 | 0.809 ± 0.030 |
| char TextCNN（281 核心） | 0.812 ± 0.022 | 0.745 ± 0.037 |
| char TextCNN（1,068 训练集） | 0.8467 | 0.8294 |
| RoBERTa 编码器 + 3 类头 fine-tune（281） | 0.860（57 test） | 0.841（57 test） |

TextCNN 在 1,068 训练集上随机切分得到 0.8467 / 0.8294；其中 487 条是模板改写、300 条来自公开数据集，不能把新指标直接当独立泛化。281 核心测试仍为 0.812/0.745。保留两条路线，是为了说明“不是只跑了一个模型”，而不是把神经网络结果包装成更高。

### 3. 部署

TextCNN 导出为 ONNX，独立 sidecar：

```text
course/services/reply_mode_service/app.py
端口 11021
GET  /health
POST /predict  {"text":"明天能陪我去青城山吗？"}
```

`course/start_all.py` 已注册 `reply-mode` 服务。Web 端在生成建议前会调用 11021 做本地安全预检，并在 LLM 失败时用它兜底；最终是否发送仍由规则/用户确认决定。

详细实验记录：

- [神经网络流程：训练/调参/部署](docs/神经网络流程_训练调参部署.md)
- [人工标注素材](docs/人工标注素材_答辩.md)


## 关键指标

| 项 | 结果 |
|---|---|
| ASR CER | 2.11%（50 条合成），P50 78.5 ms |
| 情感/意图/攻击 F1 | 0.689 / 0.695 / 0.704 |
| 回复模式（TF-IDF + LR） | n=281，accuracy 0.849 ± 0.023，macro-F1 0.809 ± 0.030 |
| 回复模式（TextCNN 281 核心） | accuracy 0.812 ± 0.022，macro-F1 0.745 ± 0.037 |
| 回复模式（TextCNN 1,068 训练集） | accuracy 0.8467，macro-F1 0.8294（随机切分，偏高，不作泛化结论） |
| Web 端到端 | 文字约 0.7 s / 语音约 2–8 s（edge 首次） |

## 文档

- [当前状态](PROJECT_STATE.md)
- [窗口助手说明](desktop_app/README.md)
- [运行排障](docs/运行排障.md)
- [10 分钟答辩演讲稿](docs/defense/10分钟答辩演讲稿.md)
- [答辩证据索引](docs/defense/答辩证据索引.md)
- [部署手册](docs/部署手册.md)

## 模型/环境文件（不在 git 中）

GitHub 仓库只放代码和网页资源；以下大文件/私密文件未上传：

- `.envs/`、`.cache/`、`.secrets/`（DeepSeek key）
- `course/models/`（SenseVoice、RoBERTa、Qwen2.5-3B，共约 6.5 GB）
- `course/third_party/CosyVoice/`（模型 5.3 GB）
- `tools/ffmpeg.exe`（本地工具）

本项目当前依赖与运行说明见 [部署手册](docs/部署手册.md)。












