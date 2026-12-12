"""Generate 50 synthetic Chinese ASR test clips with known transcripts.

Uses edge-tts (online) + ffmpeg -> 16 kHz mono wav. The transcripts are
ground truth, so CER can be computed without manual transcription.
"""
from __future__ import annotations

import asyncio
import json
import random
import subprocess
from pathlib import Path

import edge_tts

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "asr_clips"
FFMPEG = ROOT / "tools" / "ffmpeg.exe"
MANIFEST = OUT / "manifest.jsonl"

SENTENCES = [
    "你好小零，今天过得怎么样",
    "请帮我打开浏览器",
    "现在几点了",
    "今天直播间有多少人",
    "我想听你唱首歌",
    "你能看见屏幕上的字吗",
    "这道题的答案是多少",
    "明天天气怎么样",
    "我很喜欢你",
    "这操作也太菜了吧",
    "主播能再讲一遍吗",
    "欢迎来到直播间",
    "刚才那句话没听清",
    "给我讲个笑话吧",
    "你觉得我今天好看吗",
    "帮我查一下明天的机票",
    "这个游戏怎么玩",
    "声音再大一点",
    "我来自广东深圳",
    "现在是晚上八点半",
    "请把麦克风关掉",
    "你最喜欢吃什么",
    "今天直播间气氛真好",
    "这首歌叫什么名字",
    "能推荐一部电影吗",
    "我的名字叫小明",
    "请重复一遍刚才的话",
    "我们一起打游戏吧",
    "这个价格太贵了",
    "你觉得人工智能会取代人类吗",
    "我想点一首周杰伦的歌",
    "麻烦把字幕打开",
    "今天外面下雨了",
    "你睡觉的时候会做梦吗",
    "帮我记住明天要交作业",
    "这个模型准确率是多少",
    "请用开心的语气说话",
    "你能不能模仿一下猫叫",
    "我昨天看了一部很好看的动画",
    "周末有什么安排",
    "把音量调到百分之五十",
    "你觉得我该买哪台电脑",
    "这台笔记本只有四 g 显存",
    "训练一个模型大概要多久",
    "请总结一下今天的聊天",
    "有人刷礼物了快谢谢他",
    "我想看看你的桌面上有什么",
    "今天吃了火锅",
    "我们下播吧",
    "晚安小零",
]

VOICES = [
    "zh-CN-XiaoxiaoNeural",
    "zh-CN-YunxiNeural",
    "zh-CN-YunjianNeural",
    "zh-CN-XiaoyiNeural",
]
RATES = ["-10%", "+0%", "+10%"]


async def synth(text: str, voice: str, rate: str, idx: int) -> dict:
    mp3 = OUT / f"{idx:03d}.mp3"
    wav = OUT / f"{idx:03d}.wav"
    communicate = edge_tts.Communicate(text, voice, rate=rate)
    await communicate.save(str(mp3))
    proc = subprocess.run(
        [str(FFMPEG), "-y", "-loglevel", "error", "-i", str(mp3), "-ar", "16000", "-ac", "1", str(wav)],
        capture_output=True,
    )
    mp3.unlink(missing_ok=True)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.decode("utf-8", "ignore")[:300])
    return {"id": f"{idx:03d}", "path": str(wav), "text": text, "voice": voice, "rate": rate}


async def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    random.seed(42)
    tasks = []
    for idx, text in enumerate(SENTENCES, 1):
        voice = random.choice(VOICES)
        rate = random.choice(RATES)
        tasks.append(synth(text, voice, rate, idx))
    # sequential-ish batches to avoid rate limiting
    results = []
    for i in range(0, len(tasks), 5):
        results.extend(await asyncio.gather(*tasks[i:i + 5]))
        print(f"done {len(results)}/{len(tasks)}")
    with MANIFEST.open("w", encoding="utf-8") as f:
        for row in results:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"manifest: {MANIFEST}")


if __name__ == "__main__":
    asyncio.run(main())

