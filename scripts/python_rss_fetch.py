import argparse
import json
import re
import socket
import sys
import time
import urllib.error
import urllib.parse
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List, Tuple
from urllib.request import Request, urlopen

import calendar

import feedparser


CN_TZ = timezone(timedelta(hours=8))


def _utc_timestamp(struct) -> float:
    """feedparser's *_parsed fields are UTC struct_time.

    time.mktime() reads them as local time, which on a UTC+8 machine shifts
    every entry 8 hours early and moves the 09:00→09:00 window. Garbage dates
    (year 1 / 9999) also raise; return 0 so the entry falls outside any window
    instead of aborting the whole run.
    """
    try:
        ts = calendar.timegm(struct)
        datetime.fromtimestamp(ts, tz=timezone.utc)
        return ts
    except (OverflowError, OSError, ValueError, TypeError):
        return 0.0


@dataclass
class Company:
    name: str
    is_focus: bool
    region: str  # overseas | china


@dataclass
class DirectFeed:
    company: str
    region: str
    is_focus: bool
    url: str
    # True for broad industry-media feeds, which must pass MEDIA_TOPIC_KEYWORDS.
    filtered: bool = False


# Feeds whose every entry is on-topic by construction (company newsrooms,
# company X accounts, AV subreddits). Kept unfiltered apart from Reddit's own
# keyword gate.
DIRECT_FEED_SECTIONS = {
    "## 直接订阅 RSS",
    "## X（Twitter）RSS 订阅（via 自部署 RSSHub）",
    "## 社区 / 媒体 RSS（Reddit 热帖）",
}

# Broad industry / business media. These carry mostly unrelated stories
# (财新最新, 第一财经头条, Electrek…), so every entry must pass a topic gate
# before it enters the pipeline — otherwise a few hundred off-topic items a day
# would drown the company signal.
FILTERED_FEED_SECTIONS = {
    "## 行业媒体 RSS",
}

# Topic gate for FILTERED_FEED_SECTIONS. Deliberately narrower than the
# competitors.md search keywords: short generic tokens there (L3, L4, OTA, 融资)
# match far too much free text to be safe as a standalone filter.
MEDIA_TOPIC_KEYWORDS = [
    # zh
    "自动驾驶", "无人驾驶", "智驾", "无人出租", "自动驾驶出租", "智能驾驶",
    "城市noa", "高阶智驾", "激光雷达", "无人车", "智能网联", "领航辅助",
    # NOTE: "端到端" is deliberately absent — since ~2025 it is used at least as
    # often for LLM architectures as for AV stacks, and it was the single
    # biggest false-positive source on 雷峰网/钛媒体. Any genuine 端到端智驾
    # story also carries 智驾 or 自动驾驶, so nothing real is lost.
    "车路云", "萝卜快跑", "小马智行", "文远知行", "元戎启行",
    "轻舟智航", "地平线", "禾赛", "速腾聚创",
    # en
    "autonomous driving", "autonomous vehicle", "self-driving", "driverless",
    "robotaxi", "waymo", "cybercab", "autopilot", "full self-driving",
    " fsd ", "adas", "lidar", "teleoperation", "safety driver",
    "zoox", "pony.ai", "weride", "nuro", "mobileye", "motional", "wayve",
    # 克罗地亚 / 斯洛文尼亚 / 波黑语的 robotaxi（2026-12-14 加）：Verne 在萨格勒布的
    # 事故报道标题写「Rimčev robotaksi」，不含 Verne 也不含英文 robotaxi，此前被全部过滤
    "robotaksi",
]

# Reddit blocks non-browser UAs; use a full Chrome UA to avoid 403
BROWSER_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/126.0.0.0 Safari/537.36"
)

# Reddit AV relevance: title must contain at least one of these keywords
REDDIT_AV_KEYWORDS = [
    "autonomous", "self-driving", "self driving", "robotaxi", "driverless",
    "waymo", "zoox", "cruise", "aurora", "wayve", "nuro", "mobileye", "motional",
    "tesla fsd", "full self-driving", "cybercab", "autopilot",
    "recall", "crash", "accident", "collision", "incident", "investigation",
    "regulation", "citation", "permit", "approval", "lawsuit", "fine",
    "trial", "expand", "launch", "deploy", "partnership", "milestone",
    "lidar", "adas", "level 4", "level4", "l4",
    "自动驾驶", "无人驾驶",
]


def is_reddit_feed(url: str) -> bool:
    return "reddit.com" in url


def is_reddit_relevant(title: str) -> bool:
    """Reddit posts: title must contain at least one AV keyword (stricter than is_relevant)."""
    t = title.lower()
    return any(k in t for k in REDDIT_AV_KEYWORDS)


def parse_direct_feeds(path: Path) -> List[DirectFeed]:
    """Parse all direct-feed sections from competitors.md.

    Two kinds of section are recognized: DIRECT_FEED_SECTIONS (on-topic by
    construction) and FILTERED_FEED_SECTIONS (broad media, topic-gated). The
    section a feed came from decides whether its entries get keyword-filtered.
    """
    text = path.read_text(encoding="utf-8")
    feeds: List[DirectFeed] = []
    in_section = False
    section_filtered = False
    for raw in text.splitlines():
        line = raw.strip()
        # Enter a recognized section
        if any(line.startswith(s) for s in DIRECT_FEED_SECTIONS):
            in_section, section_filtered = True, False
            continue
        if any(line.startswith(s) for s in FILTERED_FEED_SECTIONS):
            in_section, section_filtered = True, True
            continue
        # Leave section on any other ## heading (but keep scanning for more sections)
        if line.startswith("## "):
            in_section = False
            continue
        if in_section and line.startswith("-") and "|" in line:
            parts = [p.strip() for p in line.lstrip("-").split("|")]
            if len(parts) < 4:
                continue
            company, region, focus_raw, url = parts[0], parts[1], parts[2], parts[3]
            feeds.append(DirectFeed(
                company=company.strip(),
                region=region.strip(),
                is_focus="⭐" in focus_raw,
                url=url.strip(),
                filtered=section_filtered,
            ))
    return feeds


def is_media_topic_relevant(title: str, summary: str) -> bool:
    """Topic gate for broad industry-media feeds (FILTERED_FEED_SECTIONS)."""
    text = f" {title} {summary} ".lower()
    return any(k in text for k in MEDIA_TOPIC_KEYWORDS)


def is_twitter_rsshub_feed(url: str) -> bool:
    """Detect if this is a RSSHub Twitter/X feed URL."""
    return "/twitter/user/" in url


