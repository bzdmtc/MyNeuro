# API 配置（加密存储 + 热加载）

> 状态：已落地（2026-11-19）。入口：桌宠右键 → 小零设置 → API。

## 1. 能力

- 设置页可改 **Base URL / 模型 / API Key**；
- Key 使用 Fernet 加密后存 `api_settings.key_ciphertext`，**不回传明文**，列表只显示尾号；
- 保存后立即 `refresh_llm()` 热加载，不重启 web；
- 「测试连接」发一次 `max_tokens=1` 的 chat 请求，返回延迟/模型/失败原因；
- 未在页面配置 Key 时，回退 `DEEPSEEK_API_KEY` 或 `.secrets/deepseek.key`。

## 2. 密钥管理

| 来源 | 优先级 |
|---|---|
| 页面保存（DB 加密） | 最高 |
| `DEEPSEEK_API_KEY` 环境变量 | 次之 |
| `.secrets/deepseek.key` | 兜底 |

加密主密钥：

- 生产：`ZLR_SECRET_KEY`（Fernet key，`Fernet.generate_key()` 生成）；
- 开发：自动生成 `web/data/secret.key`（已被 `.gitignore` 忽略，权限尽量 600）。

> 换主密钥会导致旧密文无法解密；生产请备份 `ZLR_SECRET_KEY`。

## 3. 接口（仅本机 127.0.0.1/::1）

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/pet/api` | 返回 base_url/model/has_key/key_hint（无明文） |
| PUT | `/api/pet/api` | 保存；`api_key` 留空表示保持原 Key |
| POST | `/api/pet/api/test` | 测试连接（CSRF） |

所有写操作走全局 CSRF 中间件；非本机请求 403。

## 4. 代码位置

- `web/api_config.py`：Fernet 加解密、读取/保存、mask；
- `web/app.py`：`refresh_llm()`、`/api/pet/api*`；
- `web/static/pet_settings.html/js`：API Tab；
- `web/migrations/versions/0004_api_settings.py`。

## 5. 已验证

- 保存假 Key `sk-test-1234abcd`：DB 中无明文，`key_hint=••••abcd`；
- 假 Base URL 测试返回 502，页面显示失败；
- 恢复默认后真实 DeepSeek 测试 200（约 1.3s），`/health.llm=true`；
- 无 CSRF 的 PUT 返回 403；
- 刷新页面后配置仍在，Key 不回显。

## 6. 限制

- API 配置目前是**设备级**（本机共享），不是按账号；
- 仅支持 OpenAI 兼容接口（DeepSeek/OpenAI/Ollama 的 OpenAI 端点）；
- 修改模型会影响聊天/教练/军师全部调用。
