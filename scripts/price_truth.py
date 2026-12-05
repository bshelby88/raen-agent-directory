#!/usr/bin/env python3
"""Price truth check for the machine-buy funnel.

Every price shown to a machine buyer must match the LIVE x402 challenge.
This script probes each SKU in scripts/inject_machine_block.py (plus the
RAEN MCP gateway tools) without payment, decodes the `payment-required`
header, and compares the live `accepts[].amount` (USDC, 6 decimals) with
the documented price.

Usage:
  python scripts/price_truth.py            # report, exit 1 on drift
  python scripts/price_truth.py --verbose  # also print payTo/asset per SKU

Exit codes: 0 = all prices match, 1 = drift or probe failure.
"""
import base64
import importlib.util
import json
import os
import sys
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
UA = {"User-Agent": "Mozilla/5.0 (compatible; raen-price-truth/1.0)", "Content-Type": "application/json"}
CANONICAL = "0x9b8a27e03ceba490953cda8ab1291c0e13baf72f"

spec = importlib.util.spec_from_file_location("inject", os.path.join(HERE, "inject_machine_block.py"))
inject = importlib.util.module_from_spec(spec)
spec.loader.exec_module(inject)

GATEWAY = "https://raen-mcp-gateway.fly.dev/mcp"
GATEWAY_TOOLS = [
    "raen_law_lookup",
    "raen_ticker_analysis",
    "raen_dispute_letter",
    "raen_image_generate",
    "raen_contract_analysis",
]


def _post(url, body):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=UA, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, dict(r.headers), r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read().decode("utf-8", "replace")
    except Exception as e:  # noqa: BLE001
        return 0, {}, f"{type(e).__name__}: {e}"


def _decode_challenge(headers):
    raw = headers.get("payment-required") or headers.get("Payment-Required")
    if not raw:
        return None
    try:
        doc = json.loads(base64.b64decode(raw + "=" * (-len(raw) % 4)))
    except Exception:  # noqa: BLE001
        return None
    accepts = doc.get("accepts") or []
    if isinstance(accepts, dict):
        accepts = [accepts]
    return accepts


def _usd(amount):
    try:
        v = int(amount) / 1e6
    except Exception:  # noqa: BLE001
        return str(amount)
    whole, frac = f"{v:.6f}".split(".")
    frac = frac.rstrip("0")
    if len(frac) < 2:
        frac = (frac + "00")[:2]
    return f"${whole}.{frac}"


def probe_service(host, path):
    status, headers, _ = _post(f"https://{host}{path}", {})
    accepts = _decode_challenge(headers)
    if not accepts:
        return None, f"no payment-required header (HTTP {status})"
    return accepts[0], None


def probe_gateway(tool):
    body = {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
            "params": {"name": tool, "arguments": {}}}
    status, headers, _ = _post(GATEWAY, body)
    accepts = _decode_challenge(headers)
    if not accepts:
        return None, f"no payment-required header (HTTP {status})"
    return accepts[0], None


def main():
    verbose = "--verbose" in sys.argv
    problems = 0
    print(f"{'SKU':34s} {'documented':>10s} {'live':>10s}  verdict")
    for name, host, sku, path, doc_price, _note in inject.SKUS:
        acc, err = probe_service(host, path)
        label = f"{name}/{sku}"
        if err:
            print(f"{label:34s} {doc_price:>10s} {'-':>10s}  PROBE-FAIL {err}")
            problems += 1
            continue
        live = _usd(acc.get("amount"))
        ok = live == doc_price
        payto = (acc.get("payTo") or "").lower()
        flag = "" if payto == CANONICAL else f"  PAYTO-DRIFT {payto}"
        print(f"{label:34s} {doc_price:>10s} {live:>10s}  {'ok' if ok else 'DRIFT'}{flag}")
        if verbose:
            print(f"    asset={acc.get('asset')} network={acc.get('network')} scheme={acc.get('scheme')}")
        if not ok or payto != CANONICAL:
            problems += 1
    for tool in GATEWAY_TOOLS:
        acc, err = probe_gateway(tool)
        label = f"gateway/{tool}"
        if err:
            print(f"{label:34s} {'-':>10s} {'-':>10s}  PROBE-FAIL {err}")
            problems += 1
            continue
        live = _usd(acc.get("amount"))
        payto = (acc.get("payTo") or "").lower()
        print(f"{label:34s} {'(desc)':>10s} {live:>10s}  {'ok' if payto == CANONICAL else 'PAYTO-DRIFT'}")
        if verbose:
            print(f"    asset={acc.get('asset')} network={acc.get('network')} scheme={acc.get('scheme')}")
        if payto != CANONICAL:
            problems += 1
    print(f"\n{problems} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