# X 源最新一条推文的时间（feed URL → UTC datetime），供健康检查判断"只返回旧推文"
X_FEED_NEWEST: Dict[str, datetime] = {}
X_STALE_DAYS = 30
# 自部署 RSSHub（2026-10-19 起从 Railway 迁到本机 Docker）
RSSHUB_BASE = "http://127.0.0.1:1200"


def check_twitter_auth(url: str) -> str | None:
    """
    Check if a RSSHub Twitter feed returns an auth error.
    Returns an error string if auth is expired/invalid, None if OK.
    """
    try:
        parsed = _parse(url)
    except Exception:
        return None  # network error, not auth error
    if _network_failed(parsed):
        return None  # still a network error after retries, not auth

    # RSSHub returns a bozo feed or specific error title when auth fails
    feed_obj = parsed.get("feed") if hasattr(parsed, "get") else getattr(parsed, "feed", {})
    feed_title = (feed_obj.get("title", "") if hasattr(feed_obj, "get") else getattr(feed_obj, "title", "")) or ""
    # Check for RSSHub error indicators in feed title or description
    error_indicators = [
        "not configured",
        "twitter api",
        "authentication",
        "unauthorized",
        "error",
    ]
    if any(ind in feed_title.lower() for ind in error_indicators):
        return f"TWITTER_AUTH_EXPIRED: {url} → feed title: {feed_title!r}"

    # feedparser sets bozo=True when feed is malformed (e.g. RSSHub error HTML/JSON)
    if getattr(parsed, "bozo", False) and not getattr(parsed, "entries", []):
        bozo_exc = str(getattr(parsed, "bozo_exception", ""))
        return f"TWITTER_AUTH_EXPIRED: {url} → parse failed ({bozo_exc})"

    return None


def fetch_direct_feed(
    feed: DirectFeed,
    window_start: datetime,
    window_end: datetime,
    raw_counts: Dict[str, int] | None = None,
) -> Tuple[List[dict], List[str]]:
    """Fetch a direct RSS feed (company blog/newsroom) and filter by time window.

    `raw_counts`, when given, records how many entries the feed returned before
    any window filtering. That is what separates "this source published nothing
    today" from "this source is broken" — both look like zero items otherwise,
    and a silently broken feed can go unnoticed for weeks.

    Keyed by URL, not company: several companies have both a newsroom feed and
    an X account (NVIDIA, Aurora, Tesla…), so keying by name silently collapsed
    them and could let a dead feed hide behind a healthy namesake.
    """
    errors: List[str] = []
    items: List[dict] = []
    is_reddit = is_reddit_feed(feed.url)
    req_headers = {"User-Agent": BROWSER_UA} if is_reddit else {}

    # Reddit rate-limits hard and a single 3s gap is not enough: in the
    # 2026-09-01 health check r/teslamotors returned 429 twice and only came
    # back on the third try ~40s in, and the 2026-09-01 production run lost two
    # of three subreddits the same way. Retry with backoff rather than dropping
    # the feed for the day. Non-Reddit feeds get one cheap retry too, which is
    # enough for the transient IncompleteRead / 503 seen on RSSHub routes.
    # 4 attempts for Reddit: r/teslamotors is high-traffic enough that it was
    # still throttled after 3 (~43s), and it carries Tesla incident reports.
    attempts = 4 if is_reddit else 2
    backoff = 20 if is_reddit else 5
    parsed = None
    for attempt in range(attempts):
        if is_reddit and attempt == 0:
            time.sleep(3)  # baseline spacing between subreddit requests
        elif attempt:
            time.sleep(backoff)
        try:
            parsed = _parse(feed.url, request_headers=req_headers)
        except Exception as e:
            if attempt == attempts - 1:
                errors.append(f"{feed.company} [direct] parse_error: {e}")
                return items, errors
            continue
        # Retry only on rate limiting or an empty parse; anything else is final.
        if parsed.get("status", 0) != 429 and getattr(parsed, "entries", []):
            break
    if parsed is None:
        errors.append(f"{feed.company} [direct] parse_error: no response")
        return items, errors
    net_err = _network_failed(parsed)
    if net_err:
        # Not a silent feed and not an auth failure: we never reached it.
        errors.append(f"{feed.company} [direct] network_error: {feed.url} → {net_err}")
        return items, errors

    if raw_counts is not None:
        raw_counts[feed.url] = len(getattr(parsed, "entries", []))

    # Reddit 403 detection: report explicitly rather than silently returning 0 items
    if is_reddit:
        http_status = parsed.get("status", 0)
        if http_status == 403:
            errors.append(
                f"⚠️ [REDDIT_403] {feed.company}: {feed.url} 返回 403，"
                f"Reddit 已屏蔽该请求（UA 或 IP 被封）"
            )
            return items, errors
        if http_status == 429:
            errors.append(
                f"⚠️ [REDDIT_429] {feed.company}: {feed.url} 返回 429，触发限速"
            )
            return items, errors

    # Twitter/X RSSHub auth expiry detection
    if is_twitter_rsshub_feed(feed.url):
        auth_err = check_twitter_auth(feed.url)
        if auth_err:
            errors.append(
                f"⚠️ [TWITTER_AUTH_EXPIRED] {feed.company}: RSSHub 返回异常，"
                f"请更新本地 RSSHub 的 TWITTER_AUTH_TOKEN。详情: {auth_err}"
            )
            return items, errors
        # 本地 RSSHub 在无/失效 token 时仍返回 200 + 一年前的旧推文（2026-10-19 实测），
        # 标题检测抓不到，只能看最新一条的时间。是否告警由 build_health_report 按比例判断。
        stamps = [_utc_timestamp(e.published_parsed)
                  for e in getattr(parsed, "entries", [])
                  if getattr(e, "published_parsed", None)]
        if stamps:
            X_FEED_NEWEST[feed.url] = datetime.fromtimestamp(max(stamps), tz=timezone.utc)
    # Safe accessor for feed metadata (handles both FeedParserDict and legacy _Feed objects)
    _feed_meta = parsed.get("feed", {}) if hasattr(parsed, "get") else getattr(parsed, "feed", {}) or {}
    _feed_title = _feed_meta.get("title", feed.company) if hasattr(_feed_meta, "get") else getattr(_feed_meta, "title", feed.company)

    for entry in getattr(parsed, "entries", []):
        if not getattr(entry, "published_parsed", None):
            continue
        published = datetime.fromtimestamp(
            _utc_timestamp(entry.published_parsed), tz=timezone.utc
        ).astimezone(CN_TZ)
        if not (window_start <= published <= window_end):
            continue

        title = getattr(entry, "title", "")
        summary = getattr(entry, "summary", "")

        # Reddit: title must contain AV keyword, skip pure social/discussion posts
        if is_reddit and not is_reddit_relevant(title):
            continue

        # Broad industry media: drop anything without an explicit AV signal.
        if feed.filtered and not is_media_topic_relevant(title, summary):
            continue

        link = normalize_url(getattr(entry, "link", ""))
        items.append({
            "company": feed.company,
            "company_key": clean_company_name(feed.company),
            "region": feed.region,
            "is_focus": feed.is_focus,
            "lang": "zh" if feed.region == "china" else "en",
            "title": title,
            "published_at": published.isoformat(),
            "source": _feed_title,
            "source_home": feed.url,
            "url": link,
            "summary": summary,
            "query": f"direct:{feed.url}",
        })

    return items, errors


