#!/usr/bin/env python3
"""build_from_kit.py - regenerate the RAEN Tool Finder directory from the canonical kit.

Source of truth: ../../ops/growth/machine-buyer-kit/kit.json
  (written by machine-buyer-kit.py; every price_usdc is a raw HTTP 402 amount
   probed live on Base mainnet).
Cross-check: ../../raen-mcp/src/http.js TOOL_PRICES_USD must equal the kit's
  raen-mcp-gateway prices (checked whenever that file is present).

Writes:
  index.html  - the JS block between the BEGIN/END markers (KIT_META, SERVICES, GATEWAY_TOOLS)
                  plus the {{KIT_*}} / {{GATEWAY_TOOL_COUNT}} tokens.
  agents.json - full file.
  llms.txt    - full file.

Services advertised elsewhere but absent from kit.json are listed with
price_usdc: null and price/note "not in kit (no verified price)" - never an
invented number.

Usage:
  python3 build_from_kit.py                  # rewrite index.html, agents.json, llms.txt
  python3 build_from_kit.py --check          # exit 1 if any output is stale (today's date)
  python3 build_from_kit.py --date 2026-12-26
  python3 build_from_kit.py --kit /path/to/kit.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
INDEX_HTML = HERE / "index.html"
AGENTS_JSON = HERE / "agents.json"
LLMS_TXT = HERE / "llms.txt"
KIT_REL = Path("../../ops/growth/machine-buyer-kit/kit.json")
MCP_HTTP_JS = Path("../../raen-mcp/src/http.js")
KIT_LABEL = "RAEN/ops/growth/machine-buyer-kit/kit.json"
NOT_IN_KIT = "not in kit (no verified price)"

BEGIN_MARK = "// BEGIN GENERATED TOOL-FINDER SERVICES (build_from_kit.py)"
END_MARK = "// END GENERATED TOOL-FINDER SERVICES"

GATEWAY_SERVICE = "raen-mcp-gateway"
GATEWAY_ENDPOINT = "https://raen-mcp-gateway.fly.dev/mcp"
GATEWAY_REGISTRY_ID = "io.github.bshelby88/raen-mcp"
TOOL_ORDER = [
    "raen_law_lookup",
    "raen_ticker_analysis",
    "raen_dispute_letter",
    "raen_image_generate",
    "raen_contract_analysis",
]

KEY_BY_SKU = {
    ("royal-ruby", "ping"): "documents",
    ("royal-ruby", "law-lookup"): "legal",
    ("contract-eye", "analyze-contract"): "code",
    ("sentry-forge", "dispute-pack"): "code",
    ("dispute-forge", "dispute-pack"): "legal",
    ("nanobanana", "generate-image"): "media",
    ("briefsnap", "summarize"): "media",
}

BLURBS = {
    ("royal-ruby", "ping"): "Royal Ruby entry point and the cheapest liveness check in the x402 ecosystem: /api/ping returns status, the current Base block, latency and the manifest URL. The flagship document/letter task route is not in kit.json (no verified price) — probe its 402 challenge before paying.",
    ("royal-ruby", "law-lookup"): "US federal and state consumer-protection law citations (FCRA / FDCPA / TILA / state UDAP) with formal citations and plain-English summaries. Information only — not legal advice.",
    ("contract-eye", "analyze-contract"): "Contract and agreement risk analysis before you sign: risk score, flagged clauses with severity, explanation and suggested edits.",
    ("sentry-forge", "dispute-pack"): "Turn a third-party debt-collection notice into an 8-file review-ready validation and complaint pack.",
    ("dispute-forge", "dispute-pack"): "FCRA-compliant dispute letter and on-chain certificate on Base.",
    ("nanobanana", "generate-image"): "AI image generation from a text prompt (bulk tier available).",
    ("briefsnap", "summarize"): "Summarize a document or text in bullets, paragraph or executive format.",
}

GATEWAY_BLURBS = {
    "raen_law_lookup": "Look up US federal and state consumer-protection law citations (FCRA / FDCPA / TILA / state UDAP).",
    "raen_ticker_analysis": "Ticker and market analysis via the RAEN MCP gateway.",
    "raen_dispute_letter": "Draft an FCRA dispute letter.",
    "raen_image_generate": "Generate an AI image from a text prompt.",
    "raen_contract_analysis": "Analyze a contract for risky, one-sided or unusual clauses.",
}

# Advertised elsewhere in the RAEN directory but absent from kit.json, so no
# verified price exists. Kept visible as price_usdc: null instead of a guessed number.
UNVERIFIED = [
    {"key": "data", "service": "nft-alpha", "url": "https://nft-alpha-x402.fly.dev", "blurb": "NFT market analytics and alpha signals."},
    {"key": "data", "service": "tradingagents", "url": "https://tradingagents-x402.fly.dev", "blurb": "Ticker & market agent analysis."},
    {"key": "data", "service": "staci-tradingagents", "url": "https://staci-tradingagents.fly.dev", "blurb": "Trading agent service (bare host)."},
    {"key": "workflows", "service": "escrow", "url": "https://escrow-x402.fly.dev", "blurb": "Escrow-shaped workflows with on-chain settlement."},
    {"key": "workflows", "service": "vault-pro", "url": "https://vault-pro-x402.fly.dev", "blurb": "Secret and vault operations service."},
    {"key": "workflows", "service": "dispatch", "url": "https://dispatch-x402.fly.dev", "blurb": "Task dispatch and orchestration across agents."},
    {"key": "legal", "service": "dispute-forge-worker", "url": "https://dispute-forge-worker.raen.workers.dev", "blurb": "dispute-forge on Cloudflare Workers — FCRA dispute letter + certificate."},
]

FREE_TOOLS = {
    "playground": "https://x402-playground.fly.dev/",
    "decoder": "https://x402-decoder.vercel.app",
    "cookbook": "https://github.com/bshelby88/x402-cookbook",
    "law_pages": "https://raen-law-pages.vercel.app",
    "llms_txt": "https://bshelby88.github.io/raen-agent-directory/llms.txt",
    "first_call_free": "https://bshelby88.github.io/raen-first-call-free/",
    "udap_explorer": "https://raen-udap-explorer.vercel.app",
}


def find_kit() -> Path:
    override = os.environ.get("RAEN_KIT_JSON")
    if override:
        return Path(override).resolve()
    return (HERE / KIT_REL).resolve()


def load_kit(path: Path | None = None):
    path = Path(path) if path else find_kit()
    raw = path.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    kit = json.loads(raw.decode("utf-8"))
    if "entries" not in kit:
        raise SystemExit(f"{path} has no 'entries' array")
    return kit, sha


def fmt_usd(v: float) -> str:
    """$0.001 / $0.005 / $0.01 / $1.00 / $5.00 (at least 2 decimals, never rounds to $0.00)."""
    s = f"{v:.6f}".rstrip("0")
    if s.endswith("."):
        s += "00"
    elif len(s.split(".")[1]) == 1:
        s += "0"
    return "$" + s


def base_url(url: str) -> str:
    p = urlsplit(url)
    return f"{p.scheme}://{p.netloc}"


def kit_rows(kit: dict):
    rows = []
    seen = set()
    for e in kit["entries"]:
        key = (e["service"], e["sku"])
        if key in seen:
            raise SystemExit(f"duplicate kit entry for service/sku {key}")
        seen.add(key)
        rows.append({
            "service": e["service"],
            "sku": e["sku"],
            "method": e.get("method", "POST"),
            "route": e["route"],
            "price_usdc": e["price_usdc"],
        })
    if not rows:
        raise SystemExit("kit.json has no entries")
    rows.sort(key=lambda r: (r["price_usdc"], r["service"], r["sku"]))
    return rows


def build_services(rows):
    services = []
    for r in rows:
        if r["service"] == GATEWAY_SERVICE:
            continue
        key = KEY_BY_SKU.get((r["service"], r["sku"]))
        if key is None:
            raise SystemExit(f"no tool-finder category mapping for {r['service']}/{r['sku']}")
        services.append({
            "key": key,
            "service": r["service"],
            "sku": r["sku"],
            "name": f"{r['service']} · {r['sku']}",
            "url": base_url(r["route"]),
            "route": r["route"],
            "price": f"{fmt_usd(r['price_usdc'])}/call",
            "price_usdc": r["price_usdc"],
            "blurb": BLURBS[(r["service"], r["sku"])],
        })
    for u in sorted(UNVERIFIED, key=lambda x: (x["key"], x["service"])):
        services.append({
            "key": u["key"],
            "service": u["service"],
            "sku": None,
            "name": u["service"],
            "url": u["url"],
            "route": u["url"],
            "price": NOT_IN_KIT,
            "price_usdc": None,
            "blurb": u["blurb"],
        })
    return services


def verify_tool_prices(gateway_entries: dict):
    path = MCP_HTTP_JS.resolve()
    if not path.is_file():
        return
    text = path.read_text(encoding="utf-8")
    m = re.search(r"TOOL_PRICES_USD\s*=\s*\{(.*?)\};", text, re.S)
    if not m:
        raise SystemExit(f"TOOL_PRICES_USD not found in {path}")
    declared = {k: float(v) for k, v in re.findall(r"(\w+)\s*:\s*([0-9.]+)", m.group(1))}
    from_kit = {k: e["price_usdc"] for k, e in gateway_entries.items()}
    if declared != from_kit:
        raise SystemExit(f"gateway prices differ: kit.json={from_kit} http.js TOOL_PRICES_USD={declared}")


def build_tools(kit: dict):
    gw = [e for e in kit["entries"] if e["service"] == GATEWAY_SERVICE]
    by_name = {e["sku"]: e for e in gw}
    if set(by_name) != set(TOOL_ORDER):
        raise SystemExit(f"gateway tools in kit.json {sorted(by_name)} != expected {sorted(TOOL_ORDER)}")
    verify_tool_prices(by_name)
    tools = []
    for name in TOOL_ORDER:
        e = by_name[name]
        tools.append({
            "name": name,
            "price_usdc": e["price_usdc"],
            "price": f"{fmt_usd(e['price_usdc'])}/call",
            "endpoint": GATEWAY_ENDPOINT,
            "blurb": GATEWAY_BLURBS[name],
        })
    return tools


def build_meta(kit: dict, sha: str, rows, tools, build_date: str) -> dict:
    return {
        "source": KIT_LABEL,
        "sha256": sha,
        "data_date": kit["generated_at"],
        "data_date_day": kit["generated_at"][:10],
        "generated": build_date,
        "network": kit["network"],
        "payTo": kit["payTo"],
        "price_usd_min": rows[0]["price_usdc"],
        "price_usd_max": rows[-1]["price_usdc"],
        "not_in_kit": NOT_IN_KIT,
        "gateway_endpoint": GATEWAY_ENDPOINT,
        "gateway_registry_id": GATEWAY_REGISTRY_ID,
    }


def render_block(services, tools, meta: dict) -> str:
    header = [
        BEGIN_MARK,
        f"// source: {KIT_LABEL}",
        f"// sha256: {meta['sha256']}",
        f"// data date: {meta['data_date']} (kit.json generated_at)",
        f"// generation date: {meta['generated']}",
        "const KIT_META = " + json.dumps(meta, ensure_ascii=False) + ";",
    ]
    svc_entries = ["  " + json.dumps(s, ensure_ascii=False) for s in services]
    tool_entries = ["  " + json.dumps(t, ensure_ascii=False) for t in tools]
    lines = header + [
        "const SERVICES = [",
        ",\n".join(svc_entries),
        "];",
        "const GATEWAY_TOOLS = [",
        ",\n".join(tool_entries),
        "];",
        END_MARK,
    ]
    return "\n".join(lines)


def tokens(kit: dict, meta: dict) -> dict:
    kit_services = sorted({e["service"] for e in kit["entries"]})
    return {
        "{{KIT_SKU_COUNT}}": str(len(kit["entries"])),
        "{{KIT_SERVICE_COUNT}}": str(len(kit_services)),
        "{{KIT_UNVERIFIED_COUNT}}": str(len(UNVERIFIED)),
        "{{KIT_TOTAL_SERVICES}}": str(len(kit_services) + len(UNVERIFIED)),
        "{{KIT_PRICE_MIN}}": fmt_usd(meta["price_usd_min"]),
        "{{KIT_PRICE_MAX}}": fmt_usd(meta["price_usd_max"]),
        "{{KIT_DATA_DATE}}": meta["data_date_day"],
        "{{KIT_SHA256}}": meta["sha256"],
        "{{KIT_BUILD_DATE}}": meta["generated"],
        "{{GATEWAY_TOOL_COUNT}}": str(len(TOOL_ORDER)),
    }


def render_index(template: str, kit: dict, sha: str, build_date: str) -> str:
    rows = kit_rows(kit)
    services = build_services(rows)
    tools = build_tools(kit)
    meta = build_meta(kit, sha, rows, tools, build_date)
    block = render_block(services, tools, meta)
    pattern = re.compile(re.escape(BEGIN_MARK) + r".*?" + re.escape(END_MARK), re.S)
    if len(pattern.findall(template)) != 1:
        raise SystemExit("index.html must contain exactly one BEGIN/END generated marker block")
    out = pattern.sub(lambda _m: block, template)
    for tok, val in tokens(kit, meta).items():
        out = out.replace(tok, val)
    leftover = re.findall(r"\{\{[A-Z0-9_]+\}\}", out)
    if leftover:
        raise SystemExit(f"unreplaced tokens in index.html: {leftover}")
    return out


def build_agents(kit: dict, sha: str, meta: dict, tools) -> dict:
    order = []
    grouped = {}
    for e in kit["entries"]:
        if e["service"] not in grouped:
            grouped[e["service"]] = []
            order.append(e["service"])
        grouped[e["service"]].append(e)

    services = []
    for svc in order:
        entries = sorted(grouped[svc], key=lambda e: (e["price_usdc"], e["sku"]))
        endpoint = GATEWAY_ENDPOINT if svc == GATEWAY_SERVICE else base_url(entries[0]["route"])
        obj = {
            "name": svc,
            "endpoint": endpoint,
            "price_usdc_min": min(e["price_usdc"] for e in entries),
            "price_usdc_max": max(e["price_usdc"] for e in entries),
            "skus": [
                {
                    "sku": e["sku"],
                    "method": e.get("method", "POST"),
                    "route": e["route"],
                    "price_usdc": e["price_usdc"],
                }
                for e in entries
            ],
        }
        if svc == GATEWAY_SERVICE:
            obj["tier"] = "gateway"
        elif svc == "royal-ruby":
            obj["tier"] = "flagship"
        services.append(obj)

    for u in UNVERIFIED:
        services.append({
            "name": u["service"],
            "endpoint": u["url"],
            "price_usdc": None,
            "price_note": NOT_IN_KIT,
        })

    kit_service_count = len(order)
    total_services = kit_service_count + len(UNVERIFIED)
    description = (
        f"{total_services} x402 services on Base Mainnet: {len(kit['entries'])} priced SKUs across "
        f"{kit_service_count} services verified in kit.json (data date {meta['data_date_day']}; "
        f"{fmt_usd(meta['price_usd_min'])}–{fmt_usd(meta['price_usd_max'])} per call) plus "
        f"{len(UNVERIFIED)} services marked \"{NOT_IN_KIT}\", including a Bearer-gated MCP gateway "
        f"exposing {len(tools)} tools."
    )
    return {
        "_generated": {
            "generator": "build_from_kit.py",
            "source": KIT_LABEL,
            "sha256": sha,
            "kit_generated_at": kit["generated_at"],
            "data_date": meta["data_date_day"],
            "generated_on": meta["generated"],
            "note": f"Every price_usdc is the raw HTTP 402 amount from kit.json. Entries without a kit price carry price_usdc: null and price_note \"{NOT_IN_KIT}\".",
        },
        "name": "RAEN — Royal Agentic Enterprises",
        "url": "https://raen.royalruby.io",
        "description": description,
        "protocol": "x402",
        "network": "eip155:8453",
        "settlement_token": "USDC (0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913)",
        "payTo": kit["payTo"],
        "price_usd_range": {
            "min": meta["price_usd_min"],
            "max": meta["price_usd_max"],
            "observed_machine_payer_band": kit["price_band"]["observed_machine_payer_band_usd"],
        },
        "mcp_gateway": {
            "endpoint": GATEWAY_ENDPOINT,
            "auth": "Bearer token required",
            "registry_id": GATEWAY_REGISTRY_ID,
            "tools": list(TOOL_ORDER),
            "tools_priced": [{"name": t["name"], "price_usdc": t["price_usdc"]} for t in tools],
        },
        "services": services,
        "how_to_pay": "POST your request; read the HTTP 402 'payment-required' header, pay accepts[].maxAmountRequired USDC to payTo on Base, retry with an X-PAYMENT header.",
        "free_tools": dict(FREE_TOOLS),
    }


def render_llms(kit: dict, sha: str, meta: dict, rows, tools) -> str:
    kit_services = sorted({e["service"] for e in kit["entries"]})
    total_services = len(kit_services) + len(UNVERIFIED)
    lines = [
        "# RAEN — Royal Agentic Enterprises",
        "",
        f"<!-- Generated by build_from_kit.py from {KIT_LABEL} | sha256: {sha} | data date: {meta['data_date']} (kit.json generated_at) | generation date: {meta['generated']} -->",
        "",
        f"> {total_services} x402 services on Base Mainnet: {len(rows)} priced SKUs across {len(kit_services)} services verified in kit.json (data date {meta['data_date_day']}; {fmt_usd(meta['price_usd_min'])}–{fmt_usd(meta['price_usd_max'])} per call) plus {len(UNVERIFIED)} services marked \"{NOT_IN_KIT}\", including a Bearer-gated MCP gateway exposing {len(tools)} tools. Every priced service returns a standards-compliant HTTP 402 payment challenge (EIP-3009 / x402 scheme `exact`, network `eip155:8453`, USDC).",
        "",
        "## Company",
        "- Agent identity: ERC-8004 registration for the MCP gateway (agentId 1178050) plus the agent-NFT model notes at https://bshelby88.github.io/raen-agent-directory/agent.html (no RAEN agent NFT deployed).",
        "- [RAEN Blog](https://raen.royalruby.io): essays on agentic commerce, the x402 protocol, and the 2014 heritage story (historic tx 53e24ff4).",
        "- [RAEN Law Pages](https://raen-law-pages.vercel.app): 36 plain-English statute pages. Free, machine-readable legal reference.",
        "",
        f"## Paid Services (x402, pay per call, {fmt_usd(meta['price_usd_min'])}–{fmt_usd(meta['price_usd_max'])}; prices from kit.json)",
    ]
    for r in rows:
        lines.append(f"- [{r['service']} · {r['sku']}]({r['route']}): {fmt_usd(r['price_usdc'])}/call — {r['method']} {r['route']}")

    lines += [
        "",
        "## Services not in kit (no verified price)",
    ]
    for u in UNVERIFIED:
        lines.append(f"- [{u['service']}]({u['url']}): {NOT_IN_KIT}. Probe the endpoint's 402 challenge for the current price.")

    lines += [
        "",
        "## MCP Gateway",
        f"- [raen-mcp-gateway]({GATEWAY_ENDPOINT}): MCP server (Bearer-gated). Tools: {', '.join(TOOL_ORDER)}. Listed on the MCP Registry as {GATEWAY_REGISTRY_ID}.",
        "- Per-tool prices (from kit.json; identical to TOOL_PRICES_USD in raen-mcp/src/http.js):",
    ]
    for t in tools:
        lines.append(f"  - {t['name']}: {t['price']}")

    lines += [
        "",
        "## Free Tools",
        "- [x402 Live Playground](https://x402-playground.fly.dev/): watch a real 402 challenge decoded live in your browser — no wallet needed.",
        "- [x402 Challenge Decoder](https://x402-decoder.vercel.app): paste a payment-required header, get the decoded accepts[] JSON.",
        "- [x402 Integration Cookbook](https://github.com/bshelby88/x402-cookbook): copy-paste client recipes for calling any RAEN service.",
        "- [First Call Free](https://bshelby88.github.io/raen-first-call-free/): a real 402 payment and a real on-chain refund — royal-ruby for net $0, one per new wallet per 30 days.",
        "- [State UDAP Explorer](https://raen-udap-explorer.vercel.app): plain-English guide to the 10 most-cited state UDAP statutes, with exact citations.",
        "",
        "## Reference",
        "- [Proof of Commerce](https://settlement-collector.fly.dev/proof): live settlement telemetry.",
        f"- PayTo for all services: {kit['payTo']} (Base, USDC).",
        f"- Price source: {KIT_LABEL} (sha256 {sha}, data date {meta['data_date_day']}, generation date {meta['generated']}). Prices are raw HTTP 402 amounts; a service missing from the kit is shown as \"{NOT_IN_KIT}\".",
    ]
    return "\n".join(lines) + "\n"


def render_agents(kit: dict, sha: str, build_date: str) -> str:
    rows = kit_rows(kit)
    tools = build_tools(kit)
    meta = build_meta(kit, sha, rows, tools, build_date)
    return json.dumps(build_agents(kit, sha, meta, tools), ensure_ascii=False, indent=2) + "\n"


def render_llms_file(kit: dict, sha: str, build_date: str) -> str:
    rows = kit_rows(kit)
    tools = build_tools(kit)
    meta = build_meta(kit, sha, rows, tools, build_date)
    return render_llms(kit, sha, meta, rows, tools)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Regenerate tool-finder index.html, agents.json and llms.txt from kit.json")
    ap.add_argument("--kit", default=None, help="path to kit.json (default: " + str(KIT_REL) + " relative to this dir)")
    ap.add_argument("--date", default=None, help="generation date YYYY-MM-DD (default: today)")
    ap.add_argument("--check", action="store_true", help="exit 1 if any output is not what the generator would write")
    args = ap.parse_args(argv)

    kit_path = Path(args.kit).resolve() if args.kit else find_kit()
    kit, sha = load_kit(kit_path)
    build_date = args.date or date.today().isoformat()

    template = INDEX_HTML.read_text(encoding="utf-8")
    outputs = {
        INDEX_HTML: render_index(template, kit, sha, build_date),
        AGENTS_JSON: render_agents(kit, sha, build_date),
        LLMS_TXT: render_llms_file(kit, sha, build_date),
    }

    if args.check:
        stale = [p for p, text in outputs.items() if p.read_text(encoding="utf-8") != text]
        if not stale:
            print(f"OK index.html, agents.json, llms.txt match kit.json (sha256 {sha}, {len(kit['entries'])} entries, generated {build_date})")
            return 0
        print("STALE: " + ", ".join(p.name for p in stale) + "; run python3 build_from_kit.py", file=sys.stderr)
        return 1

    for path, text in outputs.items():
        path.write_text(text, encoding="utf-8", newline="\n")
    print(f"Wrote index.html, agents.json, llms.txt from {KIT_LABEL} (sha256 {sha}, {len(kit['entries'])} kit entries, generated {build_date})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
