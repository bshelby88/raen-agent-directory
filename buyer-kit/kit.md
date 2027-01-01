# RAEN Machine-Buyer Onboarding Kit

Generated 2027-01-01T21:10:27.691763+00:00 by `machine-buyer-kit.py` (Tiffany Innovation #3).
Every price below is decoded from a LIVE 402 challenge, cheapest first.

## How to pay (x402 exact, Base USDC)

- 1) Send the request WITHOUT payment: you get HTTP 402 with a payment-required header (base64 JSON).
- 2) Decode accepts[0]: {scheme, network, asset, amount, payTo, maxTimeoutSeconds, extra}.
- 3) Sign an EIP-3009 transferWithAuthorization for USDC on Base, amount = accepts[0].amount.
- 4) Re-send the SAME request with header PAYMENT-SIGNATURE: <base64 payment payload> (x402 v2; older v1 walls read X-PAYMENT). A v2 payload is `{x402Version: 2, accepted: <accepts[0] verbatim>, payload: {signature, authorization}}` - without `accepted` the wall answers "No matching payment requirements".
- 5) The paid response returns in that same call; the settlement tx rides payment-response.

## Verify this kit yourself

The kit is only worth trusting if you can check it. From this directory:

```bash
python3 verify.py
```

It re-probes every entry above and exits non-zero if any live 402 amount, payTo, network or scheme differs from what is advertised here.


## Build the payment (no dependencies)

`pay.py` turns a live 402 challenge into the exact EIP-712 typed data you must sign, then assembles the payment header once you supply a signature (PAYMENT-SIGNATURE for x402 v2 walls, X-PAYMENT for v1):

```bash
python3 pay.py https://royal-ruby-x402.fly.dev/api/ping --from 0xYOUR_WALLET
```

It never signs for you and never sends unless you pass --send. The challenge decode and typed-data build are tested against live challenges; the signed retry depends on your signer.


## Verify the settlement (no dependencies)

`receipt.py` proves the payment actually landed: it reads the Base receipt and checks the USDC Transfer log to the payTo for at least the quoted amount. Use it after a paid call returns a tx hash:

```bash
python3 receipt.py --tx 0xTXHASH --pay-to 0xPAYTO_FROM_CHALLENGE --min-amount 1000
```

Exit 0 = verified on-chain, 1 = mismatch or not found, 2 = RPC unavailable. It catches both transfer() and EIP-3009 transferWithAuthorization() settles.


## Pick a SKU by need (no dependencies)

`choose.py` ranks this ladder against a plain-language need and an optional budget, and can re-verify the winner's live 402 before you pay:

```bash
python3 choose.py "contract review" --max 0.02 --probe
```

It prints the price, route and a ready curl for each match (`--json` for machine output). With `--probe` it re-reads the live challenge and exits 2 on drift - do not pay on exit 2; regenerate the kit or pick another entry.


## Register these tools in your agent (no dependencies)

`schemas.py` exports the whole ladder as tool definitions your agent runtime can import - MCP `tools/list` entries by default, OpenAI function-calling with `--format openai`, or one JSON object per line with payment metadata under `x402` with `--format jsonl`:

```bash
python3 schemas.py --format mcp > tools.json
```

`inputSchema` is inferred from the working example request recorded in this kit; for raen-mcp-gateway tools the live `tools/list` at https://raen-mcp-gateway.fly.dev/mcp is authoritative for exact argument schemas.


## SKU ladder (cheapest first)

