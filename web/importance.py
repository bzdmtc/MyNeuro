"""Rule-based importance scoring for 'should the user personally see this?'.

This is an auxiliary tag, not the action label. It intentionally stays small:
  - high: explicit person-directed affection, relationship milestone, future
    "we" statement, vulnerability/trust.
  - normal: logistics, food, work, jokes, generic invitations.

The LLM may suggest high, but these rules are the floor/ceiling guard.
"""
from __future__ import annotations

import re

AFFECTION = (
    re.compile(r"(喜欢|爱|想|想见|在乎|依赖|吃醋|心动).{0,8}(你|妳)"),
    re.compile(r"(你|妳).{0,8}(喜欢|爱|想|在乎|重要)"),
    re.compile(r"(在一起|一直这样|一直走下去|不会离开你|站你这边)"),
)
MILESTONE = re.compile(r"(第一次|纪念日|表白|见家长|见父母|约定|承诺|牵手|拥抱|亲吻|情侣|恋爱)")
FUTURE = re.compile(r"(以后|未来|将来|一直).{0,8}(我们|和你|跟你|你)|(我们).{0,6}(以后|未来|将来)")
SHARED = re.compile(r"(想|要|希望|可以|能不能).{0,6}(和你|跟你|陪你|我们一起)")
VULNERABLE = re.compile(r"(只有你|只告诉你|只和你说|难过|害怕|不安|自卑|焦虑|想哭|压力大|撑不住)")
BOUNDARY = re.compile(r"(不许|不要).{0,8}(异性|别人|其他女生|其他男生|离开我)")
LOGISTICS = re.compile(r"(几点|哪里|哪儿|吃什么|吃了吗|在吗|睡了吗|作业|上课|开会|快递|地铁|公交)")
JOKE = re.compile(r"(哈哈|hhh|笑死|梗|表情包)")


def score(text: str) -> tuple[int, list[str]]:
    t = (text or "").strip()
    if not t:
        return 0, []
    points = 0
    why: list[str] = []
    if any(p.search(t) for p in AFFECTION):
        points += 3
        why.append("明确情感/关系表达")
    if MILESTONE.search(t):
        points += 2
        why.append("关系里程碑")
    if FUTURE.search(t):
        points += 3
        why.append("共同未来")
    if SHARED.search(t):
        points += 2
        why.append("共同经历/邀约")
    if VULNERABLE.search(t):
        points += 2
        why.append("脆弱/信任表达")
    if BOUNDARY.search(t):
        points += 2
        why.append("关系边界")
    if LOGISTICS.search(t):
        points -= 2
        why.append("纯事务")
    if JOKE.search(t):
        points -= 1
        why.append("玩笑")
    return points, why


def importance_of(text: str, action: str = "chat", llm_value: str = "") -> str:
    # A real risk message is always worth the user's attention.
    if action == "special":
        return "high"
    points, _ = score(text)
    # An LLM may suggest high, but a zero-score logistics message should not
    # become a memory just because the model is generous.
    if llm_value == "high" and points >= 2:
        return "high"
    return "high" if points >= 3 else "normal"


if __name__ == "__main__":
    import sys
    for sample in sys.argv[1:] or [
        "要不要去青城山",
        "想和你一起去青城山",
        "要不要去找小猫玩",
        "我今天跟你在一起很开心，希望一直这样",
        "我喜欢你",
        "我喜欢吃火锅",
        "明天几点",
        "我们以后养只猫吧",
    ]:
        p, why = score(sample)
        print(f"{importance_of(sample, 'chat'):6} score={p:2}  {sample}   {why}")
