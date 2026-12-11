"""Decide whether a message is normal chat or requires the user's own decision.

The LLM is the primary classifier (see the prompt in app.py). These rules are a
safety net for the fallback path and for clear invitations, so the assistant
never invents a commitment such as "好的，明天见" on the user's behalf.
"""
from __future__ import annotations

import re

DECISION_WORDS = (
    "要不要", "去不去", "来不来", "行不行", "好不好", "可以吗", "方便吗",
    "有时间吗", "有空吗", "几点", "哪里", "哪儿", "选哪", "哪个", "怎么办",
    "你决定", "你定", "安排", "来吗", "去吗", "一起", "出来", "见面",
    "吃饭", "看电影", "周末", "明天", "今晚", "下周", "聚会",
)
SPECIAL_WORDS = (
    "生病", "住院", "医院", "去世", "葬礼", "分手", "离婚", "吵架", "借钱",
    "转账", "急事", "救命", "报警", "自杀", "怀孕", "结婚", "辞职", "搬家",
)


def rule_mode(text: str) -> str:
    t = (text or "").strip()
    if not t:
        return "chat"
    if any(w in t for w in SPECIAL_WORDS):
        return "special"
    if re.search(r"(转账|转.*(?:钱|账|多少|百|千|万)|发.*红包|借.*钱|借.{0,8}(?:百|千|万|块|元)|帮我.*(?:买|付|转|带))", t):
        return "special"
    # A time/place/choice + an invitation/decision word is a decision.
    time_or_choice = any(w in t for w in ("明天", "今晚", "晚上", "今天", "周末", "下周", "几点", "哪里", "哪儿"))
    invite = any(w in t for w in (
        "出来", "一起吃饭", "一起看", "一起出去", "一起玩", "一起去",
        "见面", "看电影", "开黑", "打游戏", "上线", "来一局", "来吗",
        "陪", "去吗", "有空", "方便", "可以吗", "要不要", "去不去", "来不来",
    ))
    if time_or_choice and invite:
        return "decision"
    if any(w in t for w in ("要不要", "去不去", "来不来", "你决定", "你定", "选哪", "行不行")):
        return "decision"
    return "chat"


def decision_prompt(text: str, contact: str = "对方") -> str:
    t = text.strip().replace("\n", " ")
    if len(t) > 90:
        t = t[:90] + "…"
    return f"{contact}在问「{t}」，这件事需要你自己决定。先别急着答应或拒绝，确认时间、地点和你的安排。"
