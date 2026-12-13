============================================================
小零 · 笔记本部署模型包
============================================================

这个压缩包只包含“模型 / 运行时工具”，不包含：
  - DeepSeek key
  - .envs / .venv
  - 代码（代码从 GitHub 拉）
  - 用户数据库（可选）

下面统一用 <项目根目录> 表示代码所在目录：

  笔记本：<项目根目录> = C:\AI_Pri_Ass
  台式机（原开发机）：<项目根目录> = D:\AI_Pri_Ass

在 PowerShell 里先设一次，后面所有命令都直接用它：

  $ProjectRoot = "C:\AI_Pri_Ass"
  Set-Location $ProjectRoot

解压后，请把里面的 course / tools **合并**到 <项目根目录>。

不要直接解压成一个新文件夹，否则路径会变成：
  <项目根目录>\payload\course\...
这样程序找不到模型。


一、解压后应该看到
------------------------------------------------------------
<项目根目录>\course\models\sensevoice\model.int8.onnx
<项目根目录>\course\models\sensevoice\tokens.txt

<项目根目录>\course\models\roberta4_affect.onnx
<项目根目录>\course\models\roberta4_affect.onnx.data

<项目根目录>\course\train\results\reply_mode_nn\
  model.onnx
  model.onnx.data
  vocab.json
  config.json
  metrics.json
  tuning.json

<项目根目录>\tools\ffmpeg.exe


二、DeepSeek key 不要放这个压缩包
------------------------------------------------------------
key 是敏感信息，不要通过 QQ 群/普通聊天发送。

推荐：
  1. U 盘拷贝
  2. 或把 key 放进加密压缩包，密码用另一种方式告诉对方
  3. 或直接在笔记本上手动创建：

<项目根目录>\.secrets\deepseek.key

文件内容只放 key，一行，不要引号，不要 Bearer。


三、解压后检查
------------------------------------------------------------
PowerShell（先设好 $ProjectRoot）：

  Test-Path "$ProjectRoot\course\models\sensevoice\model.int8.onnx"
  Test-Path "$ProjectRoot\course\models\roberta4_affect.onnx"
  Test-Path "$ProjectRoot\course\models\roberta4_affect.onnx.data"
  Test-Path "$ProjectRoot\course\train\results\reply_mode_nn\model.onnx"
  Test-Path "$ProjectRoot\tools\ffmpeg.exe"
  Test-Path "$ProjectRoot\.secrets\deepseek.key"

全部 True 才继续。


四、情绪模型可选
------------------------------------------------------------
如果笔记本内存紧张，可以不要：
  course\models\roberta4_affect.onnx
  course\models\roberta4_affect.onnx.data

删掉或改名后，start_all 会把 emotion 降级成 rules。

不要只保留 .onnx 而删掉 .onnx.data，
否则 11020 可能起不来。

注意：想让情感模型真正生效（而不是 rules），还需要
  course\models\roberta4\vocab.txt（tokenizer 目录）
并且
  .\.venv\Scripts\python.exe -m pip install transformers
两者缺一个，11020 仍以 rules 运行（状态正常，但用的是规则）。


五、代码从 GitHub 拉
------------------------------------------------------------
  $ProjectRoot = "C:\AI_Pri_Ass"
  git clone https://github.com/bzdmtc/MyNeuro.git $ProjectRoot

如果已有代码：

  Set-Location $ProjectRoot
  git pull --ff-only origin main


六、启动
------------------------------------------------------------
  Set-Location $ProjectRoot
  powershell -ExecutionPolicy Bypass -File .\launch.ps1 -Minimal -NoBrowser

然后新开一个窗口（仍在 <项目根目录>）：

  .\.venv\Scripts\python.exe desktop_app\window_assistant.py

或直接双击 <项目根目录>\启动窗口助手.bat（已改成不写死盘符，.venv 优先、.envs\zlr 回退）。


七、健康检查
------------------------------------------------------------
11001 ASR
11004 edge TTS
11020 emotion
11021 reply mode
11040 Web

全部 OK 再演示。
============================================================
