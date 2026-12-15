"""股价追踪（daily-fetch Phase 4b）：Uber / Lyft / 小马智行 / 文远知行 的二级市场表现。

三个子命令：
    python scripts/fetch_stocks.py fetch --date 2026-12-15   # 抓最近一个已收盘交易日，写 data/stocks/<date>.json
    python scripts/fetch_stocks.py period --date 2026-12-15  # 周一 / 1 号 / 16 号：生成周度、半月、月度回顾
    python scripts/fetch_stocks.py build                     # 汇总 data/stocks/*.json → docs/data/stocks.json（网页用）

fetch 只做计算和标记：哪只股票「波动大、需要归因」（规则见 data/stocks/watchlist.json 的 thresholds）。
归因由 Claude 查新闻后写回 <date>.json 的 attribution 字段，再跑一次 build。

数据源：Yahoo Finance chart 接口（免 key）。只取**已收盘**的交易日：日报 JST 10:30 跑时，
美股已收盘（ET 16:00 = JST 06:00），港股刚开盘（HKT 09:30），当天未收盘的港股 K 线要丢掉。
"""
import argparse
import json
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
DIR = ROOT / "data" / "stocks"
WATCHLIST = DIR / "watchlist.json"
OUT = ROOT / "docs" / "data" / "stocks.json"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
KEEP_DAYS_ON_WEB = 120


def chart(symbol: str) -> dict:
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(symbol)}?range=3mo&interval=1d"
    last = None
    for i in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)["chart"]["result"][0]
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(3 * (i + 1))
    raise RuntimeError(f"{symbol}: {last}")


def sessions(res: dict) -> list:
    """[(date, close, volume)]，只保留已收盘的交易日。"""
    meta = res["meta"]
    tz = ZoneInfo(meta.get("exchangeTimezoneName", "America/New_York"))
    q = res["indicators"]["quote"][0]
    rows = []
    for ts, c, v in zip(res.get("timestamp", []), q.get("close", []), q.get("volume", [])):
        if c is None:
            continue
        rows.append((datetime.fromtimestamp(ts, tz).date(), float(c), int(v or 0)))
    # 当天的 K 线在收盘前是盘中数据：交易时段还没结束就丢掉
    end = meta.get("currentTradingPeriod", {}).get("regular", {}).get("end")
    if rows and end and time.time() < end and rows[-1][0] == datetime.fromtimestamp(end, tz).date():
        rows.pop()
    # 收盘后几小时内，雅虎当天那根 K 线的 close 常为空，但 meta 已有收盘价
    # （2026-12-15：12-14 美股因此被误判为「休市」）。交易时段已结束就用 meta 补上
    rmt, rmp = meta.get("regularMarketTime"), meta.get("regularMarketPrice")
    if rmt and rmp and not (end and time.time() < end):
        rd = datetime.fromtimestamp(rmt, tz).date()
        if not rows or rd > rows[-1][0]:
            rows.append((rd, float(rmp), int(meta.get("regularMarketVolume") or 0)))
    # 同一天偶尔出现两根（盘后补的一根），保留最后一根
    dedup = {}
    for d, c, v in rows:
        dedup[d] = (d, c, v)
    return [dedup[d] for d in sorted(dedup)]


def pct(a: float, b: float) -> float:
    return round((a / b - 1) * 100, 2) if b else 0.0