def parse_competitors_md(path: Path) -> Tuple[List[Company], Dict[str, List[str]]]:
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()

    region = None
    in_keywords = False
    zh_keywords: List[str] = []
    en_keywords: List[str] = []
    companies: List[Company] = []

    for raw in lines:
        line = raw.strip()
        if not line:
            continue

        if line.startswith("## 搜索关键词"):
            in_keywords = True
            continue

        if line.startswith("## 国外组"):
            region = "overseas"
            in_keywords = False
            continue

        if line.startswith("## 国内组"):
            region = "china"
            in_keywords = False
            continue

        if in_keywords:
            if line.startswith("### 全局中文关键词"):
                current_kw = "zh"
                continue
            if line.startswith("### 全局英文关键词"):
                current_kw = "en"
                continue
            if line.startswith("###"):
                current_kw = None
                continue
            if line.startswith("-"):
                kw = line[1:].strip()
                if not kw:
                    continue
                if "current_kw" in locals() and current_kw == "zh":
                    zh_keywords.append(kw)
                elif "current_kw" in locals() and current_kw == "en":
                    en_keywords.append(kw)
            continue

        if line.startswith("-") and region in {"overseas", "china"}:
            item = line[1:].strip()
            if not item or item.startswith("--"):
                continue
            is_focus = item.startswith("⭐")
            if is_focus:
                item = item.replace("⭐", "", 1).strip()
            if item and item != "---":
                companies.append(Company(name=item, is_focus=is_focus, region=region))

    keywords = {
        "zh": zh_keywords,
        "en": en_keywords,
    }
    return companies, keywords


def build_query(company: str, keywords: List[str], compact: bool = False) -> str:
    if not keywords:
        return f'"{company}"'
    kw = keywords[:6] if compact else keywords[:10]
    joined = " OR ".join(kw)
    return f'"{company}" ({joined})'


def _network_failed(parsed) -> str | None:
    """Return the error text if feedparser never got an HTTP response.

    feedparser does not raise on network failure: it returns an empty, bozo
    result with the URLError attached. Through the local proxy the TLS
    handshake drops intermittently and surfaces as `[Errno 2] No such file or
    directory` (2026-10-07: 3 of 8 bare requests). Unhandled, that empty
    result was read as "auth expired" for X feeds and as a silent feed or an
    empty Google News query everywhere else.
    """
    exc = getattr(parsed, "bozo_exception", None)
    if (getattr(parsed, "status", None) is None
            and not getattr(parsed, "entries", [])
            and isinstance(exc, (urllib.error.URLError, OSError))):
        return str(exc)
    return None


def _parse(url: str, attempts: int = 3, **kwargs):
    """feedparser.parse with retry on network-level failure only."""
    parsed = None
    for i in range(attempts):
        parsed = feedparser.parse(url, **kwargs)
        if not _network_failed(parsed):
            return parsed
        if i < attempts - 1:
            time.sleep(3 * (i + 1))
    return parsed


# ── Google News 限流防护（2026-12-10）──────────────────────────────────────
# 一次 daily 两组共向 Google News 发 ~1,000 个请求、间隔仅 0.05s，11 月中起每天
# 十几到二十几个 429，2026-12-10 整个 IP 被打成 503「automated queries」拦截页。
# 现在：① 所有 Google 请求之间至少间隔 GOOGLE_MIN_INTERVAL；② 429/503 按
# GOOGLE_BACKOFF 退避重试；③ 连续 GOOGLE_BREAKER_AFTER 次仍被限流就熔断，本次运行
# 不再请求 Google（继续请求只会延长封禁）；④ Track A / 专题检索在 Google 失败或熔断
# 时改走 Bing News RSS（Track B 的 site: 查询 Bing 不支持，只能缺项）。
GOOGLE_MIN_INTERVAL = 1.5
# 2026-12-14 用户要求：Google 一拦就果断换 Bing，不再冷却等待。
# 503 =「automated queries」拦截页 → 立即熔断；429 只做一次短退避，连续 3 次仍限流也熔断。
GOOGLE_BACKOFF = (10,)
GOOGLE_BREAKER_AFTER = 3
GOOGLE_STATE = {"requests": 0, "throttled": 0, "consecutive": 0, "blocked": False, "cooldowns": 0,
                "bing_fallback": 0, "bing_failed": 0, "_last": 0.0}
_BING_CACHE: Dict[str, object] = {}


def _google_throttled(parsed) -> bool:
    return getattr(parsed, "status", None) in (429, 503)


def google_parse(url: str):
    """Google News RSS 请求：限速 + 退避 + 熔断。熔断后直接返回 status=503 的空结果。"""
    if GOOGLE_STATE["blocked"]:
        return feedparser.FeedParserDict(status=503, entries=[], google_blocked=True)
    parsed = None
    for attempt in range(len(GOOGLE_BACKOFF) + 1):
        wait = GOOGLE_MIN_INTERVAL - (time.time() - GOOGLE_STATE["_last"])
        if wait > 0:
            time.sleep(wait)
        GOOGLE_STATE["_last"] = time.time()
        GOOGLE_STATE["requests"] += 1
        parsed = _parse(url)
        if not _google_throttled(parsed):
            GOOGLE_STATE["consecutive"] = 0
            return parsed
        GOOGLE_STATE["throttled"] += 1
        # 503 是「automated queries」拦截页：IP 已被封，立即熔断，剩下的检索全部走 Bing
        if getattr(parsed, "status", None) == 503:
            GOOGLE_STATE["consecutive"] = GOOGLE_BREAKER_AFTER - 1
            break
        if attempt < len(GOOGLE_BACKOFF):
            time.sleep(GOOGLE_BACKOFF[attempt])
    GOOGLE_STATE["consecutive"] += 1
    if GOOGLE_STATE["consecutive"] >= GOOGLE_BREAKER_AFTER:
        GOOGLE_STATE["blocked"] = True
    return parsed


