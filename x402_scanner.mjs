// Autonomous pay-per-call client using HTTP x402 (Base mainnet USDC)
// Usage:
//   npm install @x402/fetch @x402/evm viem
//   EVM_PRIVATE_KEY=0x... node x402_scanner.mjs

import { wrapFetchWithPayment, x402Client } from "@x402/fetch";
import { registerExactEvmScheme } from "@x402/evm/exact/client";
import { privateKeyToAccount } from "viem/accounts";

const privateKey = process.env.EVM_PRIVATE_KEY;
if (!privateKey || !privateKey.startsWith("0x")) {
  console.error("Set EVM_PRIVATE_KEY=0x... funded with Base mainnet USDC (~$0.01/call).");
  process.exit(1);
}

const signer = privateKeyToAccount(privateKey);
const client = new x402Client();
registerExactEvmScheme(client, { signer });
const fetchPaid = wrapFetchWithPayment(fetch, client);

const endpoint =
  "https://funding.dovafy.com/v1/funding/opportunities?minApr=20&minOiUsd=1000000&excludeEquities=true&includeHistory=true&limit=10";

const res = await fetchPaid(endpoint);
if (!res.ok) {
  console.error("Request failed:", res.status, await res.text());
  process.exit(1);
}

const { opportunities, meta } = await res.json();
console.log(`Auth: ${meta.authMode} | Returned: ${opportunities.length} opportunities\n`);

for (const opp of opportunities) {
  console.log(
    `${opp.symbol.padEnd(8)} Short:${opp.shortVenue.exchange.padEnd(11)} Long:${opp.longVenue.exchange.padEnd(7)} ` +
      `Net:${opp.netAprPct.toFixed(1)}% EffBE:${opp.effectiveBreakEvenHours ?? "N/A"}h ` +
      `7dAvg:${opp.avgApr7d ?? "N/A"}% Streak:${opp.positiveStreakHours ?? "N/A"}h`,
  );
}
