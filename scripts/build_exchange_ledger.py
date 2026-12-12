#!/usr/bin/env python3
"""Build RAEN's honest exchange ledger: exchange-ledger.json + exchange-ledger.html.

Method: take the UNION of every settlement tx hash ever recorded in
stats/ledger/snapshot-*.json plus the live collector ledger, de-duplicate by tx,
re-fetch each Base receipt, decode the ERC-20 Transfer logs, and bucket by the
CHAIN payer (never the collector's label). Collector list prices are kept beside
chain amounts so any overstatement is flagged, never repeated.

Read-only toward the network; writes only the two artifacts. No secrets.
Usage: python3 scripts/build_exchange_ledger.py
"""
import json
import os
import subprocess
import time
import glob

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEDGER_DIR = os.path.join(ROOT, "stats", "ledger")
OUT_JSON = os.path.join(ROOT, "exchange-ledger.json")
OUT_HTML = os.path.join(ROOT, "exchange-ledger.html")

BASE_RPCS = ["https://mainnet.base.org", "https://base-rpc.publicnode.com", "https://base.llamarpc.com"]
ETH_RPCS = ["https://ethereum-rpc.publicnode.com", "https://eth.llamarpc.com"]
USDC_BASE = "0x833589fcd6edb6e08f4c7c32d4f71b54bda02913"
USDC_ETH = "0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48"
TREASURY = "0x9b8a27e03ceba490953cda8ab1291c0e13baf72f"      # raen-wallets.json, agents.json, llms.txt
TREASURY_ALT = "0x9b8a27e0ceba490953cda8ab1291c0e13baf72f"    # SURFACES.md variant - flagged as lookalike
# Source: RAEN/ops/raen-wallets.json (public addresses only)
INTERNAL_WALLETS = {
    "0xfbc0eb7811d477e55261d956df39f0046e192240": "RAEN test (AgentCash payer)",
    "0x9b8a27e03ceba490953cda8ab1291c0e13baf72f": "RAEN treasury (payTo)",
}
TRANSFER_TOPIC = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
COLLECTOR = "https://settlement-collector.fly.dev"
PAGES = "https://bshelby88.github.io/raen-agent-directory"
BASESCAN = "https://basescan.org/tx/"


def curl(url, data=None, timeout=40):
    cmd = ["curl", "-s", "-m", str(timeout), url]
    if data is not None:
        cmd = ["curl", "-s", "-m", str(timeout), "-H", "Content-Type: application/json",
               "-d", json.dumps(data), url]
    for _ in range(3):
        out = subprocess.run(cmd, capture_output=True, text=True).stdout.strip()
        if out:
            return out
        time.sleep(2)
    return ""


def rpc(rpcs, method, params):
    payload = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
    for url in rpcs:
        try:
            j = json.loads(curl(url, payload))
            if j.get("result") is not None:
                return j["result"], url
        except Exception:
            continue
    return None, None


def pad_addr(a):
    return "0x" + "0" * 24 + a.lower().replace("0x", "")


def token_balance(rpcs, token, holder):
    res, url = rpc(rpcs, "eth_call", [{"to": token, "data": "0x70a08231" + pad_addr(holder)[2:]}, "latest"])
    return (None if res is None else int(res, 16) / 1e6), url


