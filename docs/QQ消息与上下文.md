# QQ 消息提取与群聊上下文分析

> 结论先说：
> - **官方 QQ 机器人只能收到「@机器人」的群消息和私聊消息**，拿不到群里没 @ 它的消息；
> - 所以“把整个群的聊天记录喂给模型分析”在官方接口下**做不到**；
> - 我们已实现「@ 消息自动入库 + 群聊上下文分析」，并预留了接 **OneBot（NapCat/LLOneBot）** 拿全量群消息的扩展点（有封号风险，需你确认）。

---

## 1. 官方机器人能拿到什么

| 来源 | 事件 | 能否拿到 |
|---|---|---|
| QQ 群 @机器人 | `GROUP_AT_MESSAGE_CREATE` | ✅ 只有被 @ 的那条 |
| QQ 私聊 | `C2C_MESSAGE_CREATE` | ✅ |
| QQ 频道 @ | `AT_MESSAGE_CREATE` | ✅ |
| QQ 群普通消息（没 @） | 无 | ❌ 官方不推送 |
| 群历史消息列表 | 无公开接口 | ❌ |

因此官方模式下能做的分析是：**围绕 @ 机器人的对话**（谁 @ 了什么、前后几条 @ 记录），
不是“监听整个群”。

想要整个群的消息，只能走**个人号协议框架**（NapCat / LLOneBot / OneBot 11）：
- 优点：能收全部群消息、可发消息、生态成熟；
- 风险：违反 QQ 用户协议，可能封号；不适合长期挂主号；
- 本项目的 `web/qq_adapter.py` 是官方接口，不含这类实现。

---

## 2. 已实现：上下文入库 + 分析

### 2.1 数据结构

- 存储：`web/context_store.py`，内存 + `web/data/context.json`（已 gitignore）
- key：`qq:<platform>:<group 或 user>`，例如 `qq:qq_group:ABC123`
- 每条：`{role, user, text, ts}`
- 每个 key 最多保留 200 条

### 2.2 QQ 消息自动进入上下文

`handle_qq()` 现在会：

1. 取该群最近 12 条上下文；
2. 作为历史消息拼进 DeepSeek 的 prompt（`pipeline(..., extra_context=...)`）；
3. 回复后，把「用户消息 + 小零回复」写回上下文。

所以同一个群里连续 @ 机器人，它会记得前面聊过什么。

### 2.3 手动灌入 / 查看 / 清空

```powershell
# 灌入一条（脚本、爬虫、OneBot 桥接都可以调）
curl -X POST http://127.0.0.1:11040/api/context/qq:qq_group:demo `
  -H "Content-Type: application/json" `
  -d '{"role":"user","user":"阿杰","text":"今晚有人打排位吗"}'

# 查看最近 20 条
curl http://127.0.0.1:11040/api/context/qq:qq_group:demo

# 列出所有 key
curl http://127.0.0.1:11040/api/context

# 清空
curl -X DELETE http://127.0.0.1:11040/api/context/qq:qq_group:demo
```

### 2.4 群聊分析接口

```powershell
curl -X POST http://127.0.0.1:11040/api/context/qq:qq_group:demo/analyze `
  -H "Content-Type: application/json" `
  -d '{"question":"群里现在什么气氛？我该怎么接话"}'
```

返回：

```json
{
  "key": "qq:qq_group:demo",
  "count": 6,
  "summary": "阿杰约打排位，小鹿下班累且被领导批评不想打，气氛轻松但小鹿略低落。",
  "sentiment": "平静",
  "topics": ["约打排位", "工作吐槽", "朋友调侃"],
  "suggestions": ["先安慰小鹿，别急着劝她打游戏", "可以提议改天再约或只打一把"],
  "latency_ms": 1775
}
```

---

## 3. 实测（2026-11-17）

用 5 条模拟群聊（阿杰约排位 / 小鹿累 / 被领导说）+ 1 条 @ 消息：

- 分析接口：正确总结氛围、话题、给出 3 条接话建议；
- @ 消息（`/qq/mock`）回复：
  > “（看向阿杰）人家都这么累了，还打什么排位。让小鹿休息吧，改天再约。”
  —— 说明上下文生效，不只是回最后一句。

---

## 4. 如果要“整个群”的消息（可选方案）

| 方案 | 做法 | 风险 |
|---|---|---|
| OneBot（NapCat/LLOneBot） | 个人号登录 → WS 推送所有群消息 → 写入 `/api/context` → 分析；回复走 OneBot API | 违反 QQ 协议，可能封号 |
| QQ 频道机器人 | 有权限的频道可拿更多消息（仍不是 QQ 群） | 需要频道权限，场景不同 |
| 官方群机器人 | 只拿 @ 消息 | 安全，但上下文有限 |

如果接受 OneBot 方案，可以新增 `web/qq_onebot.py`：
- 连接 `ws://127.0.0.1:3001`（NapCat）；
- 收到 `message.group` 事件 → `CONTEXT.add(...)`；
- 被 @ 时调用现有 `pipeline()`，用 OneBot `send_group_msg` 回复；
- 在 `/api/status` 加 `qq_onebot`，并写进 `launch.ps1`（按 `docs/需求与约束.md` 第 4 节）。

---

## 5. 隐私与保留

- 上下文只存本地 `web/data/context.json`，不入库；
- 每个 key 最多 200 条，可随时 DELETE；
- 分析请求会把最近 40 条发给 DeepSeek；如果群里有敏感信息，注意脱敏。
