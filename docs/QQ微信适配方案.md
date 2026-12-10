# QQ / 微信桌面端适配方案

> 结论先行：**不存在可直接依赖的“QQ/微信 PC 客户端 CSS 开发规范”**。
> 可以依赖的是窗口元数据、可访问性树（如果当前版本暴露）、视觉锚点、OCR/视觉模型，以及按客户端版本维护的适配器。

## 1. 事实核对

### QQ NT

- Windows QQ NT 是 Electron 应用，界面资源打包在客户端内；
- CSS 不是公开 API，版本更新会改类名/结构；
- 社区项目 [WeQ 的 QQ NT 外观记录](https://github.com/weq-devs/weq/blob/09d52f23c3606668afe828273c0a6953a65532a1/docs/develop/qqnt-appearance-20261105.md) 明确写的是“本机静态样式提取”，并声明不把原始 CSS/规则索引进仓库，也不宣称读取了所有运行时 computed style；
- 因此它适合做主题仿制参考，**不适合作为聊天识别契约**。

本机 UIA 探针实测（`scripts/uia_probe.ps1`）：

```text
QQ pid=8228 title='小号' hwnd=526174
ControlType.Window  class='Chrome_WidgetWin_1'
  ControlType.Pane  class='Intermediate D3D Window'
```

当前 QQ 窗口没有把消息列表、输入框作为 UIA 子节点暴露出来。  
可能存在“未开启辅助功能/版本差异”的情况，但不能假设所有机器都有完整控件树。

### 微信 Windows

- 微信 PC 客户端是原生应用，不是网页；
- 微信开放文档主要是小程序、公众号、开放平台 API，不是 PC 聊天窗口的 CSS；
- 社区自动化项目 [EasyChat](https://github.com/ltenjoy/easychat/blob/70f6f4122cbe18bc10ebe84527031627555a7824/CLAUDE.md) 使用 `uiautomation`，但需要开启 Windows 讲述人，并且 **每个微信版本维护一套硬编码控件深度**；
- 这说明 UIA 可以作为辅助，但不能当稳定契约。

### 结论

不要：

- 解析/修改 QQ/微信安装目录里的 CSS；
- 依赖固定百分比裁剪；
- 依赖一套 UIA 路径跨版本不变。

应该：

```text
客户端适配器
+ 窗口/进程/标题/模式识别
+ 动态视觉锚点
+ OCR 气泡结构
+ 低置信度视觉模型兜底
+ 用户确认
```

## 2. 两种窗口模式

### 主窗口

```text
左侧导航 / 会话列表 / 当前聊天区 / 输入框
```

风险：

- 会话列表、群名、未读角标会被 OCR；
- 当前聊天区的位置随侧栏宽度变化；
- 群聊/联系人列表容易混进上下文。

### 独立聊天窗口

```text
标题栏 / 聊天区 / 输入框
```

风险最低，应作为 v1 推荐模式。

识别方式：

- 进程名：`QQ.exe` / `Weixin.exe` / `WeChat.exe`；
- 窗口标题：主窗口通常是 `QQ` / `微信`，独立窗口通常是联系人/群名；
- 窗口结构：视觉上检测左侧会话栏是否存在；
- 不能只靠标题（多语言、改版、群名恰好叫“QQ”）；
- 不确定时让用户选择“主窗口 / 独立窗口”。

## 3. 适配器接口

```python
class ChatAdapter:
    app: str                 # qqnt / wechat
    version: str             # 检测或用户选择
    mode: str                # main / standalone / unknown

    def detect(self, window) -> bool: ...
    def locate_viewport(self, screenshot) -> Rect: ...
    def locate_input(self, screenshot) -> Rect: ...
    def parse_messages(self, screenshot, ocr_items) -> list[Message]: ...
```

`Message`：

```json
{
  "side": "other",
  "text": "在吗？",
  "bbox": [96, 709, 150, 735],
  "confidence": 0.98
}
```

## 4. 动态定位，不固定百分比

优先顺序：

1. **UIA**：如果当前版本暴露了输入框/消息列表，直接拿控件 bounds；
2. **视觉锚点**：
   - 输入框：底部大矩形 + “输入”占位 + 发送按钮；
   - 标题栏：顶部标题/关闭按钮；
   - 会话栏：左侧固定宽度导航，但通过视觉结构判断，不写死百分比；
   - 聊天内容区 = 标题栏下沿 → 输入框上沿；
3. **视觉模型**：截图 + OCR boxes，返回 `viewport/messages/side`；
4. **用户框选**：兜底。

固定 5%–92% 只能作为最后兜底，不能作为主方案。

当前已落地：

- `web/chat_layout.py`：
  - 根据进程/标题区分 QQ、微信，以及 `standalone/main`；
  - 在独立窗口中用横向分隔线检测标题栏下沿和输入框上沿；
  - 对检测结果做质量门禁：输入框线必须靠近窗口底部，否则判定失败；
  - 返回 `anchors` / `roi` / `main-window` / `full-window` 来源与置信度。
- `web/chat_parser.py` 已移除 5%–92% 主过滤，只保留窗口边界和文本质量检查。
- 主窗口或锚点定位失败时，**不拿全图硬识别**，而是要求用户框选聊天区。
- 主窗口后续通过 UIA/视觉模型定位，不靠猜。

## 5. 视觉模型兜底

只在以下情况调用：

- UIA 不可用；
- 锚点检测置信度低；
- OCR 出现可疑文本；
- 气泡左右无法判断。

输入：

```text
截图（必要时裁到内容区）
+ OCR 文本框
+ app/mode 提示
```

输出：

```json
{
  "viewport": [x, y, w, h],
  "messages": [
    {"side": "other", "text": "...", "bbox": [...], "confidence": 0.94}
  ]
}
```

约束：

- 只做布局/角色/文本校验，不生成回复；
- 与 OCR 交叉校验，不一致就暂停；
- 默认本地；云端 VLM 必须用户显式开启并提示隐私。

参考：

- [UseChat：本地 OCR + 视觉模型结构化消息](https://shennian.net/en/blog/usechat)
- [OmniParser：截图转 UI 结构化元素](https://huggingface.co/microsoft/OmniParser)
- [EasyChat：WeChat UIA 与版本适配](https://github.com/ltenjoy/easychat/blob/70f6f4122cbe18bc10ebe84527031627555a7824/CLAUDE.md)
- [Electron Accessibility](https://www.electronjs.org/docs/latest/tutorial/accessibility)

## 6. 分阶段落地

### P0：先做探针，不写死

- 保留 `scripts/uia_probe.ps1`；
- 对 QQ/微信各版本 dump 控件树；
- 形成 `qqnt-<version>.json` / `wechat-<version>.json` 适配配置；
- 确认独立窗口和主窗口的实际差异。

### P1：独立窗口优先

- 检测 `main/standalone`；
- 独立窗口用动态输入框锚点定位内容区；
- 主窗口先提示“建议双击开独立窗口”，或使用视觉锚点找聊天区。

### P2：气泡与话轮

- OCR bbox → 气泡分组；
- 左右/颜色/头像 → sender；
- 最近自己的消息截断；
- `awaiting_user`，不重复建议。

### P3：视觉模型兜底

- 只在低置信度使用；
- 通过 schema 校验，不直接信任自由文本；
- 失败就暂停，不猜。

### P4：回归集

```text
QQ NT / 微信 4.x
主窗口 / 独立窗口
浅色 / 深色 / 换肤
800×600 / 1536×816 / 1920×1080
单聊 / 群聊 / 引用 / 图片
```

## 7. 对用户的启动规范

推荐但不作为硬编码前提：

```text
1. 尽量双击/右键打开独立聊天窗口
2. 窗口最大化
3. 不要最小化
4. 不切换会话、不滚动
5. 首次可确认聊天区
```

即使不满足，也通过动态锚点/视觉模型降级，而不是因为比例不对直接失败。
