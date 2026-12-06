# RAEN Machine-Buyer Onboarding Kit

Generated 2026-12-05T13:02:21.223896+00:00 by `machine-buyer-kit.py` (Tiffany Innovation #3).
Every price below is decoded from a LIVE 402 challenge, cheapest first.

## How to pay (x402 exact, Base USDC)

- 1) Send the request WITHOUT payment: you get HTTP 402 with a payment-required header (base64 JSON).
- 2) Decode accepts[0]: {scheme, network, asset, amount, payTo, maxTimeoutSeconds, extra}.
- 3) Sign an EIP-3009 transferWithAuthorization for USDC on Base, amount = accepts[0].amount.
- 4) Re-send the SAME request with header X-PAYMENT: <base64 payment payload>.
- 5) The paid response returns in that same call; the settlement tx rides payment-response.

## SKU ladder (cheapest first)

| $ | service | sku | route | payTo canonical |
|---|---|---|---|---|
| $0.001 | raen-mcp-gateway | raen_ticker_analysis | `https://raen-mcp-gateway.fly.dev/mcp` | yes |
| $0.001 | royal-ruby | ping | `https://royal-ruby-x402.fly.dev/api/ping` | yes |
| $0.005 | contract-eye | analyze-contract | `https://contract-eye-x402.fly.dev/api/analyze-contract` | yes |
| $0.005 | raen-mcp-gateway | raen_law_lookup | `https://raen-mcp-gateway.fly.dev/mcp` | yes |
| $0.005 | raen-mcp-gateway | raen_contract_analysis | `https://raen-mcp-gateway.fly.dev/mcp` | yes |
| $0.005 | royal-ruby | law-lookup | `https://royal-ruby-x402.fly.dev/api/law-lookup` | yes |
| $0.010 | dispute-forge | dispute-pack | `https://dispute-forge-x402.fly.dev/api/dispute-pack` | yes |
| $0.010 | nanobanana | generate-image | `https://nanobanana-x402.fly.dev/api/generate-image` | yes |
| $0.010 | raen-mcp-gateway | raen_dispute_letter | `https://raen-mcp-gateway.fly.dev/mcp` | yes |
| $0.010 | raen-mcp-gateway | raen_image_generate | `https://raen-mcp-gateway.fly.dev/mcp` | yes |
| $1.000 | briefsnap | summarize | `https://briefsnap-x402.fly.dev/api/summarize` | yes |
| $5.000 | sentry-forge | dispute-pack | `https://sentry-forge-x402.fly.dev/api/dispute-pack` | yes |

## Copy-paste probes

### raen-mcp-gateway - raen_ticker_analysis `https://raen-mcp-gateway.fly.dev/mcp` ($0.001)

```bash
curl -s -X POST 'https://raen-mcp-gateway.fly.dev/mcp' -H 'Content-Type: application/json' -d '{"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "raen_ticker_analysis", "arguments": {}}}'
```

### royal-ruby - ping `https://royal-ruby-x402.fly.dev/api/ping` ($0.001)

```bash
curl -s -X POST 'https://royal-ruby-x402.fly.dev/api/ping' -H 'Content-Type: application/json' -d '{}'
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
- Known dust-scatter payers (0xc533bf52..., 0x171d8021..., 0xc9c7b38c..., 0xa1d1c0cf...) are NOT buyers; do not treat their settles as market demand.
