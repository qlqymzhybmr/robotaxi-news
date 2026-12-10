"""把 data/topics/*.json 专题台账汇总成网页用的 docs/data/topics.json。

台账是工作底稿（含召回配置、去重记录），网页只需要「核心问题 + 当前判断 + 状态表 + 时间线 +
最近收录的报道」。每次 Phase 4 专题追踪更新台账后运行一次；台账没变化时输出不变，git 不会产生 diff。

    python scripts/build_topics_data.py
"""
import json
from pathlib import Path

TOPICS_DIR = Path("data/topics")
OUT = Path("docs/data/topics.json")
RECENT_SEEN = 30


def _date_key(s: str) -> str:
    # 时间线里有「2026 年初」「2026-12 初」这类模糊日期，只取数字部分排序
    digits = "".join(ch if ch.isdigit() else "-" for ch in s).strip("-")
    parts = [p for p in digits.split("-") if p][:3]
    while len(parts) < 3:
        parts.append("00")
    return "-".join(p.zfill(2) for p in parts)


def main() -> None:
    topics = []
    for p in sorted(TOPICS_DIR.glob("*.json")):
        t = json.loads(p.read_text(encoding="utf-8"))
        seen = sorted(t.get("seen", []), key=lambda s: s.get("published_at", ""), reverse=True)
        topics.append({
            "id": t["id"],
            "title": t["title"],
            "active": t.get("active", False),
            "kind": t.get("kind", "question"),
            "created": t.get("created"),
            "core_question": t.get("core_question"),
            "answer_options": t.get("answer_options", []),
            "signals": t.get("signals", {}),
            "assessment": t.get("assessment", {}),
            "watchlist_columns": t.get("watchlist_columns", []),
            "watchlist": t.get("watchlist", []),
            "timeline": sorted(t.get("timeline", []), key=lambda e: _date_key(e.get("date", "")), reverse=True),
            "recent": seen[:RECENT_SEEN],
        })
    topics.sort(key=lambda t: (not t["active"], t["id"]))
    # 每日精选按日报日期显示「专题追踪」提示：只收有进展的那天，没有进展不出现
    updates = []
    for p in sorted(TOPICS_DIR.glob("*.json")):
        t = json.loads(p.read_text(encoding="utf-8"))
        for u in t.get("updates", []):
            desc = t.get("signals", {}).get(u.get("signal"), "")
            updates.append({**u, "topic_id": t["id"], "topic_title": t["title"],
                            "signal_label": desc.split("：")[0] if desc else u.get("signal", "")})
    updates.sort(key=lambda u: (u["date"], u["topic_id"]), reverse=True)
    OUT.write_text(json.dumps({"topics": topics, "updates": updates}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {OUT} topics={len(topics)}")


if __name__ == "__main__":
    main()
