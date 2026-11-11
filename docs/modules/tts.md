# TTS 模块（A-02，临时后端）

## 状态
- 服务：`course/services/tts_service/app.py`，端口 **11004**
- 当前后端：**edge-tts**（临时，免费、无需 key、在线）
- 目标后端：**CosyVoice2-0.5B**（本地，11/13 硬截止）
- 已通过：`/tts/predict` 返回 `audio/wav`

## 实测

| 项 | 值 |
|---|---|
| 文本 | 今天也谢谢你来看我，我们一起聊聊天吧。 |
| 首次延迟 | 1.27 s（含网络） |
| 缓存命中 | 24 ms |
| 音频 | 24 kHz / mono / wav，约 171 KB |

## 情感 → 语气映射（临时）

| 标签 | rate | pitch | volume |
|---|---|---|---|
| 开心 | +8% | +2Hz | 0 |
| 平静 | 0 | 0 | 0 |
| 难过 | -8% | -2Hz | 0 |
| 生气 | +12% | +1Hz | +10% |
| 惊讶 | +15% | +5Hz | 0 |

> 文件名解析改为“取第二个方括号里、且属于情感枚举的标签”，因为路径里有 `[zh]`。

## 运行

```powershell
D:\AI_Pri_Ass\.envs\asr\Scripts\python.exe -m uvicorn app:app `
  --host 127.0.0.1 --port 11004 `
  --app-dir D:\AI_Pri_Ass\course\services\tts_service
```

## CosyVoice2 计划
- 独立 venv（Python 3.10/3.11 + torch），clone 官方仓库 + 子模块；
- 模型：`iic/CosyVoice2-0.5B`（或更新的 Fun-CosyVoice3-0.5B）；
- 接口不变：从 `refer_wav_path` 解析情感，映射到 instruct 文本；
- 11/13 前出不了 wav → 保留 edge-tts，报告中写“本地/云端双模”，不再纠缠。

## 待办
- [ ] CosyVoice2 安装（A-02b）
- [ ] 参考音频替换静音占位
- [ ] 首包延迟 / 缓存命中率