_SCOPE_RE = re.compile(r"\s*after:\S+|\s*before:\S+")


def bing_rss_url(query: str, lang: str) -> str:
    # 去掉 Google 专用的 after:/before:；Bing 按时间倒序（qft=sortbydate）。
    # zh 不加 mkt/setlang：带 zh-CN 参数会被 302 到首页（2026-12-10 实测）
    q = urllib.parse.quote(_SCOPE_RE.sub("", query).strip())
    extra = "&mkt=en-US&setlang=en" if lang == "en" else ""
    return f"https://www.bing.com/news/search?q={q}&format=rss&qft=sortbydate%3d%221%22{extra}"


def bing_parse(query: str, lang: str):
    url = bing_rss_url(query, lang)
    if url not in _BING_CACHE:  # scoped / unscoped 两个变体在 Bing 是同一个查询
        _BING_CACHE[url] = _parse(url, agent=BROWSER_UA)
        time.sleep(0.5)
    return _BING_CACHE[url]


def bing_real_link(link: str) -> str:
    """Bing RSS 的链接是 apiclick 跳转，url 参数里是媒体原文的真实永久链接。"""
    if "bing.com/news/apiclick" in link:
        q = urllib.parse.parse_qs(urllib.parse.urlparse(link).query)
        if q.get("url"):
            return q["url"][0]
    return link


def news_search(query: str, lang: str, allow_bing: bool = True):
    """先 Google News，被限流/熔断且 allow_bing 时改走 Bing。返回 (parsed, engine)。"""
    parsed = google_parse(rss_url(query, lang))
    if not _google_throttled(parsed) or not allow_bing:
        return parsed, "google"
    b = bing_parse(query, lang)
    if _http_failed(b) or _network_failed(b) or not getattr(b, "entries", None):
        GOOGLE_STATE["bing_failed"] += 1
        return parsed, "google"
    GOOGLE_STATE["bing_fallback"] += 1
    return b, "bing"


def _http_failed(feed) -> bool:
    """feedparser swallows HTTP errors: a 429/503 from Google comes back as an
    empty feed, indistinguishable from "no news". Surface it as an error so the
    health report counts it."""
    status = getattr(feed, "status", None)
    return status is not None and status >= 400


def date_scope(window_start: datetime, window_end: datetime) -> str:
    """Google News `after:/before:` suffix that brackets the fetch window.

    Without it a query returns the ~100 most relevant hits spread over months,
    so only a handful land in the 24h window (2026-10-05: "Zoox" 1 vs 4,
    "文远知行" 0 vs 4), and backfilled windows a few days old are almost empty.
    The operators take bare dates whose timezone Google does not document, so
    pad a day on each side in UTC; the exact 09:00→09:00 Beijing filter still
    runs on every entry.
    """
    after = (window_start.astimezone(timezone.utc) - timedelta(days=1)).date()
    before = (window_end.astimezone(timezone.utc) + timedelta(days=1)).date()
    return f" after:{after.isoformat()} before:{before.isoformat()}"


def rss_url(query: str, lang: str) -> str:
    cfg = {
        "zh": {"hl": "zh-CN", "gl": "CN", "ceid": "CN:zh-Hans"},
        "en": {"hl": "en-US", "gl": "US", "ceid": "US:en"},
        # 非英语本地媒体要用对应语言版 Google News，美国英文版基本检索不到
        # （2026-12-14 Verne 回测：克罗地亚语报道在 US:en 版全部 0 条）
        "hr": {"hl": "hr", "gl": "HR", "ceid": "HR:hr"},
    }[lang]
    q = urllib.parse.quote(query)
    return (
        f"https://news.google.com/rss/search?q={q}"
        f"&hl={cfg['hl']}&gl={cfg['gl']}&ceid={cfg['ceid']}"
    )


def clean_company_name(name: str) -> str:
    return re.split(r"\s*\(", name, maxsplit=1)[0].strip()


def extract_parenthetical(name: str) -> str:
    m = re.search(r"\((.*?)\)", name)
    return m.group(1).strip() if m else ""


def pick_query_name(company_name: str, lang: str) -> str:
    base = clean_company_name(company_name)
    paren = extract_parenthetical(company_name)

    base_has_zh = bool(re.search(r"[一-鿿]", base))
    paren_has_ascii = bool(re.search(r"[A-Za-z]", paren))

    if lang == "en":
        if base_has_zh and paren_has_ascii:
            # e.g. 小马智行 (Pony.ai) -> Pony.ai
            return re.split(r"[/,]", paren)[0].strip()
        return base

    # zh
    if base_has_zh:
        return base
    return base



def _domain_of(url: str) -> str:
    """Extract a bare domain from a URL ('https://www.foo.com/x' -> 'foo.com')."""
    if not url:
        return ""
    netloc = urllib.parse.urlparse(url).netloc
    return netloc[4:] if netloc.startswith("www.") else netloc


def _clean_title(title: str, source_name: str = "") -> str:
    """Strip the ' - Publisher' suffix Google News appends to every headline.

    Left in place it becomes free-text noise in the search query (e.g. the
    literal words 'San Francisco Chronicle'), which pushes the real article
    down or off the results page. Prefer an exact strip using the known
    source name; fall back to a conservative pattern.
    """
    t = title.strip()
    if source_name:
        suffix = f" - {source_name}"
        if t.endswith(suffix):
            return t[: -len(suffix)].strip()
    return re.sub(r"\s+-\s+[^-]{2,40}$", "", t).strip()


def _make_search_url(
    title: str, lang: str = "en", site: str = "", source_name: str = ""
) -> str:
    """
    Build a permanent, findable search URL for an article.

    Google News RSS article links (CBMi…/AU_yqL…) are opaque wrappers that
    expire within days and cannot be decoded back to the publisher URL, so we
    store a search instead. Four things make that search land on the *same*
    article every time it is clicked, months later:

      1. drop the ' - Publisher' suffix Google appends (it is query noise),
      2. quote the headline so it matches as an exact phrase rather than
         as loose keywords whose ranking drifts over time,
      3. scope to the publisher's domain when we know it, so syndicated
         copies and same-topic articles cannot outrank the original,
      4. search the *web* index, not news.google.com.

    (4) matters most for the archive. news.google.com/search queries the news
    index, which is recency-biased and ages stories out — a link that resolves
    the week it is written silently stops resolving a few months later, which
    is exactly how the daily archive rots. The web index keeps them.

    - Chinese articles (lang="zh"): use Baidu — far better coverage of
      Chinese outlets (汽车之家, 新浪汽车, 盖世汽车, 搜狐 etc.) than Google.
      No site: scope here: Chinese syndication is heavy and Baidu's coverage of
      UGC subdomains is patchy, so scoping often returns nothing at all, while
      an unscoped exact phrase reliably finds *a* copy of the same article.
    - English articles (lang="en"): Google web search, publisher-scoped.
    """
    headline = _clean_title(title, source_name)
    if len(headline) > 100:  # trim on a word boundary, never mid-word
        headline = headline[:100].rsplit(" ", 1)[0]
    query = f'"{headline}"'
    if site:
        query = f"{query} site:{site}"
    q = urllib.parse.quote(query)
    if lang == "zh":
        return f"https://www.baidu.com/s?wd={q}"
    return f"https://www.google.com/search?q={q}&hl=en"