def cmd_fetch(date: str) -> None:
    cfg = json.loads(WATCHLIST.read_text(encoding="utf-8"))
    th = cfg["thresholds"]
    index_cache = {}

    def index_change(sym: str, on):
        if sym not in index_cache:
            index_cache[sym] = sessions(chart(sym))
        rows = index_cache[sym]
        for i in range(1, len(rows)):
            if rows[i][0] == on:
                return pct(rows[i][1], rows[i - 1][1])
        return None

    # 周末 / 节假日日报会拿到和上一份日报相同的交易日：标为「休市」，不重复提醒归因
    prev_sessions = {}
    for p in sorted(DIR.glob("20*.json")):
        if p.stem < date:
            for r in json.loads(p.read_text(encoding="utf-8")).get("rows", []):
                prev_sessions[r["symbol"]] = r["session"]

    out_rows, errors = [], []
    for t in cfg["tickers"]:
        try:
            res = chart(t["symbol"])
            rows = sessions(res)
            if len(rows) < 6:
                raise RuntimeError("交易日数据不足")
            d, close, vol = rows[-1]
            prev = rows[-2][1]
            chg = pct(close, prev)
            chg5 = pct(close, rows[-6][1])
            vols = [r[2] for r in rows[-21:-1] if r[2]]
            vol_ratio = round(vol / (sum(vols) / len(vols)), 2) if vols and vol else None
            idx = index_change(t["index"], d)
            excess = round(chg - idx, 2) if idx is not None else None
            reasons = []
            if abs(chg) >= th["day_abs_pct"]:
                reasons.append(f"单日 {chg:+.2f}%")
            if excess is not None and abs(excess) >= th["excess_vs_index_pct"]:
                reasons.append(f"跑{'赢' if excess > 0 else '输'}大盘 {excess:+.2f} 个百分点")
            if abs(chg5) >= th["five_day_abs_pct"]:
                reasons.append(f"5 日 {chg5:+.2f}%")
            if vol_ratio and vol_ratio >= th["volume_ratio"]:
                reasons.append(f"成交量为 20 日均量 {vol_ratio} 倍")
            out_rows.append({
                "name": t["name"], "symbol": t["symbol"], "market": t["market"],
                "currency": res["meta"].get("currency"), "session": d.isoformat(),
                "close": round(close, 3), "prev_close": round(prev, 3), "change_pct": chg,
                "change_5d_pct": chg5, "volume_ratio": vol_ratio,
                "index": t["index_name"], "index_change_pct": idx, "excess_pct": excess,
                "new_session": prev_sessions.get(t["symbol"]) != d.isoformat(),
                "needs_attribution": bool(reasons) and prev_sessions.get(t["symbol"]) != d.isoformat(),
                "flags": reasons,
                "attribution": None,
            })
        except Exception as e:  # noqa: BLE001
            errors.append(f"{t['symbol']}: {e}")
        time.sleep(0.5)

    path = DIR / f"{date}.json"
    old = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    # 重跑时保留已经写好的归因
    kept = {r["symbol"]: r.get("attribution") for r in old.get("rows", []) if r.get("attribution")}
    for r in out_rows:
        if r["symbol"] in kept and r["session"] == next((o["session"] for o in old["rows"] if o["symbol"] == r["symbol"]), None):
            r["attribution"] = kept[r["symbol"]]
    data = {"date": date, "generated_at": datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds"),
            "rows": out_rows, "errors": errors}
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {path.relative_to(ROOT)}")
    for r in out_rows:
        mark = ("⚠️ 需归因：" + "；".join(r["flags"])) if r["needs_attribution"] else ("（休市，同上一份日报的交易日）" if not r["new_session"] else "")
        print(f"  {r['name']:<10} {r['symbol']:<8} {r['session']} {r['close']:>9} {r['currency']} "
              f"{r['change_pct']:+6.2f}%  5日 {r['change_5d_pct']:+6.2f}%  "
              f"{r['index']} {r['index_change_pct'] if r['index_change_pct'] is not None else '—':>6}%  {mark}")
    for e in errors:
        print(f"  ❌ {e}")


PERIOD_DIR = DIR / "periods"
PERIOD_LABEL = {"week": "周度回顾", "half": "半月回顾", "month": "月度回顾"}


def due_periods(date: str) -> list:
    """日报日期 → 当天要出的回顾 [(kind, start, end)]（含首尾的自然日区间）。
    周一：上周一至上周日；16 号：本月 1–15 日；1 号：上月 16 日–月底（半月）+ 上月整月。"""
    d = datetime.strptime(date, "%Y-%m-%d").date()
    out = []
    if d.weekday() == 0:
        out.append(("week", d - timedelta(days=7), d - timedelta(days=1)))
    if d.day == 16:
        out.append(("half", d.replace(day=1), d.replace(day=15)))
    if d.day == 1:
        last = d - timedelta(days=1)
        out.append(("half", last.replace(day=16), last))
        out.append(("month", last.replace(day=1), last))
    return out