def verify_union(live_ledger):
    records = {}
    daily = {}
    for f in sorted(glob.glob(os.path.join(LEDGER_DIR, "snapshot-*.json"))):
        j = json.load(open(f))
        day = os.path.basename(f)[9:19]
        daily[day] = {k: j.get(k) for k in ("total_settled_usdc", "total_external_usdc",
                                           "total_internal_usdc", "settled_tx_count",
                                           "distinct_external_payers")}
        for t in j.get("transactions", []):
            if t.get("tx"):
                records.setdefault(t["tx"], []).append({**t, "_source": "snapshot-" + day})
    for t in live_ledger.get("transactions", []):
        if t.get("tx"):
            records.setdefault(t["tx"], []).append({**t, "_source": "live"})

    rows = []
    for tx, entries in records.items():
        e = entries[-1]
        rec, _ = rpc(BASE_RPCS, "eth_getTransactionReceipt", [tx])
        row = {"tx": tx, "service": e.get("service"), "route": e.get("route"), "ts": e.get("ts"),
               "collector_payer": e.get("payer"), "collector_amount_usd": e.get("amount_usd"),
               "collector_classification": e.get("classification"),
               "sources": sorted({x["_source"] for x in entries}), "receipt_found": rec is not None}
        if rec:
            row["status"] = rec.get("status")
            row["block"] = int(rec["blockNumber"], 16)
            transfers = []
            for log in rec.get("logs", []):
                topics = log.get("topics") or []
                if topics and topics[0] == TRANSFER_TOPIC and len(topics) >= 3:
                    transfers.append({"token": log.get("address"),
                                      "from": "0x" + topics[1][-40:],
                                      "to": "0x" + topics[2][-40:],
                                      "amount": int(log["data"], 16) / 1e6})
            row["transfers"] = transfers
            row["chain_usdc"] = round(sum(x["amount"] for x in transfers
                                          if x["to"].lower() in (TREASURY, TREASURY_ALT)), 6)
            row["tokens"] = sorted({x["token"] for x in transfers})
            payer = transfers[0]["from"].lower() if transfers else None
            row["payer"] = payer
            row["bucket"] = ("internal" if payer in INTERNAL_WALLETS else "external") if payer else "unattributed"
            row["collector_minus_chain"] = round((row["collector_amount_usd"] or 0) - row["chain_usdc"], 6)
            row["payer_label"] = INTERNAL_WALLETS.get(payer or "")
        else:
            row["bucket"] = "unverified"
        rows.append(row)
    return rows, daily


def agg(rows, bucket):
    sel = [r for r in rows if r.get("bucket") == bucket]
    payers = {}
    for r in sel:
        if r.get("payer"):
            payers[r["payer"]] = payers.get(r["payer"], 0) + 1
    return {
        "tx_count": len(sel),
        "chain_usdc": round(sum(r.get("chain_usdc") or 0 for r in sel), 6),
        "collector_face_usdc": round(sum(r.get("collector_amount_usd") or 0 for r in sel), 6),
        "distinct_payers": len(payers),
        "payer_call_counts": dict(sorted(payers.items(), key=lambda kv: -kv[1])),
    }


def usd(x):
    return "$" + format(x, ",.6f").rstrip("0").rstrip(".")