def normalize_url(url: str, source_href: str = "") -> str:
    if not url:
        return source_href or url
    cleaned = re.sub(r"([?&](utm_[^=&]+|ved|ei|oc)=[^&]*)", "", url).rstrip("?&")
    return cleaned or (source_href or url)

def is_relevant(company_name: str, title: str, summary: str) -> bool:
    text = f"{title} {summary}".lower()
    base = clean_company_name(company_name)
    paren = extract_parenthetical(company_name)

    aliases = [base]
    if paren:
        aliases.extend([a.strip() for a in re.split(r"[/,]", paren) if a.strip()])

    alias_hit = False
    for a in aliases:
        if re.search(r"[A-Za-z]", a):
            if a.lower() in text:
                alias_hit = True
                break
        else:
            if a in (title + " " + summary):
                alias_hit = True
                break

    if not alias_hit:
        return False

    ad_kw = [
        "autonomous", "self-driving", "robotaxi", "driverless", "adas", "fsd", "noa", "lidar",
        "自动驾驶", "无人驾驶", "智驾", "robotaxi", "高阶智驾", "端到端", "激光雷达", "robotaksi",
    ]
    # 短英文词按整词匹配：子串匹配会让 "noa"（Noah）、"adas"、"fsd" 误中无关文章
    # （2026-12-14：「La Verne 高中篮球」因此被当成 Verne 自动驾驶新闻）
    short = {"adas", "fsd", "noa"}
    for k in ad_kw:
        if k in short:
            # 只看两侧是不是英文字母：中文紧挨着（「城市NOA」）也要算命中，\b 在中文旁不成立
            if re.search(rf"(?<![a-z]){k}(?![a-z])", text):
                return True
        elif k in text:
            return True
    return False


def fetch_company_news(
    company: Company,
    keywords: Dict[str, List[str]],
    window_start: datetime,
    window_end: datetime,
) -> Tuple[List[dict], List[str]]:
    errors: List[str] = []
    items: List[dict] = []

    langs = ["zh", "en"] if company.is_focus else (["zh"] if company.region == "china" else ["en"])
    max_per_lang = 10 if company.is_focus else 5

    company_key = clean_company_name(company.name)
    scope = date_scope(window_start, window_end)

    for lang in langs:
        query_name = pick_query_name(company.name, lang)
        base_queries = [
            build_query(query_name, keywords[lang], compact=False),
            build_query(query_name, keywords[lang], compact=True),
            f'"{query_name}"',
        ]
        # Date-scoped variants first so the per-language cap fills with
        # in-window hits; unscoped ones only top up what they missed.
        query_candidates = [q + scope for q in base_queries]
        # 不带日期的变体只给重点公司补漏：普通公司的不限时变体基本只返回窗口外旧闻，
        # 却占了 Track A 近一半的 Google 请求（2026-12-10 限流治理）
        if company.is_focus:
            query_candidates += base_queries

        collected_this_lang = 0
        seen_local = set()

        for query in query_candidates:
            if collected_this_lang >= max_per_lang:
                break

            try:
                feed, engine = news_search(query, lang)
            except Exception as e:
                errors.append(f"{company.name} [{lang}] parse_error: {e}")
                continue
            if _http_failed(feed):
                errors.append(f"{company.name} [{lang}] http_{feed.status}")
                continue
            net_err = _network_failed(feed)
            if net_err:
                errors.append(f"{company.name} [{lang}] network_error: {net_err}")
                continue

            for entry in getattr(feed, "entries", []):
                if collected_this_lang >= max_per_lang:
                    break

                if not getattr(entry, "published_parsed", None):
                    continue

                published = datetime.fromtimestamp(_utc_timestamp(entry.published_parsed), tz=timezone.utc).astimezone(CN_TZ)
                if not (window_start <= published <= window_end):
                    continue

                title = getattr(entry, "title", "")
                summary = getattr(entry, "summary", "")
                if not is_relevant(company.name, title, summary):
                    continue

                source = ""
                source_href = ""
                if hasattr(entry, "source") and isinstance(entry.source, dict):
                    source = entry.source.get("title", "")
                    source_href = entry.source.get("href", "")

                raw_link = normalize_url(getattr(entry, "link", ""), source_href=source_href)
                if engine == "bing":
                    raw_link = bing_real_link(getattr(entry, "link", ""))
                    source = source or _domain_of(raw_link)
                # Google News RSS article URLs (CBMi…) expire within days.
                # Replace with a permanent, publisher-scoped search URL.
                if "news.google.com" in raw_link:
                    # Baidu indexes Chinese UGC subdomains (k.sina.com.cn,
                    # chejiahao.autohome.com.cn) unevenly, so a site: filter there
                    # can yield zero results. Only scope the English/Google query.
                    # Separate name: reusing `scope` here overwrote the date
                    # scope, so a focus company's en pass lost after:/before:
                    # whenever its zh pass had a hit.
                    site = _domain_of(source_href) if lang == "en" else ""
                    link = _make_search_url(
                        title, lang=lang, site=site, source_name=source
                    )
                else:
                    link = raw_link
                local_key = (title, link)
                # Candidate queries overlap; a repeat must not eat the cap.
                if local_key in seen_local:
                    continue
                seen_local.add(local_key)

                items.append(
                    {
                        "company": company.name,
                        "company_key": company_key,
                        "region": company.region,
                        "is_focus": company.is_focus,
                        "lang": lang,
                        "title": getattr(entry, "title", ""),
                        "published_at": published.isoformat(),
                        "source": source,
                        "source_home": source_href,
                        "url": link,
                        "summary": getattr(entry, "summary", ""),
                        "query": query if engine == "google" else f"bing:{query}",
                    }
                )
                collected_this_lang += 1

            time.sleep(0.05)

    return items, errors