def cmd_period(date: str) -> None:
    due = due_periods(date)
    if not due:
        print(f"{date} 不是周一 / 1 号 / 16 号，无需回顾")
        return
    cfg = json.loads(WATCHLIST.read_text(encoding="utf-8"))
    series = {}

    def ser(sym):
        if sym not in series:
            series[sym] = sessions(chart(sym))
        return series[sym]

    def ret(rows, start, end):
        inside = [r for r in rows if start <= r[0] <= end]
        before = [r for r in rows if r[0] < start]
        if not inside or not before:
            return None
        base = before[-1][1]
        daily = []
        prev = base
        for r in inside:
            daily.append((r[0].isoformat(), pct(r[1], prev)))
            prev = r[1]
        return {"first_session": inside[0][0].isoformat(), "last_session": inside[-1][0].isoformat(),
                "sessions": len(inside), "base_close": round(base, 3), "end_close": round(inside[-1][1], 3),
                "return_pct": pct(inside[-1][1], base),
                "high": round(max(r[1] for r in inside), 3), "low": round(min(r[1] for r in inside), 3),
                "best_day": max(daily, key=lambda x: x[1]), "worst_day": min(daily, key=lambda x: x[1])}

    # 区间内日报里写过的归因，回顾时直接引用
    attributions = {}
    for p in sorted(DIR.glob("20*.json")):
        for r in json.loads(p.read_text(encoding="utf-8")).get("rows", []):
            if r.get("attribution"):
                attributions.setdefault(r["symbol"], []).append(
                    {"session": r["session"], "change_pct": r["change_pct"], "summary": r["attribution"].get("summary"),
                     "category": r["attribution"].get("category")})

    PERIOD_DIR.mkdir(parents=True, exist_ok=True)
    for kind, start, end in due:
        rows = []
        for t in cfg["tickers"]:
            try:
                r = ret(ser(t["symbol"]), start, end)
                if r is None:
                    continue
                idx = ret(ser(t["index"]), start, end)
                rows.append({"name": t["name"], "symbol": t["symbol"], "market": t["market"], **r,
                             "index": t["index_name"], "index_return_pct": idx["return_pct"] if idx else None,
                             "excess_pct": round(r["return_pct"] - idx["return_pct"], 2) if idx else None,
                             "attributions": [a for a in attributions.get(t["symbol"], [])
                                              if start.isoformat() <= a["session"] <= end.isoformat()]})
            except Exception as e:  # noqa: BLE001
                print(f"  ❌ {t['symbol']}: {e}")
        path = PERIOD_DIR / f"{date}-{kind}.json"
        old = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        data = {"date": date, "kind": kind, "label": PERIOD_LABEL[kind],
                "start": start.isoformat(), "end": end.isoformat(), "rows": rows,
                "summary": old.get("summary")}  # 重跑保留已写好的总结
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {path.relative_to(ROOT)}  {PERIOD_LABEL[kind]} {start}~{end}")
        for r in rows:
            print(f"  {r['name']:<6} {r['symbol']:<8} {r['return_pct']:+7.2f}%  {r['index']} "
                  f"{r['index_return_pct'] if r['index_return_pct'] is not None else '—'}%  "
                  f"最好 {r['best_day'][0][5:]} {r['best_day'][1]:+.2f}%  最差 {r['worst_day'][0][5:]} {r['worst_day'][1]:+.2f}%")


def cmd_build() -> None:
    days = []
    for p in sorted(DIR.glob("20*.json"), reverse=True)[:KEEP_DAYS_ON_WEB]:
        days.append(json.loads(p.read_text(encoding="utf-8")))
    periods = [json.loads(p.read_text(encoding="utf-8"))
               for p in sorted(PERIOD_DIR.glob("*.json"), reverse=True)] if PERIOD_DIR.exists() else []
    OUT.write_text(json.dumps({"days": days, "periods": periods}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)} days={len(days)} periods={len(periods)}")


def main() -> None:
    import urllib.parse  # noqa: F401  (chart() 用)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="股价追踪")
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch")
    f.add_argument("--date", default=datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d"),
                   help="日报日期（文件名），抓的是此刻最近一个已收盘交易日")
    pp = sub.add_parser("period")
    pp.add_argument("--date", default=datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d"))
    sub.add_parser("build")
    a = ap.parse_args()
    if a.cmd == "fetch":
        cmd_fetch(a.date)
    elif a.cmd == "period":
        cmd_period(a.date)
    else:
        cmd_build()


if __name__ == "__main__":
    import urllib.parse
    main()