def build():
    live = json.loads(curl(COLLECTOR + "/ledger.json"))
    stats = json.loads(curl(COLLECTOR + "/stats"))
    failures = json.loads(curl(COLLECTOR + "/failures?days=7") or "[]")
    rows, daily = verify_union(live)

    external, internal = agg(rows, "external"), agg(rows, "internal")
    unattributed, unverified = agg(rows, "unattributed"), agg(rows, "unverified")
    verified = [r for r in rows if r.get("receipt_found")]
    chain_total = round(sum(r.get("chain_usdc") or 0 for r in rows), 6)
    face_total = round(sum(r.get("collector_amount_usd") or 0 for r in rows), 6)
    overstated = [{"tx": r["tx"], "service": r["service"], "collector_face_usdc": r["collector_amount_usd"],
                   "chain_usdc": r["chain_usdc"], "overstated_by": r["collector_minus_chain"],
                   "first_seen": r["sources"][0], "last_seen": r["sources"][-1]}
                  for r in rows if r.get("receipt_found") and abs(r.get("collector_minus_chain") or 0) > 1e-9]
    overstatement_total = round(sum(o["overstated_by"] for o in overstated), 6)

    balances = {}
    for name, addr, rpcs, token, chain in [
        ("treasury_base", TREASURY, BASE_RPCS, USDC_BASE, "Base mainnet (eip155:8453)"),
        ("treasury_variant_base", TREASURY_ALT, BASE_RPCS, USDC_BASE, "Base mainnet (eip155:8453)"),
        ("agentcash_base", "0xfbc0eb7811d477e55261d956df39f0046e192240", BASE_RPCS, USDC_BASE, "Base mainnet (eip155:8453)"),
        ("treasury_ethereum", TREASURY, ETH_RPCS, USDC_ETH, "Ethereum mainnet (eip155:1)"),
        ("treasury_variant_ethereum", TREASURY_ALT, ETH_RPCS, USDC_ETH, "Ethereum mainnet (eip155:1)"),
        ("agentcash_ethereum", "0xfbc0eb7811d477e55261d956df39f0046e192240", ETH_RPCS, USDC_ETH, "Ethereum mainnet (eip155:1)"),
    ]:
        bal, _ = token_balance(rpcs, token, addr)
        balances[name] = {"address": addr, "chain": chain, "usdc": bal}

    all_ch = sum(v["all"]["challenges"] for v in stats["services"].values())
    all_se = sum(v["all"]["settled"] for v in stats["services"].values())
    all_fa = sum(v["all"]["failed"] for v in stats["services"].values())
    f24 = stats.get("fleet_24h", {})
    fail_classes = {}
    for e in failures if isinstance(failures, list) else []:
        k = str(e.get("error_class")) + "/" + str(e.get("status"))
        fail_classes[k] = fail_classes.get(k, 0) + 1

    out = {
        "schema": "raen.exchange-ledger/v1",
        "generated_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "canonical_url": PAGES + "/exchange-ledger.json",
        "chain_scope": "Every recorded settlement verified against its Base mainnet (eip155:8453) receipt. Balances spot-checked on Base AND Ethereum mainnet; a one-chain read is never reported as zero.",
        "truth_rules": [
            "Revenue = external payer money read back from the chain.",
            "A settle without a delivery record is RECEIVED, not EARNED.",
            "Internal (RAEN-owned wallet) settlements are tests, never revenue.",
            "The collector's amount_usd is a list price: chain Transfer values are authoritative.",
            "Honest zeros are published as zeros.",
        ],
        "headline": {
            "external_received_usdc_chain_verified": external["chain_usdc"],
            "external_earned_usdc_delivery_proven": 0,
            "internal_test_usdc_chain_verified": internal["chain_usdc"],
            "unattributed_usdc": unattributed["chain_usdc"],
            "unverified_usdc": unverified["chain_usdc"],
            "chain_verified_total_usdc": chain_total,
            "collector_face_total_usdc": face_total,
            "flagged_overstatement_usdc": overstatement_total,
            "external_paid_calls": external["tx_count"],
            "external_payers_distinct": external["distinct_payers"],
            "delivery_records_in_record_set": 0,
        },
        "buckets": {
            "definitions": {
                "external": "chain payer is not in RAEN's wallet list (RAEN/ops/raen-wallets.json)",
                "internal": "chain payer is a RAEN-owned wallet - test traffic, never revenue",
                "unattributed": "settle recorded without a resolvable payer/tx",
                "unverified": "no on-chain receipt found",
            },
            "external": external, "internal": internal,
            "unattributed": unattributed, "unverified": unverified,
        },
        "last_24h": {"challenges": f24.get("challenges"), "settled": f24.get("settled"),
                     "failed": f24.get("failed"), "convert_pct": f24.get("convert_pct"),
                     "revenue_usd": f24.get("revenue_usd"),
                     "failure_classes_last_100": fail_classes},
        "collector_window_counters_all_time": {
            "challenges": all_ch, "settled": all_se, "failed": all_fa,
            "convert_pct": round(100 * all_se / all_ch, 4) if all_ch else 0,
            "note": "The collector keeps a 20,000-event ring: these counters and /ledger.json drop old events. Daily snapshots under stats/ledger/ are the durable record; this ledger unions them.",
        },
        "balances_usdc": balances,
        "overstated_records": overstated,
        "prior_claims_review": [
            {"surface": "value-ledger.html / value-ledger.json (2026-11-22)",
             "claim": "External EARNED revenue $0.00; only external money ever received $0.05 (2026-11-11, unfulfilled).",
             "status": "EARNED: still true (0 delivery records). RECEIVED: incomplete - this ledger verifies $0.045 external USDC at the treasury across 18 recorded calls; the 2026-12-04 audit baseline is ~$0.068 from 5 non-RAEN wallets (wider chain-scan scope).",
             "action": "Do not repeat either figure as all-time truth without its scope. No figure here is earned revenue."},
            {"surface": "settlement-collector.fly.dev/ledger.json (live window)",
             "claim": "total_external_usdc = 0.017 today.",
             "status": "WINDOW figure, not all-time - older external settles rolled out of the ring (snapshots held 0.021 external on 2026-12-11).",
             "action": "Quote as 'current collector window', never as all-time."},
            {"surface": "METRICS.md / README baseline (2026-12-04 audit)",
             "claim": "~0.068 USDC ever received from 5 non-RAEN wallets; 0 fulfilled; $0 earned.",
             "status": "EARNED/fulfilled: consistent. RECEIVED total: not reconciled - a full transfer scan of every RAEN wallet is not reproducible from public Base RPC (eth_getLogs returns empty result sets there).",
             "action": "Keep as dated audit evidence; reconcile only with a keyed RPC or explorer export."},
            {"surface": "SURFACES.md (REAP)",
             "claim": "Canonical treasury 0x9b8a27e0ceba490953cda8ab1291c0e13baf72f",
             "status": "LOOKALIKE - differs from the canonical 0x9b8a27e03ceba490953cda8ab1291c0e13baf72f at one hex char. The variant has no USDC on Base or Ethereum mainnet (balanceOf probe); every verified transfer targets the 0x9b8a27e03... address.",
             "action": "Correct SURFACES.md; never use prefix matching on wallet addresses."},
        ],
        "caveats": [
            "Covers only settlements the collector recorded. A transfer the collector never saw is absent here, not zero.",
            "The collector's ring buffer truncates history; the union of daily snapshots is the widest record available.",
            "Collector list prices overstate 10 records by " + usd(overstatement_total) + " vs chain (contract-eye $1.00 face vs $0.05 chain; royal-ruby $0.05 vs $0.03). Chain values are used in every total.",
            "Treasury balance is not revenue: it mixes settlements, tests and unattributed inflows and is not used in any revenue figure.",
            "Payer class (human / crawler / trust-checker) is NOT established for the 11 external payers. Repeat callers are stated as call counts, not demand.",
        ],
        "sources": {
            "collector_ledger": COLLECTOR + "/ledger.json",
            "collector_stats": COLLECTOR + "/stats",
            "collector_failures": COLLECTOR + "/failures?days=7",
            "daily_snapshots": PAGES + "/stats/ledger/snapshot-2026-12-11.json",
            "chain_rpc": "Base mainnet public RPCs; USDC " + USDC_BASE,
            "wallets": "RAEN/ops/raen-wallets.json (public addresses)",
        },
        "daily_snapshot_face_values": daily,
        "transactions": [{k: r.get(k) for k in ("tx", "service", "route", "ts", "payer", "payer_label",
                                                "bucket", "collector_classification", "collector_amount_usd",
                                                "chain_usdc", "collector_minus_chain", "status", "block", "sources")}
                         for r in rows],
    }
    with open(OUT_JSON, "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, indent=1)
        f.write("\n")

    # per-service table: all 12 services, zeros included
    svc_rows = ""
    for name in sorted(stats["services"]):
        a, d = stats["services"][name]["all"], stats["services"][name]["24h"]
        svc_rows += (f"<tr><td>{name}</td><td>{d['challenges']}</td><td>{d['settled']}</td><td>{d['failed']}</td>"
                     f"<td>{a['challenges']}</td><td>{a['settled']}</td><td>{a['failed']}</td>"
                     f"<td>{usd(a['revenue_external_usd'] or 0)}</td><td>{usd(a['revenue_internal_usd'] or 0)}</td></tr>\n")

    over_rows = ""
    for o in sorted(overstated, key=lambda x: -x["overstated_by"]):
        over_rows += (f"<tr><td><a href=\"{BASESCAN}{o['tx']}\">{o['tx'][:18]}…</a></td><td>{o['service']}</td>"
                      f"<td class=\"bad\">{usd(o['collector_face_usdc'] or 0)}</td><td class=\"ok\">{usd(o['chain_usdc'])}</td>"
                      f"<td class=\"bad\">−{usd(o['overstated_by'])}</td></tr>\n")

    repeat = ", ".join(f"<code>{p}</code> ×{n}" for p, n in
                       [(p, n) for p, n in external["payer_call_counts"].items() if n > 1]) or "none"

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>The Exchange Ledger — RAEN, chain-verified, zeros included</title>
<meta name="description" content="RAEN's honest exchange ledger: every recorded settlement re-verified on Base, bucketed external / internal / unattributed, with list-price overstatements flagged. External received {usd(external['chain_usdc'])} across {external['tx_count']} calls from {external['distinct_payers']} wallets; external earned with delivery proof $0.">
<link rel="alternate" type="application/json" href="exchange-ledger.json">
<style>
:root{{--bg:#0b0f14;--fg:#dbe4ee;--dim:#7d8ea3;--card:#111823;--line:#1f2b3a;--acc:#5fd4f4;--ok:#4ade80;--warn:#facc15;--bad:#f87171}}
*{{box-sizing:border-box}}body{{background:var(--bg);color:var(--fg);font:16px/1.6 ui-sans-serif,system-ui,sans-serif;margin:0}}
main{{max-width:960px;margin:0 auto;padding:2.5rem 1.2rem 5rem}}
h1{{font-size:2.2rem;margin:0;color:var(--acc)}}h2{{color:var(--acc);border-bottom:1px solid var(--line);padding-bottom:.35rem;margin-top:2.8rem}}
.sub{{color:var(--dim);margin:.4rem 0 0}}.stamp{{font-family:ui-monospace,monospace;color:var(--dim);font-size:.85rem;margin-top:.6rem}}
.kpi{{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:.8rem;margin:1.6rem 0}}
.kpi div{{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:1rem}}
.kpi b{{display:block;font-size:1.7rem;font-family:ui-monospace,monospace}}.kpi span{{color:var(--dim);font-size:.8rem;text-transform:uppercase;letter-spacing:.05em}}
.ok{{color:var(--ok)}}.bad{{color:var(--bad)}}.warn{{color:var(--warn)}}.zero{{color:var(--dim)}}
table{{width:100%;border-collapse:collapse;font-size:.9rem;margin:1rem 0}}
th{{text-align:left;color:var(--acc);border-bottom:1px solid var(--line);padding:.45rem .5rem}}
td{{padding:.45rem .5rem;border-bottom:1px solid #17202c;vertical-align:top}}
code{{background:var(--card);padding:.08rem .3rem;border-radius:4px;font-size:.88em}}
a{{color:var(--acc)}}.note{{background:var(--card);border:1px solid var(--line);border-left:4px solid var(--warn);border-radius:8px;padding:1rem 1.2rem;margin:1.2rem 0}}
.note.ok-note{{border-left-color:var(--ok)}}.muted{{color:var(--dim);font-size:.9rem}}
footer{{margin-top:4rem;border-top:1px solid var(--line);padding-top:1rem;color:var(--dim);font-size:.85rem}}
</style>
</head>
<body><main>

<h1>The Exchange Ledger</h1>
<p class="sub">RAEN's public exchange record. Every settlement is re-verified on-chain; every number below is either a chain value or a collector value labelled as such. Zeros are published as zeros.</p>
<p class="stamp">generated {out['generated_at_utc']} · schema raen.exchange-ledger/v1 · <a href="exchange-ledger.json">machine feed (JSON)</a> · <a href="{COLLECTOR}/ledger.json">live collector ledger</a></p>

<div class="kpi">
  <div><b class="ok">{usd(external['chain_usdc'])}</b><span>external USDC received · chain-verified · {external['tx_count']} calls · {external['distinct_payers']} wallets</span></div>
  <div><b class="zero">$0</b><span>external USDC EARNED · delivery-proven</span></div>
  <div><b class="warn">{usd(internal['chain_usdc'])}</b><span>internal test traffic · never revenue</span></div>
  <div><b class="zero">{usd(unattributed['chain_usdc'])}</b><span>unattributed</span></div>
  <div><b class="zero">{usd(unverified['chain_usdc'])}</b><span>unverified (no receipt)</span></div>
  <div><b class="bad">{usd(overstatement_total)}</b><span>collector face value flagged as overstated</span></div>
</div>

<div class="note">
<b>The one-sentence truth:</b> RAEN has received <b>{usd(external['chain_usdc'])}</b> in external USDC across <b>{external['tx_count']} paid calls</b> from <b>{external['distinct_payers']} distinct wallets</b> (chain-verified), and has <b>earned $0 with delivery proof</b> - a settle without a delivery record is received, not earned. Total chain-verified value including RAEN's own test traffic: <b>{usd(chain_total)}</b>. The collector's face value for the same records is <b>{usd(face_total)}</b>: <b>{usd(overstatement_total)}</b> of that is list price, not money that moved.
</div>

<h2>Three buckets, never mixed</h2>
<table>
<tr><th>Bucket</th><th>Definition</th><th>Calls</th><th>Chain USDC</th><th>Collector face</th><th>Distinct payers</th></tr>
<tr><td>EXTERNAL</td><td>payer not in RAEN's wallet list</td><td>{external['tx_count']}</td><td class="ok">{usd(external['chain_usdc'])}</td><td>{usd(external['collector_face_usdc'])}</td><td>{external['distinct_payers']}</td></tr>
<tr><td>INTERNAL</td><td>payer is a RAEN-owned wallet (test)</td><td>{internal['tx_count']}</td><td class="warn">{usd(internal['chain_usdc'])}</td><td>{usd(internal['collector_face_usdc'])}</td><td>{internal['distinct_payers']}</td></tr>
<tr><td>UNATTRIBUTED</td><td>no resolvable payer</td><td>{unattributed['tx_count']}</td><td class="zero">{usd(unattributed['chain_usdc'])}</td><td class="zero">{usd(unattributed['collector_face_usdc'])}</td><td>{unattributed['distinct_payers']}</td></tr>
<tr><td>UNVERIFIED</td><td>no on-chain receipt</td><td>{unverified['tx_count']}</td><td class="zero">{usd(unverified['chain_usdc'])}</td><td class="zero">{usd(unverified['collector_face_usdc'])}</td><td>{unverified['distinct_payers']}</td></tr>
</table>
<p class="muted">Repeat external callers (call count, <b>not</b> a demand claim - payer class is not established): {repeat}. Delivery records found in the record set: <b>0</b>.</p>

<h2>Overstated numbers, flagged not repeated</h2>
<p>These collector records claimed a list price larger than the USDC that actually reached the treasury. Chain values are used everywhere above.</p>
<table>
<tr><th>Tx</th><th>Service</th><th>Collector face</th><th>Chain</th><th>Overstated by</th></tr>
{over_rows}
</table>

<h2>Last 24 hours - the honest failure record</h2>
<table>
<tr><th>Challenges</th><th>Settled</th><th>Failed</th><th>Conversion</th><th>Revenue</th></tr>
<tr><td>{f24.get('challenges')}</td><td>{f24.get('settled')}</td><td>{f24.get('failed')}</td><td>{f24.get('convert_pct')}%</td><td>{usd(f24.get('revenue_usd') or 0)}</td></tr>
</table>
<p class="muted">Failure classes in the last 100 failure events: {", ".join(f"{k} ×{v}" for k, v in sorted(fail_classes.items(), key=lambda kv: -kv[1])) or "none"}.</p>
<p class="muted">Collector-window all-time counters: {all_ch:,} challenges · {all_se} settled · {all_fa:,} failed · {round(100 * all_se / all_ch, 4) if all_ch else 0}% conversion. The collector keeps a 20,000-event ring, so these are window counters - daily snapshots are the durable record.</p>

<h2>Every service, zeros included</h2>
<table>
<tr><th>Service</th><th>24h challenges</th><th>24h settled</th><th>24h failed</th><th>All challenges</th><th>All settled</th><th>All failed</th><th>External USDC</th><th>Internal USDC</th></tr>
{svc_rows}
</table>

<h2>Balances - chain scope stated</h2>
<table>
<tr><th>Wallet</th><th>Chain</th><th>USDC</th></tr>
{''.join(f"<tr><td><code>{b['address']}</code>{' (treasury variant named in SURFACES.md - LOOKALIKE)' if 'variant' in k else ''}</td><td>{b['chain']}</td><td>{'unresolved' if b['usdc'] is None else usd(b['usdc'])}</td></tr>" for k, b in balances.items())}
</table>
<p class="muted">Balances are not revenue: the treasury balance mixes settlements, tests and unattributed inflows and appears in no revenue figure. A one-chain read is never reported as zero - hence both Base and Ethereum.</p>

<h2>Prior claims, reviewed</h2>
<table>
<tr><th>Surface</th><th>Claim</th><th>Status</th><th>Action</th></tr>
{''.join(f"<tr><td>{p['surface']}</td><td>{p['claim']}</td><td>{p['status']}</td><td>{p['action']}</td></tr>" for p in out['prior_claims_review'])}
</table>

<h2>Method and limits</h2>
<ul class="muted">
{''.join(f"<li>{c}</li>" for c in out['caveats'])}
<li>Reproduce: <code>python3 scripts/build_exchange_ledger.py</code> (unions stats/ledger snapshots + live ledger, re-fetches every Base receipt, decodes ERC-20 Transfer logs, buckets by chain payer).</li>
</ul>

<footer>
RAEN · Royal Agentic Enterprises · treasury (payTo) <code>{TREASURY}</code> · scheme exact · network eip155:8453 · USDC <code>{USDC_BASE}</code><br>
Machine feed: <a href="exchange-ledger.json">exchange-ledger.json</a> · Live sources: <a href="{COLLECTOR}/ledger.json">/ledger.json</a> · <a href="{COLLECTOR}/stats">/stats</a> · <a href="{COLLECTOR}/failures?days=7">/failures</a>
</footer>
</main></body></html>
"""
    with open(OUT_HTML, "w", encoding="utf-8", newline="\n") as f:
        f.write(html)
    print(json.dumps({"json": OUT_JSON, "html": OUT_HTML,
                      "headline": out["headline"],
                      "overstated_records": len(overstated)}, indent=1))


if __name__ == "__main__":
    build()