def dedupe_news(items: List[dict]) -> List[dict]:
    seen_keys = set()
    seen_urls: set = set()
    out = []
    for item in sorted(items, key=lambda x: x.get("published_at", ""), reverse=True):
        key = (item.get("company_key"), item.get("title", "").strip().lower(), item.get("url", ""))
        url = item.get("url", "")
        if key in seen_keys:
            continue
        # Also dedup by raw URL so Track-A and Track-B duplicates collapse
        if url and url in seen_urls:
            continue
        seen_keys.add(key)
        if url:
            seen_urls.add(url)
        out.append(item)
    return out


# ── Track B: local-media site-specific queries ─────────────────────────────────

def load_local_media(path: Path) -> dict:
    """Load company→sites mapping from data/local_media.json."""
    if not path.exists():
        return {}
    raw = json.loads(path.read_text(encoding="utf-8"))
    # Strip the _comment key if present
    return {k: v for k, v in raw.items() if not k.startswith("_")}


def is_relevant_local_media(company_name: str, title: str) -> bool:
    """Relevance check for local-media (Track B) articles.

    Two accept paths:

    1. The company name or an alias appears in the headline. This is the common
       case for US outlets, where the vendor is the story ("Waymo car floods
       road"). No AV keyword is required — local TV headlines often use plain
       language that lacks technical jargon.

    2. The headline is clearly about AV but does not name the vendor. The
       `"Company" site:outlet.com` query already guarantees the company appears
       in the body, so such a headline is not off-topic — it simply names the
       service, the operator or the city instead of the technology supplier.
       This is the norm outside the US: Gulf, Asian and European outlets write
       "Driverless robotaxis now available in Abu Dhabi" or "RoboTaxi test ride
       at Autonomous e-Mobility Forum 2026", naming Karwa or the emirate rather
       than WeRide or Pony.ai. Requiring the vendor name in the headline dropped
       essentially all overseas coverage of the Chinese operators, and also lost
       US regulation stories headlined by the city ("Minneapolis may require
       driverless vehicles to have someone in the driver's seat").

    Path 2 still rejects the section and tag pages that a site: query returns
    ("Business - Qatar", "tag - Gulf Times") and unrelated same-site articles,
    because those carry no AV keyword.
    """
    base = clean_company_name(company_name)
    paren = extract_parenthetical(company_name)
    aliases = [base]
    if paren:
        aliases.extend([a.strip() for a in re.split(r"[/,]", paren) if a.strip()])
    title_lower = title.lower()
    for alias in aliases:
        if re.search(r"[A-Za-z]", alias):
            if alias.lower() in title_lower:
                return True
        else:
            if alias in title:
                return True
    # Path 2: vendor absent from the headline, but the headline is about AV.
    return is_media_topic_relevant(title, "")


def _bing_city_fallback(company_name, query_name, company_key, sites, window_start, window_end, seen_titles):
    out, cities = [], []
    for si in sites:
        c = re.sub(r"\s+[A-Z]{2}$", "", si.get("city", "")).strip()
        if c and not si.get("bing") and c not in cities:
            cities.append(c)
    for city in cities:
        q = f'"{query_name}" {city}'
        b = bing_parse(q, "en")
        if _http_failed(b) or _network_failed(b):
            continue
        GOOGLE_STATE["bing_fallback"] += 1
        for entry in getattr(b, "entries", []):
            if not getattr(entry, "published_parsed", None):
                continue
            published = datetime.fromtimestamp(
                _utc_timestamp(entry.published_parsed), tz=timezone.utc).astimezone(CN_TZ)
            if not (window_start <= published <= window_end):
                continue
            title = getattr(entry, "title", "")
            # 不限站点的检索噪音更大：标题必须出现公司名（如「Detroit Lions on X」会被正文里的 Waymo 带进来）
            if ("bing", title) in seen_titles or query_name.lower() not in title.lower():
                continue
            seen_titles.add(("bing", title))
            link = bing_real_link(getattr(entry, "link", ""))
            out.append({
                "company": company_name, "company_key": company_key, "region": "overseas",
                "is_focus": True, "lang": "en", "title": title,
                "published_at": published.isoformat(), "source": _domain_of(link),
                "source_home": "https://" + _domain_of(link), "url": link,
                "summary": getattr(entry, "summary", ""), "query": f"bing_fallback:{q}", "city": city,
            })
    return out