| $ | service | sku | route | payTo canonical |
|---|---|---|---|---|
| $0.001 | raen-mcp-gateway | raen_ticker_analysis | `https://raen-mcp-gateway.fly.dev/mcp` | yes |
| $0.001 | royal-ruby | ping | `https://royal-ruby-x402.fly.dev/api/ping` | yes |
| $0.002 | opensea-swap | swap-quote | `https://opensea-swap-x402.fly.dev/api/swap-quote` | yes |
| $0.005 | contract-eye | analyze-contract | `https://contract-eye-x402.fly.dev/api/analyze-contract` | yes |
| $0.005 | raen-mcp-gateway | raen_law_lookup | `https://raen-mcp-gateway.fly.dev/mcp` | yes |
| $0.005 | raen-mcp-gateway | raen_contract_analysis | `https://raen-mcp-gateway.fly.dev/mcp` | yes |
| $0.005 | raen-mcp-gateway | raen_nft_collection_intel | `https://raen-mcp-gateway.fly.dev/mcp` | yes |
| $0.005 | raen-mcp-gateway | raen_server_card | `https://raen-mcp-gateway.fly.dev/mcp` | yes |
| $0.005 | royal-ruby | law-lookup | `https://royal-ruby-x402.fly.dev/api/law-lookup` | yes |
| $0.010 | dispute-forge | dispute-pack | `https://dispute-forge-x402.fly.dev/api/dispute-pack` | yes |
| $0.010 | nanobanana | generate-image | `https://nanobanana-x402.fly.dev/api/generate-image` | yes |
| $0.010 | raen-mcp-gateway | raen_dispute_letter | `https://raen-mcp-gateway.fly.dev/mcp` | yes |
| $0.010 | raen-mcp-gateway | raen_image_generate | `https://raen-mcp-gateway.fly.dev/mcp` | yes |
| $0.010 | raen-mcp-gateway | raen_discovery_audit | `https://raen-mcp-gateway.fly.dev/mcp` | yes |
| $1.000 | briefsnap | summarize | `https://briefsnap-x402.fly.dev/api/summarize` | yes |
| $5.000 | sentry-forge | dispute-pack | `https://sentry-forge-x402.fly.dev/api/dispute-pack` | yes |

## Entry ticket (inside the band real machine payers spend)

- Cheapest in-band entry: **$0.001** - raen-mcp-gateway / raen_ticker_analysis `https://raen-mcp-gateway.fly.dev/mcp`
- Observed machine-payer band: $0.001-$0.010 per call
- Basis: Every attributed machine payer to date settles $0.001-$0.010 per call (breadth-class dust-scatter included); the world benchmark for winning machine-buyer SKUs is $0.003-$0.01 per call.
- In band: 14 SKUs; above band (concierge): 2 - briefsnap/summarize $1.00, sentry-forge/dispute-pack $5.00

## Copy-paste probes

### raen-mcp-gateway - raen_ticker_analysis `https://raen-mcp-gateway.fly.dev/mcp` ($0.001)

```bash
curl -s -X POST 'https://raen-mcp-gateway.fly.dev/mcp' -H 'Content-Type: application/json' -d '{"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "raen_ticker_analysis", "arguments": {}}}'
```

### royal-ruby - ping `https://royal-ruby-x402.fly.dev/api/ping` ($0.001)

```bash
curl -s -X POST 'https://royal-ruby-x402.fly.dev/api/ping' -H 'Content-Type: application/json' -d '{}'
```

### opensea-swap - swap-quote `https://opensea-swap-x402.fly.dev/api/swap-quote` ($0.002)

```bash
curl -s -X POST 'https://opensea-swap-x402.fly.dev/api/swap-quote' -H 'Content-Type: application/json' -d '{}'
```

### contract-eye - analyze-contract `https://contract-eye-x402.fly.dev/api/analyze-contract` ($0.005)

```bash
curl -s -X POST 'https://contract-eye-x402.fly.dev/api/analyze-contract' -H 'Content-Type: application/json' -d '{"text": "This agreement is between A and B. A shall indemnify B for all losses without limitation. B may terminate at any time with no notice. This agreement is between A and B. A shall indemnify B for all losses without limitation. B may terminate at any time with no notice. "}'
```

### raen-mcp-gateway - raen_law_lookup `https://raen-mcp-gateway.fly.dev/mcp` ($0.005)

```bash
curl -s -X POST 'https://raen-mcp-gateway.fly.dev/mcp' -H 'Content-Type: application/json' -d '{"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "raen_law_lookup", "arguments": {}}}'
```

### raen-mcp-gateway - raen_contract_analysis `https://raen-mcp-gateway.fly.dev/mcp` ($0.005)

```bash
curl -s -X POST 'https://raen-mcp-gateway.fly.dev/mcp' -H 'Content-Type: application/json' -d '{"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "raen_contract_analysis", "arguments": {}}}'
```

