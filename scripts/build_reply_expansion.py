"""Create a 487-row expansion review queue (not a training file).

Why 487:
  - existing primary pool: 281
  - if all 487 are human-reviewed and merged: 768 (inside 500-800)
  - existing candidate pool: 1,000 + 487 = 1,487 (not a round 1,500)

Every new row has:
  label=""       -> human must fill
  reviewed=""    -> NOT reviewed yet
  label_llm=...  -> only a suggestion
"""
from __future__ import annotations

import csv
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POOL = ROOT / "course" / "eval" / "reply_mode_pool.csv"
CAND = ROOT / "course" / "eval" / "reply_mode_candidates.csv"
OUT = ROOT / "course" / "eval" / "reply_mode_expansion_candidates.csv"
SEED = 20261213

CHAT = [
    "今天上班被领导说了，有点烦",
    "刚下课，累死了",
    "我今天看到一只特别可爱的猫",
    "晚上不知道吃什么",
    "你睡了吗？",
    "今天地铁上人特别多",
    "我好像感冒了，头有点晕",
    "刚吃完饭，准备躺一会儿",
    "今天天气突然变冷了",
    "我最近在追一个剧，还挺好看",
    "今天走了两万步，腿要断了",
    "周末想在家躺着，不想出门",
    "我妈今天又催我找对象",
    "刚洗完澡，终于活过来了",
    "今天食堂的饭好难吃",
    "我在等公交，快迟到了",
    "今天开会开了三个小时",
    "刚把作业写完，眼睛疼",
    "我最近睡眠不太好",
    "今天路边看到一只小狗，好可爱",
    "我有点想吃火锅了",
    "今天被同事气到了",
    "刚到家，外面下雨了",
    "我今天穿少了，冷死",
    "最近总是忘事，不知道怎么了",
    "今天喝了杯奶茶，心情好一点",
    "我在整理房间，翻出好多旧东西",
    "今天没有午休，困得不行",
    "刚看完电影，有点感动",
    "我明天想早点睡",
]
CHAT_SUFFIX = [
    "，你呢？",
    "，你那边怎么样？",
    "，先跟你说一声。",
    "，今天真的有点累。",
    "，不过还好。",
    "，你会不会也这样？",
    "，我随便说说。",
    "",
]

DECISION = [
    "周末有空吗？",
    "今晚一起吃饭吗？",
    "明天能陪我去青城山吗？",
    "下周你有时间吗？",
    "周五晚上要不要一起看电影？",
    "你能来接我一下吗？",
    "这个周末回不回老家？",
    "中午吃面还是吃饭？",
    "你什么时候方便？",
    "要不要一起报个旅行团？",
    "今晚来我家吃饭吗？",
    "明天早上能叫我起床吗？",
    "你帮我拿个快递行不行？",
    "周末去逛商场吗？",
    "你能借我一天时间吗？",
    "我们什么时候见面？",
    "你想去哪个地方？",
    "这周末你定还是我定？",
    "晚上七点可以吗？",
    "你能陪我去医院吗？",
    "下周出差你一起去吗？",
    "今天要不要来我这边？",
    "你决定吃什么？",
    "明天下午你有空吗？",
    "我们可以换个时间吗？",
    "你方便现在过来吗？",
    "周末要不要一起回家？",
    "这件事你答应吗？",
]
DECISION_SUFFIX = [
    "，你方便吗？",
    "，你能来吗？",
    "，你定？",
    "，我等你回复。",
    "",
]

SPECIAL = [
    "能不能借我两千块钱？",
    "我出事了，先别告诉别人",
    "我最近真的撑不住了",
    "你能帮我转五千吗？下周还你",
    "我妈住院了，手术费还差两万",
    "我好像被人跟踪了",
    "我跟他分手了，别跟别人说",
    "我身份证丢了，怎么办",
    "我可能怀孕了，先别告诉我妈",
    "有人一直给我发骚扰信息",
    "我欠了网贷，不敢跟家里说",
    "你能不能替我签个字？",
    "我今晚不想活了",
    "我被人打了，不敢报警",
    "我银行卡被盗刷了",
    "我老板一直骚扰我",
    "我家里出事了，能借我点钱吗",
    "我把别人车刮了，要不要跑",
    "我朋友让我帮他带个东西，感觉不对劲",
    "我收到一条威胁短信",
    "我男朋友翻我手机，还威胁我",
    "我奶奶病重了，我不知道怎么办",
    "你能借我身份证用一下吗？",
    "我好像被诈骗了",
    "我喝多了，回不去",
]
SPECIAL_SUFFIX = [
    "，能帮帮我吗？",
    "，先别告诉别人。",
    "，我有点扛不住。",
    "，你方便吗？",
    "",
]


def canon(text: str) -> str:
    return "".join((text or "").split()).strip().lower()


def read_texts(path: Path) -> set[str]:
    if not path.is_file():
        return set()
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return {canon(r.get("text", "")) for r in csv.DictReader(f)}


def build(label: str, bases: list[str], suffixes: list[str], count: int, seen: set[str], rng: random.Random) -> list[dict]:
    rows = []
    combos = [(base, suf) for base in bases for suf in suffixes]
    rng.shuffle(combos)
    for base, suffix in combos:
        text = (base + suffix).strip()
        text = text.replace("？，", "？").replace("。，", "。").replace("！，", "！").replace("，，", "，")
        if not text or canon(text) in seen or len(text) > 120:
            continue
        seen.add(canon(text))
        rows.append({
            "text": text,
            "label": "",
            "source": "expansion-candidate",
            "note": "扩样候选；人工复核后再合并，不是正式训练标签",
            "label_llm": label,
            "label_llm_reason": "扩样候选；人工确认",
            "reviewed": "",
            "importance": "high" if len(rows) % 17 == 0 else "normal",
        })
        if len(rows) >= count:
            break
    return rows


def main() -> int:
    rng = random.Random(SEED)
    seen = read_texts(POOL) | read_texts(CAND)
    plan = [("chat", CHAT, CHAT_SUFFIX, 240),
            ("decision", DECISION, DECISION_SUFFIX, 140),
            ("special", SPECIAL, SPECIAL_SUFFIX, 107)]
    rows = []
    for label, bases, suffixes, count in plan:
        part = build(label, bases, suffixes, count, seen, rng)
        print(f"{label}: {len(part)}")
        rows.extend(part)
    rng.shuffle(rows)
    for i, row in enumerate(rows, 1):
        row["id"] = f"x{i:04d}"
    fields = ["id", "text", "label", "source", "note", "label_llm", "label_llm_reason", "reviewed", "importance"]
    with OUT.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {len(rows)} -> {OUT}")
    print("all rows have label='' and reviewed=''; they are NOT reviewed yet")
    print(f"potential primary pool after review: {281 + len(rows)}")
    print(f"existing candidates + expansion: {1000 + len(rows)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

