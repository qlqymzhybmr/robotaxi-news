"""专题追踪召回：按 data/topics/*.json 的 recall 配置，抓当天窗口内与专题相关的候选新闻。

与主召回（python_rss_fetch.py）的区别：主召回按「公司名」和「自动驾驶关键词」找新闻，
专题追踪关注的是不含公司名、也不一定含「自动驾驶」的议题（如 BIS 出口管制对智驾芯片的影响），
这类新闻在主召回里会被 MEDIA_TOPIC_KEYWORDS 过滤掉。所以这里单独跑三路：

1. Google News：专题自带的中英文检索式（带窗口日期限定；被限流时自动改走 Bing News）
2. 专题自带的直接订阅源（如 Federal Register 的 BIS 文件 RSS）
3. 复扫 competitors.md「## 行业媒体 RSS」里的综合媒体源（不含 X 账号），
   用专题的 match_groups 重新判定——主召回丢掉的议题新闻在这里捞回来

所有候选都要过 match_groups：每组至少命中一个词（组与组之间是「且」）。
已在台账 seen 里的链接标 already_seen=true，方便 Claude 跳过。

用法：
    python scripts/fetch_topics.py --date 2026-12-10
    python scripts/fetch_topics.py --date 2026-12-10 --lookback-days 7   # 新建专题时回看
    python scripts/fetch_topics.py --topic bis-auto-chips
输出 data/tmp/raw_topics.json；命令行打印每个专题的候选数与错误。
"""
import argparse
import json
import socket
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from python_rss_fetch import (  # noqa: E402
    BROWSER_UA,
    GOOGLE_STATE,
    bing_real_link,
    news_search,
    CN_TZ,
    _http_failed,
    _make_search_url,
    _network_failed,
    _parse,
    _utc_timestamp,
    date_scope,
    is_twitter_rsshub_feed,
    normalize_url,
    parse_direct_feeds,
    rss_url,
    _domain_of,
)

TOPICS_DIR = Path("data/topics")


def load_topics(only: str | None = None) -> List[dict]:
    topics = []
    for p in sorted(TOPICS_DIR.glob("*.json")):
        t = json.loads(p.read_text(encoding="utf-8"))
        if not t.get("active") or not t.get("recall"):
            continue
        if only and t.get("id") != only:
            continue
        t["_path"] = str(p)
        topics.append(t)
    return topics


def matches(text: str, groups: List[List[str]]) -> List[str]:
    """每组至少命中一个词才算匹配；返回命中的词（用于人工核对为什么入选）。"""
    low = f" {text} ".lower()
    hit_words = []
    for group in groups:
        hit = [w for w in group if w.lower() in low]
        if not hit:
            return []
        hit_words.append(hit[0])
    return hit_words


def _entries_in_window(parsed, start: datetime, end: datetime):
    for entry in getattr(parsed, "entries", []):
        if not getattr(entry, "published_parsed", None):
            continue
        published = datetime.fromtimestamp(
            _utc_timestamp(entry.published_parsed), tz=timezone.utc
        ).astimezone(CN_TZ)
        if start <= published <= end:
            yield entry, published


def recall_google_news(topic: dict, start: datetime, end: datetime) -> Tuple[List[dict], List[str]]:
    items, errors = [], []
    cfg = topic["recall"]
    groups = cfg.get("match_groups", [])
    cap = cfg.get("max_per_query", 15)
    scope = date_scope(start, end)
    for lang, queries in cfg.get("google_news", {}).items():
        for q in queries:
            try:
                parsed, engine = news_search(q + scope, lang)
            except Exception as e:  # noqa: BLE001
                errors.append(f"[{lang}] {q}: parse_error {e}")
                continue
            if _http_failed(parsed):
                errors.append(f"[{lang}] {q}: http_{parsed.status}")
                continue
            net = _network_failed(parsed)
            if net:
                errors.append(f"[{lang}] {q}: network_error {net}")
                continue
            n = 0
            for entry, published in _entries_in_window(parsed, start, end):
                if n >= cap:
                    break
                title = getattr(entry, "title", "")
                summary = getattr(entry, "summary", "")
                hit = matches(f"{title} {summary}", groups)
                if groups and not hit:
                    continue
                source, source_href = "", ""
                if hasattr(entry, "source") and isinstance(entry.source, dict):
                    source = entry.source.get("title", "")
                    source_href = entry.source.get("href", "")
                link = normalize_url(getattr(entry, "link", ""), source_href=source_href)
                if engine == "bing":
                    link = bing_real_link(getattr(entry, "link", ""))
                    source = source or _domain_of(link)
                if "news.google.com" in link:
                    site = _domain_of(source_href) if lang == "en" else ""
                    link = _make_search_url(title, lang=lang, site=site, source_name=source)
                items.append({
                    "track": "google_news" if engine == "google" else "bing_news", "lang": lang, "query": q,
                    "title": title, "source": source, "url": link,
                    "published_at": published.isoformat(), "matched": hit,
                })
                n += 1
            time.sleep(0.05)
    return items, errors