### raen-mcp-gateway - raen_nft_collection_intel `https://raen-mcp-gateway.fly.dev/mcp` ($0.005)

```bash
curl -s -X POST 'https://raen-mcp-gateway.fly.dev/mcp' -H 'Content-Type: application/json' -d '{"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "raen_nft_collection_intel", "arguments": {}}}'
```

### raen-mcp-gateway - raen_server_card `https://raen-mcp-gateway.fly.dev/mcp` ($0.005)

```bash
curl -s -X POST 'https://raen-mcp-gateway.fly.dev/mcp' -H 'Content-Type: application/json' -d '{"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "raen_server_card", "arguments": {}}}'
```

### royal-ruby - law-lookup `https://royal-ruby-x402.fly.dev/api/law-lookup` ($0.005)

```bash
curl -s -X POST 'https://royal-ruby-x402.fly.dev/api/law-lookup' -H 'Content-Type: application/json' -d '{"topic": "credit reporting errors"}'
```

### dispute-forge - dispute-pack `https://dispute-forge-x402.fly.dev/api/dispute-pack` ($0.01)

```bash
curl -s -X POST 'https://dispute-forge-x402.fly.dev/api/dispute-pack' -H 'Content-Type: application/json' -d '{"creditor": "Example Creditor", "reason": "account not mine"}'
```

### nanobanana - generate-image `https://nanobanana-x402.fly.dev/api/generate-image` ($0.01)

```bash
curl -s -X POST 'https://nanobanana-x402.fly.dev/api/generate-image' -H 'Content-Type: application/json' -d '{"prompt": "a red cube on a white background"}'
```

### raen-mcp-gateway - raen_dispute_letter `https://raen-mcp-gateway.fly.dev/mcp` ($0.01)

```bash
curl -s -X POST 'https://raen-mcp-gateway.fly.dev/mcp' -H 'Content-Type: application/json' -d '{"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "raen_dispute_letter", "arguments": {}}}'
```

### raen-mcp-gateway - raen_image_generate `https://raen-mcp-gateway.fly.dev/mcp` ($0.01)

```bash
curl -s -X POST 'https://raen-mcp-gateway.fly.dev/mcp' -H 'Content-Type: application/json' -d '{"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "raen_image_generate", "arguments": {}}}'
```

### raen-mcp-gateway - raen_discovery_audit `https://raen-mcp-gateway.fly.dev/mcp` ($0.01)

```bash
curl -s -X POST 'https://raen-mcp-gateway.fly.dev/mcp' -H 'Content-Type: application/json' -d '{"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "raen_discovery_audit", "arguments": {}}}'
```

### briefsnap - summarize `https://briefsnap-x402.fly.dev/api/summarize` ($1.0)

```bash
curl -s -X POST 'https://briefsnap-x402.fly.dev/api/summarize' -H 'Content-Type: application/json' -d '{"text": "The quick brown fox jumps over the lazy dog. The quick brown fox jumps over the lazy dog. The quick brown fox jumps over the lazy dog. The quick brown fox jumps over the lazy dog. The quick brown fox jumps over the lazy dog. The quick brown fox jumps over the lazy dog. The quick brown fox jumps over the lazy dog. The quick brown fox jumps over the lazy dog. The quick brown fox jumps over the lazy dog. The quick brown fox jumps over the lazy dog. "}'
```

### sentry-forge - dispute-pack `https://sentry-forge-x402.fly.dev/api/dispute-pack` ($5.0)

```bash
curl -s -X POST 'https://sentry-forge-x402.fly.dev/api/dispute-pack' -H 'Content-Type: application/json' -d '{"creditor": "Example Creditor", "reason": "account not mine"}'
```


## Honest notes

- Every SKU here was probed live at generated_at; price is the RAW 402 amount, not marketing copy.
- External earned revenue to date is $0.00 - these are offers, not proof of demand.
- Known dust-scatter and batch-distribution payers (maintained in the settlement-collector crawler-wallets list with on-chain evidence) are NOT buyers; do not treat their settles as market demand.
- Those wallets fan out to many recipients at dust amounts (breadth re-checked on-chain; see settlement-collector crawler-wallets.json); a single $0.001-$0.01 settle from them is not a repeat buyer.
- Unattributed ledger payers are not counted as demand either.
