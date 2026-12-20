# PROJECT_STATE

> 当前项目：**小零 · 会“读空气”的聊天回复助手**  
> 最后更新：2026-12-13

## 1. 当前状态

```text
主链路已跑通：WGC 捕获 → OCR → 三模式决策 → TTS → Web 控制台
```

| 服务 | 端口 | 状态 |
|---|---|---|
| ASR | 11001 | 可用 |
| TTS 网关 | 11004 | 可用 |
| 情感/意图 | 11020 | 可用 |
| reply-mode ONNX | 11021 | 可用 |
| Web / 控制台 | 11040 | 可用 |
| HUD | 本机 | 可用 |

## 2. 已完成

- 窗口捕获：WGC，窗口被覆盖仍可读；最小化/独占全屏为边界；
- 左右气泡解析：只读对方，自己的消息不进上下文；
- 三模式：chat / decision / special；decision、special 不自动回复；
- 重要消息：high 记录，不阻断；
- 语音：edge-tts 兜底，失败重试，不重复播报；
- Web：登录/注册、回复记录、重要消息、人设、反馈、桌面连接、快捷键偏好界面；
- 数据：1,068 条训练集（281 核心 + 487 扩样复核 + 300 公开数据集）；候选池 1,787 条（1,000 + 487 + 300），全部复核；公开数据来自 Slim-LCCC / 客服任务语料并人工复核；
- 模型：TF-IDF 基线 + char TextCNN；TextCNN 已导出 ONNX 并在 11021 部署；
- 测试：API 五模式、TTS 并发、桌面全流程、部署健康检查。

## 3. 关键指标

```text
规则基线       acc 0.753  macro-F1 0.611
TF-IDF + LR    acc 0.849±0.023  macro-F1 0.809±0.030（281）
char TextCNN   acc 0.812±0.022  macro-F1 0.745±0.037（281 核心）
char TextCNN   acc 0.8467 / 0.8294（1,068 训练集，随机切分偏高）
```

## 4. 关键路径

```text
desktop_app/window_assistant.py   HUD / WGC / OCR / 热键
web/app.py                        控制台 API / 三模式 / TTS / 重要消息
web/chat_parser.py                左右气泡解析
course/train/train_reply_mode.py  TF-IDF 基线
course/train/train_reply_mode_nn.py TextCNN 训练/调参/ONNX
course/services/reply_mode_service/app.py 11021 部署
scripts/label_reply_mode_gui.py   人工标注
```

## 5. 启动与停止

```powershell
powershell -ExecutionPolicy Bypass -File .\launch.ps1 -NoBrowser
.\启动窗口助手.bat
powershell -ExecutionPolicy Bypass -File .\launch.ps1 -Stop
```

## 6. 已知边界

```text
special 召回有限
1,068 训练集也不是大数据；扩样含模板改写，0.8467 不作泛化结论
窗口最小化/独占全屏抓不到
快捷键绑定接入 Web 配置，HUD 动态重注册全局热键
```




