# Dovafy FundingRadar — 7-Exchange Perpetual Funding Arbitrage Starter & Alert Bot

Ready-to-run Python alert bot, GitHub Actions Telegram/X broadcaster, TypeScript x402 pay-per-call client, and Claude/Cursor MCP config for **cross-exchange perpetual funding rate arbitrage** across **7 keyless global exchanges**:

**Hyperliquid** · **dYdX v4** · **OKX** · **Bybit** · **Gate.io** · **Bitget** · **MEXC** (4,600+ perpetual contracts)

Powered by [Dovafy FundingRadar](https://funding.dovafy.com) — deterministic funding rate normalization, 4-leg taker + real `bid1/ask1` effective break-even hours, ticker collision guards, and 24h/7d realized spread stability.

---

## Why Use Normalized, Execution-Honest Spreads?

Raw APR tables routinely highlight traps that lose money on entry fees, cross-book slippage, or 1-hour funding spikes. Example verifiable benchmark comparison from `GET https://funding.dovafy.com/v1/sample`:

| Asset | Short / Long Pair | Gross APR | 4-Leg Fee | Executable Entry Gap | Effective Break-Even | Net APR (30d) | Verdict |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | :--- |
| **BTC** | Short Hyperliquid / Long MEXC | +20.85% | -0.11% | +0.0092% (favorable) | **46.2h** | **+19.51%** | Executable carry |
| **SOL** | Short Hyperliquid / Long Gate.io | +9.46% | -0.19% | -0.0078% (adverse) | **183.1h (>7.6d)** | +7.15% | Slow recovery trap |

- Live 7-venue terminal & Top 20 7-day stability charts: [https://funding.dovafy.com/rates](https://funding.dovafy.com/rates)
- Free twice-daily Telegram live alerts channel: [https://t.me/DovafyFundingRadar](https://t.me/DovafyFundingRadar)
- Interactive zero-script break-even calculator: [https://funding.dovafy.com/lookup](https://funding.dovafy.com/lookup)
- Methodology & break-even formulas: [https://funding.dovafy.com/guides/how-to-calculate-funding-rate-break-even](https://funding.dovafy.com/guides/how-to-calculate-funding-rate-break-even)

---

## 1. Quickstart: Zero-Dependency Python Scanner (30 Seconds)

Uses only the Python 3 standard library (`urllib`, `json`). Runs immediately with zero API keys against the free live BTC/ETH/SOL benchmark feed, or scans all 4,600+ contracts when `RAPIDAPI_KEY` is set.

```bash
# Free benchmark mode (no API key required)
python3 scanner.py

# Full 4,600+ contract mode via RapidAPI (Basic free tier or Pro $19/mo)
export RAPIDAPI_KEY="your_rapidapi_key"
python3 scanner.py --min-apr 25 --min-oi 1000000 --max-eff-be 36 --min-streak 12
```

Get a free RapidAPI test key or monthly bot quota: [https://rapidapi.com/musicton/api/fundingradar](https://rapidapi.com/musicton/api/fundingradar)

---

## 2. Free Automated Telegram & X (Twitter) Arb Broadcaster (GitHub Actions)

This repository includes `broadcast_bot.py` and `.github/workflows/daily-arb-alert.yml` to automatically post curated, high-stability cross-exchange funding opportunities twice daily (right after 8h settlement windows).

1. Fork or push this repo to GitHub.
2. Add any combination of Repository Secrets in **Settings -> Secrets and variables -> Actions**:
   - `RAPIDAPI_KEY` *(optional; if omitted, broadcasts curated BTC/ETH/SOL live benchmarks from `/v1/sample`)*
   - `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` *(e.g. `@YourChannelName` or numeric chat ID)*
   - `X_API_KEY`, `X_API_SECRET`, `X_ACCESS_TOKEN`, `X_ACCESS_TOKEN_SECRET` *(optional X/Twitter v2 OAuth 1.0a credentials)*
3. Test locally without posting:
   ```bash
   python3 broadcast_bot.py --dry-run
   ```

---

## 3. Autonomous AI Agent Setup (MCP + HTTP x402 USDC)

### Option A: Remote Streamable HTTP MCP (Zero Install)
Point Claude, Cursor, Windsurf, or any MCP client directly to:
```text
https://funding.dovafy.com/mcp
```
Official MCP Registry ID: `com.dovafy.funding/funding-radar-mcp`

### Option B: Local Stdio MCP (`npx`)
Copy [`mcp-config.json`](./mcp-config.json) into your Claude Desktop or Cursor MCP configuration:
```json
{
  "mcpServers": {
    "dovafy-funding-radar": {
      "command": "npx",
      "args": ["-y", "funding-radar-mcp"]
    }
  }
}
```

### Option C: Pay-Per-Call Node.js via HTTP x402 (Base or Solana USDC)
No API keys or subscriptions required ($0.005–$0.01/call):
```bash
npm install @x402/fetch @x402/evm viem
EVM_PRIVATE_KEY="0x..." node x402_scanner.mjs
```

---

## Useful Links

- Live Terminal: [https://funding.dovafy.com](https://funding.dovafy.com)
- Free Telegram Broadcast Channel: [https://t.me/DovafyFundingRadar](https://t.me/DovafyFundingRadar)
- RapidAPI Plans ($0 / $19 / $49 / $129): [https://rapidapi.com/musicton/api/fundingradar](https://rapidapi.com/musicton/api/fundingradar)
- Apify Store No-Code Actor: [https://apify.com/dovafy/funding-radar-arb](https://apify.com/dovafy/funding-radar-arb)
- OpenAPI 3.0 Spec: [https://funding.dovafy.com/openapi.json](https://funding.dovafy.com/openapi.json)
- LLM Technical Spec: [https://funding.dovafy.com/llms-full.txt](https://funding.dovafy.com/llms-full.txt)

## Disclaimer

Informational derivatives market data only — not financial advice. Cross-exchange perpetual funding arbitrage carries liquidation, funding-flip, slippage, and exchange counterparty risk.