def recall_feed(name: str, url: str, groups: List[List[str]], track: str,
                start: datetime, end: datetime) -> Tuple[List[dict], List[str]]:
    items, errors = [], []
    try:
        parsed = _parse(url, agent=BROWSER_UA)
    except Exception as e:  # noqa: BLE001
        return items, [f"{name}: parse_error {e}"]
    if _http_failed(parsed):
        return items, [f"{name}: http_{parsed.status}"]
    net = _network_failed(parsed)
    if net:
        return items, [f"{name}: network_error {net}"]
    for entry, published in _entries_in_window(parsed, start, end):
        title = getattr(entry, "title", "")
        summary = getattr(entry, "summary", "")
        hit = matches(f"{title} {summary}", groups)
        if groups and not hit:
            continue
        items.append({
            "track": track, "lang": "", "query": f"feed:{name}",
            "title": title, "source": name, "url": normalize_url(getattr(entry, "link", "")),
            "published_at": published.isoformat(), "matched": hit,
            "summary": summary[:400],
        })
    return items, errors


def main() -> None:
    socket.setdefaulttimeout(30)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="专题追踪召回")
    ap.add_argument("--date", default=datetime.now(CN_TZ).strftime("%Y-%m-%d"))
    ap.add_argument("--window-start-hour", type=int, default=9)
    ap.add_argument("--lookback-days", type=int, default=1,
                    help="窗口长度（天）。日常 1；新建专题或补跑时可放大")
    ap.add_argument("--topic", help="只跑指定 id 的专题")
    ap.add_argument("--competitors", default="competitors.md")
    ap.add_argument("--output", default="data/tmp/raw_topics.json")
    args = ap.parse_args()

    run_date = datetime.strptime(args.date, "%Y-%m-%d").replace(tzinfo=CN_TZ)
    end = run_date.replace(hour=args.window_start_hour, minute=0, second=0, microsecond=0)
    if datetime.now(CN_TZ) < end:
        end = datetime.now(CN_TZ)
    start = end - timedelta(days=args.lookback_days)

    topics = load_topics(args.topic)
    media_feeds = [f for f in parse_direct_feeds(Path(args.competitors))
                   if f.filtered and not is_twitter_rsshub_feed(f.url)]

    # 综合媒体源只抓一次，所有专题共用
    media_cache: Dict[str, object] = {}
    out: Dict[str, dict] = {}
    for t in topics:
        cfg = t["recall"]
        groups = cfg.get("match_groups", [])
        seen_urls = {s.get("url") for s in t.get("seen", [])}
        items, errors = recall_google_news(t, start, end)
        for f in cfg.get("feeds", []):
            got, err = recall_feed(f["name"], f["url"], f.get("match_groups", groups),
                                   "topic_feed", start, end)
            items += got
            errors += err
        if cfg.get("scan_media_feeds", True):
            for f in media_feeds:
                if f.url not in media_cache:
                    media_cache[f.url] = recall_feed(f.company, f.url, [], "media_rescan", start, end)
                got, err = media_cache[f.url]
                errors += err
                for it in got:
                    hit = matches(f"{it['title']} {it.get('summary', '')}", groups)
                    if hit:
                        items.append({**it, "matched": hit})

        # 去重：同链接或同标题只留一条
        uniq, keys = [], set()
        for it in sorted(items, key=lambda x: x["published_at"]):
            k1, k2 = it["url"], it["title"].strip().lower()
            if k1 in keys or k2 in keys:
                continue
            keys.update({k1, k2})
            it["already_seen"] = it["url"] in seen_urls
            uniq.append(it)
        out[t["id"]] = {
            "title": t.get("title"),
            "ledger": t["_path"],
            "items": uniq,
            "errors": errors,
        }
        new_n = sum(not i["already_seen"] for i in uniq)
        print(f"topic={t['id']} candidates={len(uniq)} new={new_n} errors={len(errors)}")
        for e in errors[:5]:
            print(f"  ⚠️ {e}")

    result = {
        "meta": {
            "generated_at": datetime.now(CN_TZ).isoformat(),
            "window_start": start.isoformat(),
            "window_end": end.isoformat(),
            "topics": [t["id"] for t in topics],
            "media_feeds_rescanned": len(media_cache),
            "google": {k: v for k, v in GOOGLE_STATE.items() if not k.startswith("_")},
        },
        "topics": out,
    }
    p = Path(args.output)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    g = GOOGLE_STATE
    print(f"google requests={g['requests']} throttled={g['throttled']} "
          f"bing_fallback={g['bing_fallback']} blocked={g['blocked']}")
    print(f"output={p}")


if __name__ == "__main__":
    main()
