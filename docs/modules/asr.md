# ASR 模块（A-01）

## 状态
- 服务：`course/services/asr_service/app.py`，端口 **11001**
- 模型：SenseVoice-Small int8（sherpa-onnx）
- 设备：CPU，2 线程
- 已通过：`/health`、`/asr/predict`、`/asr/stream-predict`

## 实测（2026-11-10）

| 项 | 值 |
|---|---|
| 测试音频 | `data/asr_clips/zh_sample.wav`（5.6 s） |
| 转写 | 开饭时间早上9点至下午5点。 |
| 延迟 | 126–157 ms（服务端 decode 约 100–130 ms） |
| 模型体积 | 239 MB（int8） |
| 启动加载 | 约 1 s |

### 50 条合成测试集（edge-tts，4 种音色/3 种语速）

| 指标 | 值 |
|---|---|
| CER（字错率） | **2.11%** |
| 完全正确 | **90%** |
| 延迟 P50 / P95 | **78.5 / 102.9 ms** |
| 典型错误 | 小零→小玲、数字/单位规范化（四 g→4G）、句末标点 |

> 合成语音比真实麦克风容易，后面要用真人录音再测一次；当前结果作为“模型可用”的下限证据。
> 明细：`docs/asr_eval.json`；脚本：`course/eval/make_asr_clips.py`、`course/eval/eval_asr.py`。

## 运行

```powershell
D:\AI_Pri_Ass\.envs\asr\Scripts\python.exe -m uvicorn app:app `
  --host 127.0.0.1 --port 11001 `
  --app-dir D:\AI_Pri_Ass\course\services\asr_service
```

模型下载：

```powershell
D:\AI_Pri_Ass\.envs\asr\Scripts\python.exe `
  D:\AI_Pri_Ass\course\services\asr_service\download_model.py
```

## 坑：System32 里的旧 ONNX Runtime

Windows 自带 `C:\Windows\System32\onnxruntime.dll`（1.17.1），会盖过 pip 安装的新版，
导致 `sherpa-onnx` 报：

```
The requested API version [24] is not available ... Current ORT Version is: 1.17.1
```

修复：在 `import sherpa_onnx` **之前**显式加载新 DLL：

```python
import onnxruntime, ctypes, os
capi = Path(onnxruntime.__file__).parent / "capi"
os.add_dll_directory(str(capi))
ctypes.WinDLL(str(capi / "onnxruntime.dll"))
```

这一条已写进 `app.py` 的 `_preload_onnxruntime()`。

## 待办
- [ ] 50 条测试音频 + CER
- [ ] 云端兜底（A-04）
- [ ] VAD pre-roll/hangover（C 线程）
