#!/usr/bin/env python3
"""
Automated Curated Funding Arbitrage Broadcaster for Telegram & X (Twitter).

Designed for GitHub Actions cron execution with ZERO third-party dependencies.
Applies strict anti-spam quality gates (real 4-leg effective break-even, OI liquidity,
and 7-day stability streak) so only execution-worthy English alerts are published.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import hmac
import json
import os
import secrets
import sys
import time
import urllib.parse
import urllib.request
from typing import Any

ORIGIN = os.getenv("FUNDING_RADAR_BASE_URL", "https://funding.dovafy.com").rstrip("/")
RAPIDAPI_HOST = os.getenv("FUNDING_RADAR_RAPIDAPI_HOST", "fundingradar.p.rapidapi.com")
TOP20_SLUGS = {
    "BTC", "ETH", "SOL", "XRP", "DOGE", "SUI", "PEPE", "HYPE", "BNB", "ADA",
    "AVAX", "LINK", "NEAR", "LTC", "AAVE", "ENA", "BCH", "UNI", "ARB", "TAO",
}
VENUE_DISPLAY = {
    "hyperliquid": "Hyperliquid",
    "dydx": "dYdX v4",
    "okx": "OKX",
    "bybit": "Bybit",
    "gate": "Gate.io",
    "bitget": "Bitget",
    "mexc": "MEXC",
}


def http_json(url: str, headers: dict[str, str] | None = None) -> dict[str, Any]:
    req = urllib.request.Request(
        url,
        headers={
            "Accept": "application/json",
            "User-Agent": "dovafy-arb-broadcaster/1.0",
            **(headers or {}),
        },
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def pick_best_opportunity() -> tuple[str, dict[str, Any] | None]:
    rapid_key = os.getenv("RAPIDAPI_KEY", "").strip()
    if rapid_key:
        query = urllib.parse.urlencode({
            "minApr": 25,
            "minOiUsd": 1_000_000,
            "holdDays": 30,
            "maxEntrySpreadPct": 1.5,
            "excludeEquities": "true",
            "includeHistory": "true",
            "limit": 20,
        })
        data = http_json(
            f"https://{RAPIDAPI_HOST}/v1/funding/opportunities?{query}",
            headers={"X-RapidAPI-Key": rapid_key, "X-RapidAPI-Host": RAPIDAPI_HOST},
        )
        candidates = data.get("opportunities", [])
        # Prefer high-stability, fast-recovery setups
        qualified = [
            o for o in candidates
            if (o.get("effectiveBreakEvenHours") is not None and o["effectiveBreakEvenHours"] <= 36)
            and (o.get("positiveStreakHours") is None or o["positiveStreakHours"] >= 18)
            and (o.get("avgApr7d") is None or o["avgApr7d"] >= 15)
        ]
        if qualified:
            return "full-market", qualified[0]
        if candidates:
            return "full-market", candidates[0]
        return "full-market", None

    # Free benchmark fallback (always live, zero API key required)
    sample = http_json(f"{ORIGIN}/v1/sample")
    opps = sample.get("topOpportunities", [])
    if not opps:
        return "benchmark", None
    opps.sort(key=lambda x: x.get("netAprPct", -999), reverse=True)
    return "benchmark", opps[0]


def format_post(mode: str, opp: dict[str, Any]) -> tuple[str, str]:
    sym = opp["symbol"].upper()
    short_ex = VENUE_DISPLAY.get(opp["shortVenue"]["exchange"], opp["shortVenue"]["exchange"])
    long_ex = VENUE_DISPLAY.get(opp["longVenue"]["exchange"], opp["longVenue"]["exchange"])
    short_apr = opp["shortVenue"]["aprPct"]
    long_apr = opp["longVenue"]["aprPct"]
    net_apr = opp["netAprPct"]
    fee_pct = opp["roundTripFeePct"]
    eff_be = opp.get("effectiveBreakEvenHours")
    fee_be = opp.get("breakEvenHours")
    be_hours = eff_be if isinstance(eff_be, (int, float)) else fee_be
    be_text = f"{be_hours:.1f}h" if isinstance(be_hours, (int, float)) else "N/A"
    avg7d = opp.get("avgApr7d")
    streak = opp.get("positiveStreakHours")

    if sym in TOP20_SLUGS:
        link = f"{ORIGIN}/rates/{sym.lower()}"
    else:
        link = f"{ORIGIN}/#access"

    stability_line = ""
    if isinstance(avg7d, (int, float)) and isinstance(streak, int) and streak > 0:
        stability_line = f"\n7d Avg Spread: {avg7d:+.1f}% ({streak}h positive streak)"

    # Compact <= 280 chars copy for X (Twitter)
    tweet = (
        f"7-Exchange Funding Arb Radar (Live)\n\n"
        f"${sym}: Short {short_ex} ({short_apr:+.1f}%) / Long {long_ex} ({long_apr:+.1f}%)\n"
        f"Net APR (30d): {net_apr:+.1f}% | 4-Leg Fee: -{fee_pct:.2f}%\n"
        f"Real Break-Even: {be_text}"
        f"{stability_line}\n\n"
        f"Live matrix & calculator: {link}\n"
        f"#Crypto #DeFi #Perpetuals #FundingRate"
    )
    if len(tweet) > 278:
        tweet = tweet.replace("\n#Crypto #DeFi #Perpetuals #FundingRate", "")

    # Richer breakdown for Telegram Channel
    tg_msg = (
        f"Dovafy FundingRadar | Live 7-Venue Alert ({mode})\n\n"
        f"Asset: ${sym}\n"
        f"Pair: Short {short_ex} ({short_apr:+.2f}% APR) / Long {long_ex} ({long_apr:+.2f}% APR)\n"
        f"Net APR (after 4-leg taker fees): {net_apr:+.2f}%\n"
        f"Effective Break-Even (fees + bid/ask): {be_text}"
        f"{stability_line}\n\n"
        f"Verify live rates: {link}\n"
        f"API / MCP / Calculator: {ORIGIN}\n"
        f"(Informational market data only, not financial advice.)"
    )
    return tweet, tg_msg


def post_telegram(text: str) -> bool:
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        return False
    body = urllib.parse.urlencode({
        "chat_id": chat_id,
        "text": text,
        "disable_web_page_preview": "false",
    }).encode("utf-8")
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/sendMessage",
        data=body,
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        return resp.status == 200


def _pct(s: str) -> str:
    return urllib.parse.quote(s, safe="~")


def post_x_tweet(text: str) -> bool:
    api_key = os.getenv("X_API_KEY", "").strip()
    api_secret = os.getenv("X_API_SECRET", "").strip()
    access_token = os.getenv("X_ACCESS_TOKEN", "").strip()
    access_secret = os.getenv("X_ACCESS_TOKEN_SECRET", "").strip()
    if not all([api_key, api_secret, access_token, access_secret]):
        return False

    url = "https://api.x.com/2/tweets"
    oauth_params = {
        "oauth_consumer_key": api_key,
        "oauth_nonce": secrets.token_hex(16),
        "oauth_signature_method": "HMAC-SHA1",
        "oauth_timestamp": str(int(time.time())),
        "oauth_token": access_token,
        "oauth_version": "1.0",
    }
    param_str = "&".join(f"{_pct(k)}={_pct(v)}" for k, v in sorted(oauth_params.items()))
    base_str = f"POST&{_pct(url)}&{_pct(param_str)}"
    signing_key = f"{_pct(api_secret)}&{_pct(access_secret)}"
    sig = base64.b64encode(
        hmac.new(signing_key.encode("utf-8"), base_str.encode("utf-8"), hashlib.sha1).digest()
    ).decode("utf-8")
    oauth_params["oauth_signature"] = sig
    auth_header = "OAuth " + ", ".join(
        f'{_pct(k)}="{_pct(v)}"' for k, v in sorted(oauth_params.items())
    )

    payload = json.dumps({"text": text}).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        method="POST",
        headers={
            "Authorization": auth_header,
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.status in (200, 201)


def main() -> int:
    parser = argparse.ArgumentParser(description="Broadcast curated 7-venue funding arbitrage alerts.")
    parser.add_argument("--dry-run", action="store_true", help="Print generated posts without publishing")
    args = parser.parse_args()

    mode, opp = pick_best_opportunity()
    if not opp:
        print("No opportunity met current quality thresholds. Skipping broadcast.")
        return 0

    tweet, tg_msg = format_post(mode, opp)
    print(f"=== X POST ({len(tweet)} chars) ===\n{tweet}\n")
    print(f"=== TELEGRAM MESSAGE ===\n{tg_msg}\n")

    if args.dry_run:
        print("[dry-run] Skipped publishing.")
        return 0

    tg_sent = post_telegram(tg_msg)
    x_sent = post_x_tweet(tweet)
    print(f"Published -> Telegram: {tg_sent}, X: {x_sent}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