def fetch_local_media_news(
    company_name: str,
    sites: List[dict],
    window_start: datetime,
    window_end: datetime,
) -> tuple[List[dict], List[str]]:
    """Track B: query each local outlet via Google News site: operator.

    Query format: "<CompanyName>" site:outlet.com
    No AV keywords added—the site: scope already narrows to a trusted source,
    and is_relevant_local_media() does a title-level check on the result.
    """
    errors: List[str] = []
    items: List[dict] = []
    company_key = clean_company_name(company_name)
    # Use English query name (handles cases like 小马智行 (Pony.ai) → Pony.ai)
    query_name = pick_query_name(company_name, "en")
    scope = date_scope(window_start, window_end)
    seen_titles = set()

    for site_info in sites:
        # Bing 关键词条目（{"bing": "检索式"}）：Google News 不收录、也没有本地语言版的
        # 市场（如克罗地亚）改走 Bing News。Bing 按时间倒序、返回原文真实链接（2026-12-14）
        if site_info.get("bing"):
            q = site_info["bing"]
            b = bing_parse(q, site_info.get("lang", "xx"))
            if _http_failed(b) or _network_failed(b):
                errors.append(f"{company_name} [bing:{q}] http_{getattr(b, 'status', '?')}")
                continue
            for entry in getattr(b, "entries", []):
                if not getattr(entry, "published_parsed", None):
                    continue
                published = datetime.fromtimestamp(
                    _utc_timestamp(entry.published_parsed), tz=timezone.utc).astimezone(CN_TZ)
                if not (window_start <= published <= window_end):
                    continue
                title = getattr(entry, "title", "")
                link = bing_real_link(getattr(entry, "link", ""))
                if ("bing", title) in seen_titles or not is_relevant_local_media(company_name, title):
                    continue
                seen_titles.add(("bing", title))
                items.append({
                    "company": company_name, "company_key": company_key, "region": "overseas",
                    "is_focus": True, "lang": site_info.get("lang", "en"), "title": title,
                    "published_at": published.isoformat(), "source": _domain_of(link),
                    "source_home": "https://" + _domain_of(link), "url": link,
                    "summary": getattr(entry, "summary", ""), "query": f"bing:{q}",
                    "city": site_info.get("city", ""),
                })
            continue
        if GOOGLE_STATE["blocked"]:
            # Google 熔断后 site: 查询无法进行（Bing News 不支持 site:），改成每个城市一条
            # Bing「"公司" 城市」检索（2026-12-14 用户要求：被封就果断换 Bing）
            items.extend(_bing_city_fallback(company_name, query_name, company_key, sites,
                                             window_start, window_end, seen_titles))
            break
        site = site_info["site"]
        site_name = site_info.get("name", site)
        city = site_info.get("city", "")

        query = f'"{query_name}" site:{site}'
        entries = []
        # 只跑带日期的变体：不限时变体每站都要多一个请求，命中的几乎都是窗口外旧闻
        # （Track B 391 个站点 × 2 曾是 Google 请求的最大头，2026-12-10 限流治理）
        for q in (query + scope,):
            try:
                feed = google_parse(rss_url(q, site_info.get("lang", "en")))
            except Exception as exc:
                errors.append(f"{company_name} [local:{site}] parse_error: {exc}")
                continue
            if _http_failed(feed):
                errors.append(f"{company_name} [local:{site}] http_{feed.status}")
                continue
            net_err = _network_failed(feed)
            if net_err:
                errors.append(f"{company_name} [local:{site}] network_error: {net_err}")
                continue
            entries.extend(getattr(feed, "entries", []))

        for entry in entries:
            if not getattr(entry, "published_parsed", None):
                continue
            published = datetime.fromtimestamp(
                _utc_timestamp(entry.published_parsed), tz=timezone.utc
            ).astimezone(CN_TZ)
            if not (window_start <= published <= window_end):
                continue

            title = getattr(entry, "title", "")
            if (site, title) in seen_titles:
                continue
            seen_titles.add((site, title))
            if not is_relevant_local_media(company_name, title):
                continue

            raw_link = normalize_url(getattr(entry, "link", ""))
            # Replace expiring Google News RSS URLs with a permanent site-scoped search URL.
            if "news.google.com" in raw_link:
                link = _make_search_url(
                    title, lang="en", site=site, source_name=site_name
                )
            else:
                link = raw_link
            items.append({
                "company": company_name,
                "company_key": company_key,
                "region": "overseas",
                "is_focus": True,
                "lang": "en",
                "title": title,
                "published_at": published.isoformat(),
                "source": site_name,
                "source_home": f"https://{site}",
                "url": link,
                "summary": getattr(entry, "summary", ""),
                "query": f"local_media:{site}",
                "city": city,
            })

        time.sleep(0.05)

    return items, errors


# 需要主动告知用户、且用户自己才能修的故障。key 是错误串里的标记，
# value 是 (级别, 人话说明, 用户要做什么)。
ALERT_RULES = [
    ("TWITTER_AUTH_EXPIRED", "critical",
     "X(Twitter) 抓取凭证已失效，所有 X 源当前抓不到任何内容",
     "在本机终端运行 scripts/set_twitter_token.sh，粘贴新的 auth_token（输入不回显，会自动重启 RSSHub）。"
     "取值：浏览器 DevTools → Application → Cookies → x.com → 复制 auth_token 的 Value"),
    ("TWITTER_STALE", "critical",
     "多数 X 源只返回 30 天前的旧推文，本地 RSSHub 的 X 凭证大概率已失效或未配置（RSSHub 此时仍返回 200，不会报错）",
     "在本机终端运行 scripts/set_twitter_token.sh，粘贴新的 auth_token（输入不回显，会自动重启 RSSHub）。"
     "取值：浏览器 DevTools → Application → Cookies → x.com → 复制 auth_token 的 Value"),
    ("RSSHUB_DOWN", "critical",
     "本地 RSSHub（127.0.0.1:1200）连不上，所有 X 源和国内媒体源都没抓到",
     "运行 docker start rsshub；仍不行看 docker logs rsshub"),
    ("REDDIT_403", "critical",
     "Reddit 拒绝了请求（UA 或 IP 被封），非限速问题，重试无用",
     "需要更换出口 IP，或改用其他 UA / 接入 Reddit 官方 API"),
    ("network_error", "warning",
     "网络层请求失败（如经本地代理的 TLS 握手中断），重试 3 次后仍未取到",
     "多为瞬时问题；同一天大量出现时先检查本地代理（127.0.0.1:7890），不是凭证或源本身的问题"),
    ("GOOGLE_RATE_LIMITED", "warning",
     "Google News 限流或封禁（429/503），已切换 Bing News：公司检索直接改走 Bing，本地媒体改为「公司 + 城市」的 Bing 检索（不再按站点）",
     "通常数小时到一天内自愈，无需操作；若熔断连续多天出现，考虑进一步减少 Track B 站点或给抓取加出口代理"),
    ("REDDIT_429", "warning",
     "Reddit 限速，已按退避重试仍未取到",
     "通常次日自愈；若连续多天出现，考虑拉长重试间隔或减少订阅的 subreddit 数量"),
]


