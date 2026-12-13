from __future__ import annotations
import shutil
import subprocess
import zipfile
from pathlib import Path

ROOT = Path(r"D:\AI_Pri_Ass")
PKG = ROOT / "提交包_待填学号组名"
DOCS = ROOT / "docs" / "final"
SYS = DOCS / "系统文档"

# Resolve and verify the only directory we replace.
if PKG.exists():
    assert PKG.resolve() == (ROOT / "提交包_待填学号组名").resolve()
    shutil.rmtree(PKG)
PKG.mkdir(parents=True)

# 01/02/05: PPT, report, system documents
shutil.copy2(DOCS / "答辩PPT.pptx", PKG / "01_答辩PPT.pptx")
shutil.copy2(DOCS / "项目总结报告.docx", PKG / "02_项目总结报告.docx")
(PKG / "05_系统文档").mkdir()
for f in sorted(SYS.glob("*.docx")):
    shutil.copy2(f, PKG / "05_系统文档" / f.name)

# 04: datasets + small trained models
data_dir = PKG / "04_数据集与模型" / "数据集"
model_dir = PKG / "04_数据集与模型" / "模型"
data_dir.mkdir(parents=True)
model_dir.mkdir(parents=True)
for name in ["reply_mode_pool.csv", "reply_mode_candidates.csv",
             "reply_mode_expansion_candidates.csv", "emotion_pool.csv", "emotion_gold.csv"]:
    src = ROOT / "course" / "eval" / name
    if src.exists():
        shutil.copy2(src, data_dir / name)
for name in ["reply_mode_nn", "reply_mode_roberta_ft"]:
    src = ROOT / "course" / "train" / "results" / name
    if src.exists():
        shutil.copytree(src, model_dir / name)
for name in ["reply_mode_metrics.json"]:
    src = ROOT / "course" / "train" / "results" / name
    if src.exists():
        shutil.copy2(src, model_dir / name)

shutil.copy2(SYS / "04_数据集与模型文件说明.docx", PKG / "04_数据集与模型" / "04_数据集与模型文件说明.docx")

# 03: source archive from the tracked tree only
subprocess.run(
    ["git", "archive", "--format=zip", "--output", str(PKG / "03_项目源码.zip"), "HEAD"],
    cwd=ROOT, check=True,
)

# 00: self-check and a short readme
shutil.copy2(SYS / "00_提交材料自检表.docx", PKG / "00_提交材料自检表.docx")

readme = """小零 · 期末作品提交包

提交前必须做：
1. 把本文件夹重命名为：学号1 学号2 …_组名
   例如：20230001 20230002 20230003 20230004 20230005_小零组
2. 确认《02_项目总结报告.docx》第 7 节分工表；姓名已填，学号仍留空，按实际调整分工。
3. 确认《01_答辩PPT.pptx》能在 5 分钟内讲完；当前 20 页偏多，建议压缩或把细节页设为备用。
4. 如果老师要求提交全部大模型，把 SenseVoice / 情感 ONNX / Qwen / CosyVoice 从台式机
   按《04_数据集与模型/大数据与模型获取说明.txt》放进来；否则保留说明即可。

目录：
00_提交材料自检表.docx
01_答辩PPT.pptx
02_项目总结报告.docx
03_项目源码.zip
04_数据集与模型/
  数据集/  （768 中心集、1,487 候选、情感评测）
  模型/    （TextCNN ONNX、fine-tune head、指标）
  04_数据集与模型文件说明.docx
  大数据与模型获取说明.txt
05_系统文档/
  00_提交材料自检表.docx
  01_需求分析文档.docx
  02_系统设计说明文档.docx
  03_操作手册.docx
  04_数据集与模型文件说明.docx
"""
(PKG / "README_提交前必读.txt").write_text(readme, encoding="utf-8")

big = """大数据与模型获取说明

本轻量包只包含文本数据、TextCNN ONNX 和 fine-tune head，不包含以下大文件：
- course/models/sensevoice/          约 228 MB，ASR
- course/models/roberta4_affect.onnx 及其 .data，约 388 MB，情感
- course/models/Qwen2.5-3B-Instruct/ 本地大模型
- course/models/CosyVoice/            可选音色

如果老师要求“训练好的模型全部随包”，从台式机 D:\\AI_Pri_Ass\\course\\models
拷贝对应目录到本目录下的 模型/ 即可。DeepSeek API key 不要放进提交包。

没有大模型时：
- Web 仍可运行；
- 情感服务缺失会降级到规则；
- 回复模式 11021 使用本包里的 ONNX，不受影响。
"""
(PKG / "04_数据集与模型" / "大数据与模型获取说明.txt").write_text(big, encoding="utf-8")

# Zip the folder with forward-slash entries.
zip_path = ROOT / "提交包_待填学号组名.zip"
if zip_path.exists():
    zip_path.unlink()
with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
    for p in sorted(PKG.rglob("*")):
        if p.is_file():
            z.write(p, p.relative_to(ROOT).as_posix())

print("package", PKG)
print("zip", zip_path, zip_path.stat().st_size)
for p in sorted(PKG.rglob("*")):
    print(p.relative_to(PKG), p.stat().st_size if p.is_file() else "<dir>")
