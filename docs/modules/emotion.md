# Emotion / 门控模块（B-03 + C-02）

## 状态
- 服务：`course/services/emotion_service/app.py`，端口 **11020**
- 当前后端：**roberta**（`EMOTION_BACKEND=roberta`）
- 可切换：`roberta|onnx|hybrid|rules`
- 接口：`/emotion/predict`、`/emotion/config`、`/health`

## 已跑通

| 项 | 结果 |
|---|---|
| TextCNN ONNX | `danmaku_affect.onnx`（20 KB + 2.7 MB data），0.2–0.6 ms |
| RoBERTa ONNX | `roberta_affect.onnx`（407 MB），**14–19 ms** CPU |
| RoBERTa 测试 | sentiment F1 0.647 / intent 0.673 / toxic 0.720（4.7k 银标） |
| 规则后端 | 单条 <1 ms，意图/攻击性可用 |
| 情感 hook | `agent/api.py` 调用，热路径 **2–20 ms** |

## 为什么默认 rules

- 当前 ONNX 是 **weak 标签**训练的小模型，情感/意图 F1 不足（见实验记录 E1）；
- 用它做门控会把“打开浏览器”判成“吐槽”，演示会翻车；
- 正式银标/金标模型出来后，把 `EMOTION_BACKEND` 切到 `onnx` 即可，接口不变。

## 门控策略（`bot.py::_danmaku_gate`）

| 条件 | 行为 |
|---|---|
| 意图 = 提问/指挥/求互动 | 必回 |
| 攻击性 = 攻击 | 必回（用于化解/过滤） |
| 情感 = 开心 | 35% 抽样，5 s 限流 |
| 其他 | 8% 抽样，5 s 限流 |
| 服务不可用 | 默认回（不因模型挂掉而沉默） |

`DANMAKU_GATE=0` 可一键关闭，退回“每条都回”。

## 下一步

- 银标模型训练完成后切换 `EMOTION_BACKEND=onnx`；
- 用 200 条人工抽检算准确率，写入 `docs/04_实验记录.md`；
- 加级联：置信度低时回退 LLM 情感判断。
