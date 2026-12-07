#!/usr/bin/env python3
"""
Dovafy FundingRadar - Zero-Dependency 7-Exchange Funding Arbitrage Scanner.

Works out of the box with no API key (free BTC/ETH/SOL benchmark feed at /v1/sample),
or scans all 4,600+ perpetual contracts when RAPIDAPI_KEY is configured.
Optionally pushes filtered alerts to Telegram when TELEGRAM_BOT_TOKEN & TELEGRAM_CHAT_ID are set.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.parse
import urllib.request
from typing import Any

ORIGIN = os.getenv("FUNDING_RADAR_BASE_URL", "https://funding.dovafy.com").rstrip("/")
RAPIDAPI_HOST = os.getenv("FUNDING_RADAR_RAPIDAPI_HOST", "fundingradar.p.rapidapi.com")
TOP20_SLUGS = {
    "BTC", "ETH", "SOL", "XRP", "DOGE", "SUI", "PEPE", "HYPE", "BNB", "ADA",
    "AVAX", "LINK", "NEAR", "LTC", "AAVE", "ENA", "BCH", "UNI", "ARB", "TAO",
}


def http_get_json(url: str, headers: dict[str, str] | None = None, timeout: int = 20) -> dict[str, Any]:
    req = urllib.request.Request(
        url,
        headers={
            "Accept": "application/json",
            "User-Agent": "dovafy-funding-radar-starter/1.0",
            **(headers or {}),
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_opportunities(args: argparse.Namespace) -> tuple[str, list[dict[str, Any]]]:
    rapid_key = os.getenv("RAPIDAPI_KEY", "").strip()
    if rapid_key:
        query = urllib.parse.urlencode({
            "minApr": args.min_apr,
            "minOiUsd": args.min_oi,
            "holdDays": args.hold_days,
            "maxEntrySpreadPct": args.max_entry_gap,
            "excludeEquities": "true",
            "includeHistory": "true",
            "limit": args.limit,
        })
        url = f"https://{RAPIDAPI_HOST}/v1/funding/opportunities?{query}"
        payload = http_get_json(
            url,
            headers={
                "X-RapidAPI-Key": rapid_key,
                "X-RapidAPI-Host": RAPIDAPI_HOST,
            },
        )
        return "rapidapi", payload.get("opportunities", [])

    payload = http_get_json(f"{ORIGIN}/v1/sample")
    return "free-sample", payload.get("topOpportunities", [])


def filter_rows(rows: list[dict[str, Any]], args: argparse.Namespace, mode: str) -> list[dict[str, Any]]:
    if mode == "free-sample":
        return rows
    filtered: list[dict[str, Any]] = []
    for row in rows:
        eff_be = row.get("effectiveBreakEvenHours")
        streak = row.get("positiveStreakHours")
        if args.max_eff_be is not None and eff_be is not None and eff_be > args.max_eff_be:
            continue
        if args.min_streak > 0 and streak is not None and streak < args.min_streak:
            continue
        filtered.append(row)
    return filtered


def asset_link(symbol: str) -> str:
    sym = symbol.upper()
    if sym in TOP20_SLUGS:
        return f"{ORIGIN}/rates/{sym.lower()}"
    return f"{ORIGIN}/lookup?symbol={urllib.parse.quote(sym)}"


def send_telegram(text: str) -> None:
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        return
    body = urllib.parse.urlencode({
        "chat_id": chat_id,
        "text": text,
        "disable_web_page_preview": "true",
    }).encode("utf-8")
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/sendMessage",
        data=body,
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        if resp.status != 200:
            raise RuntimeError(f"Telegram send failed: HTTP {resp.status}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Scan 7-exchange perpetual funding arbitrage pairs.")
    parser.add_argument("--min-apr", type=float, default=20.0, help="Min net APR%% (RapidAPI mode)")
    parser.add_argument("--min-oi", type=float, default=1_000_000.0, help="Min single-leg OI USD")
    parser.add_argument("--hold-days", type=int, default=30, help="Fee amortization days")
    parser.add_argument("--max-entry-gap", type=float, default=1.5, help="Max entry price gap%%")
    parser.add_argument("--max-eff-be", type=float, default=48.0, help="Max effective break-even hours")
    parser.add_argument("--min-streak", type=int, default=12, help="Min consecutive positive hours (7d)")
    parser.add_argument("--limit", type=int, default=15, help="Max API rows to fetch")
    parser.add_argument("--notify", action="store_true", help="Send summary to Telegram if env vars set")
    args = parser.parse_args()

    mode, raw_rows = fetch_opportunities(args)
    rows = filter_rows(raw_rows, args, mode)

    print(f"Dovafy FundingRadar Scanner [{mode}] - {len(rows)} pair(s) matched\n")
    lines: list[str] = [f"Dovafy FundingRadar ({mode}) - Live 7-Venue Spreads:"]

    for opp in rows[:10]:
        sym = opp["symbol"]
        short_ex = opp["shortVenue"]["exchange"]
        long_ex = opp["longVenue"]["exchange"]
        net_apr = opp["netAprPct"]
        eff_be = opp.get("effectiveBreakEvenHours")
        avg7d = opp.get("avgApr7d")
        streak = opp.get("positiveStreakHours")

        be_str = f"{eff_be:.1f}h" if isinstance(eff_be, (int, float)) else "N/A"
        avg7_str = f"{avg7d:+.1f}%" if isinstance(avg7d, (int, float)) else "N/A"
        streak_str = f"{streak}h" if isinstance(streak, int) else "N/A"
        line = (
            f"{sym:6s} | Short {short_ex:11s} / Long {long_ex:7s} | "
            f"Net {net_apr:+6.2f}% | EffBE {be_str:>6s} | 7dAvg {avg7_str:>7s} | Streak {streak_str}"
        )
        print(line)
        lines.append(f"- {sym}: S:{short_ex}/L:{long_ex} | Net {net_apr:+.1f}% | EffBE {be_str} | {asset_link(sym)}")

    if mode == "free-sample":
        print(f"\nTip: Set RAPIDAPI_KEY to scan all 4,600+ contracts: https://rapidapi.com/musicton/api/fundingradar")

    if args.notify and rows:
        send_telegram("\n".join(lines))
        print("\nTelegram alert sent.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
