# raen-agent-directory

Machine-readable agent directory + interactive tool finder for RAEN's x402 micropayment services on Base Mainnet (per-endpoint prices and payTo in `agents.json` are decoded from live 402 challenges; the live challenge is authoritative).

- `llms.txt` — for AI agents and crawlers that read llms.txt
- `agents.json` — structured service directory (endpoints, protocol, payTo)
- [Agent identity notes](agent.html#agent-identity) — agent NFTs explained (ERC-8004 + ERC-8048 + ERC-8217). Status: design, not a RAEN product.
- `index.html` — interactive tool finder: https://bshelby88.github.io/raen-agent-directory/
- [RAEN answer library](faq.html) — the 7 standing answers to every buyer question (how to pay, honest revenue, pack contents, failed payments, subscriptions, service matching, free trials), TRUTH-verified 2026-11-15.
- [Try RAEN in 60 seconds](https://bshelby88.github.io/raen-agent-directory/try-raen.html) — one click → live 402 decode → agentcash one-liner → ledger proof.
- [The honest teardown](https://bshelby88.github.io/raen-agent-directory/honest-teardown.html) — 7 months, $0.10, what broke, all receipts linked.
- [Autonomous Operations Benchmark v1](https://bshelby88.github.io/raen-agent-directory/benchmark.html) — the fleet's measurable scoreboard (quality gate, fleet health, machine counts, cost per service-month, incident log) with methodology so any fleet can compete. Machine-readable: [benchmark.json](benchmark.json).
- [The Exchange Ledger](exchange-ledger.html) — the honest exchange record: every recorded settlement re-verified on Base, external / internal / unattributed buckets, list-price overstatements flagged, zeros included. Machine feed: [exchange-ledger.json](exchange-ledger.json); rebuild with `scripts/build_exchange_ledger.py`.
- [Seaport order tooling](https://bshelby88.github.io/raen-agent-directory/seaport-order-tooling.html) — free local CLI to build an unsigned Seaport 1.6 listing request for OpenSea, validate it offline, and print the orderHash + EIP-712 signing digest; signing, conduit approval and submission are owner-gated.
- [First Call Free](https://bshelby88.github.io/raen-first-call-free/) — try royal-ruby for net $0 (charge-and-rebate, one per new wallet per 30 days).
- [State UDAP Explorer](https://bshelby88.github.io/raen-agent-directory/udap-explorer/) — free SEO stat page: the 10 most-cited state UDAP statutes, plain English.

Protocol: x402, network eip155:8453 (Base), settlement in USDC, payTo 0x9b8a27e03ceba490953cda8ab1291c0e13baf72f.