def build_health_report(errors: List[str], raw_counts: Dict[str, int],
                        feeds: List[DirectFeed]) -> dict:
    """把零散的错误串归类成分级告警，供 daily-fetch 的 Phase 6 直接播报。

    分三类：
      alerts       —— 需要用户动手修的（凭证过期、被封禁）
      silent_feeds —— 请求成功但一条都没返回的源，多半是上游改版或路由失效
      missing      —— 压根没跑到的源

    raw_counts 按 URL 索引（同名公司可能有多个源），播报时再翻译回公司名。
    """
    label = {f.url: f.company for f in feeds}
    errors = list(errors)

    # 合成两类只有汇总后才看得出的故障：X 源整体只给旧推文；本地 RSSHub 整体连不上
    cutoff = datetime.now(timezone.utc) - timedelta(days=X_STALE_DAYS)
    stale = [u for u, t in X_FEED_NEWEST.items() if t < cutoff]
    if stale and len(stale) >= max(3, len(X_FEED_NEWEST) // 4):
        errors += [f"⚠️ [TWITTER_STALE] {label.get(u, u)}: 最新推文 {X_FEED_NEWEST[u]:%Y-%m-%d}"
                   for u in stale]
    if GOOGLE_STATE["throttled"]:
        errors.append(
            f"⚠️ [GOOGLE_RATE_LIMITED] Google News: {GOOGLE_STATE['requests']} 次请求中 "
            f"{GOOGLE_STATE['throttled']} 次被限流，改走 Bing {GOOGLE_STATE['bing_fallback']} 次"
            + ("，已熔断：之后的公司检索和本地媒体全部改走 Bing（本地媒体按「公司 + 城市」检索）" if GOOGLE_STATE["blocked"] else ""))
    down = [e for e in errors if "network_error" in e and RSSHUB_BASE in e]
    if len(down) >= 3:
        errors.append(f"⚠️ [RSSHUB_DOWN] {RSSHUB_BASE}: {len(down)} 个源网络层失败")

    def name_of(url: str) -> str:
        # 同名源并存时带上路由尾巴，否则两条告警看起来一模一样
        base = label.get(url, url)
        same = [u for u in label if label[u] == base]
        return base if len(same) < 2 else f"{base}({url.rstrip('/').rsplit('/', 1)[-1]})"
    alerts = []
    for marker, level, what, action in ALERT_RULES:
        hits = [e for e in errors if marker in e]
        if hits:
            alerts.append({
                "level": level,
                "type": marker,
                "count": len(hits),
                "what": what,
                "action": action,
                "sources": [h.split(":")[0].split("]")[-1].strip() for h in hits][:8],
            })

    other = [e for e in errors
             if not any(marker in e for marker, *_ in ALERT_RULES)]
    if other:
        alerts.append({
            "level": "warning", "type": "OTHER_FETCH_ERROR", "count": len(other),
            "what": "其他抓取错误（网络超时 / 解析失败等）",
            "action": "多为瞬时问题，若同一源连续多天出现再排查",
            "sources": other[:8],
        })

    silent = sorted(name_of(url) for url, n in raw_counts.items() if n == 0)
    # Feeds that failed at the network layer are already reported as errors.
    unreached = {u for u in label if any(u in e for e in errors)}
    missing = sorted(name_of(u) for u in set(label) - set(raw_counts) - unreached)
    return {
        "ok": not alerts and not silent and not missing,
        "alerts": alerts,
        "silent_feeds": silent,
        "missing_feeds": missing,
        "checked_feeds": len(raw_counts),
    }


def main() -> None:
    # feedparser opens URLs with no timeout, so one connection the proxy drops
    # without a reply blocks the run forever (2026-10-11: both groups sat on
    # their first request for 40 min). A stalled read now raises, and _parse
    # retries it like any other network failure.
    socket.setdefaulttimeout(30)
    # Windows GBK 控制台打印 ⚠/❌ 会抛 UnicodeEncodeError 并以退出码 1 结束，
    # 2026-09-13 两次国外组抓取都在打印健康告警时崩溃（JSON 已写入但任务显示失败）。
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Robotaxi Python RSS fetcher")
    parser.add_argument("--competitors", default="competitors.md")
    parser.add_argument("--group", choices=["all", "overseas", "china"], default="all")
    parser.add_argument("--date", default=datetime.now(CN_TZ).strftime("%Y-%m-%d"))
    parser.add_argument("--window-start-hour", type=int, default=9)
    parser.add_argument("--output", default="data/tmp/raw_news.json")
    parser.add_argument("--local-media", default="data/local_media.json",
                        help="Path to local_media.json config (Track B)")
    args = parser.parse_args()

    run_date = datetime.strptime(args.date, "%Y-%m-%d").replace(tzinfo=CN_TZ)
    window_end = run_date.replace(hour=args.window_start_hour, minute=0, second=0, microsecond=0)
    if datetime.now(CN_TZ) < window_end:
        window_end = datetime.now(CN_TZ)
    window_start = window_end - timedelta(hours=24)

    competitors_path = Path(args.competitors)
    companies, keywords = parse_competitors_md(competitors_path)
    direct_feeds = parse_direct_feeds(competitors_path)

    if args.group != "all":
        companies = [c for c in companies if c.region == args.group]
        direct_feeds = [f for f in direct_feeds if f.region == args.group]

    all_items: List[dict] = []
    all_errors: List[str] = []

    # ── Track A: Google News general RSS (existing logic) ──────────────────────
    for company in companies:
        items, errors = fetch_company_news(company, keywords, window_start, window_end)
        all_items.extend(items)
        all_errors.extend(errors)

    raw_counts: Dict[str, int] = {}
    for feed in direct_feeds:
        items, errors = fetch_direct_feed(feed, window_start, window_end, raw_counts)
        all_items.extend(items)
        all_errors.extend(errors)

    # ── Track B: local-media site-specific queries (overseas only) ─────────────
    local_media_items_total = 0
    if args.group in ("all", "overseas"):
        local_media = load_local_media(Path(args.local_media))
        for company_name, sites in local_media.items():
            items, errors = fetch_local_media_news(
                company_name, sites, window_start, window_end
            )
            all_items.extend(items)
            all_errors.extend(errors)
            local_media_items_total += len(items)

    deduped = dedupe_news(all_items)
    health = build_health_report(all_errors, raw_counts, direct_feeds)

    result = {
        "health": health,
        "meta": {
            "generated_at": datetime.now(CN_TZ).isoformat(),
            "window_start": window_start.isoformat(),
            "window_end": window_end.isoformat(),
            "group": args.group,
            "companies_total": len(companies),
            "local_media_raw_total": local_media_items_total,
            "raw_items_total": len(all_items),
            "deduped_items_total": len(deduped),
            "errors_total": len(all_errors),
            "google": {k: v for k, v in GOOGLE_STATE.items() if not k.startswith("_")},
        },
        "keywords": keywords,
        "items": deduped,
        "errors": all_errors,
    }

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    print(
        f"done group={args.group} companies={len(companies)} "
        f"track_a_and_feeds_raw={len(all_items) - local_media_items_total} "
        f"track_b_raw={local_media_items_total} "
        f"deduped={len(deduped)} errors={len(all_errors)} output={output_path}"
    )
    g = GOOGLE_STATE
    print(f"google requests={g['requests']} throttled={g['throttled']} "
          f"bing_fallback={g['bing_fallback']} blocked={g['blocked']}")

    # 健康状况直接打在命令行，不要只埋在 JSON 里——凭证过期这类问题
    # 如果只是静默地少抓几条，可能几周都没人发现。
    if health["ok"]:
        print(f"health=OK ({health['checked_feeds']} 个直接订阅源全部正常)")
    else:
        print(f"health=NEEDS_ATTENTION")
        for a in health["alerts"]:
            tag = "🚨" if a["level"] == "critical" else "⚠️"
            print(f"  {tag} [{a['type']}] {a['what']}（{a['count']} 处）")
            print(f"     → {a['action']}")
        if health["silent_feeds"]:
            print(f"  ⚠️ 以下源请求成功但返回 0 条，疑似失效："
                  f"{', '.join(health['silent_feeds'])}")
        if health["missing_feeds"]:
            print(f"  ⚠️ 以下源未执行到：{', '.join(health['missing_feeds'])}")


if __name__ == "__main__":
    main()
