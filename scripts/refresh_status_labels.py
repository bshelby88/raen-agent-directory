#!/usr/bin/env python3
"""refresh_status_labels.py - remove stale RETIRED / "deploy rolling out" labels
from the generated static pages of the RAEN directory.

Truth source (probed live 2026-12-30, Base mainnet x402 402 challenges):
  briefsnap-x402          402  summarize $1.00, extract-actions $1.50, eli5 $1.00, compare-docs $3.00
  vault-pro-x402          402  /api/scaffold-project $0.05, /api/scaffold-agent $0.05
  sentry-forge-x402       402  /api/dispute-pack $5.00
  tradingagents-x402      402  /api/analyze-ticker $0.05 (synthetic demo payload disclosed)
  staci-tradingagents     402  /api/analyze-ticker $5.00 (synthetic demo payload disclosed)
  raen-mcp-gateway        tools/call raen_ticker_analysis $0.001 (synthetic demo)
  raen-mcp-gateway        tools/call raen_law_lookup $0.005, raen_contract_analysis $0.005,
                            raen_dispute_letter $0.01, raen_image_generate $0.01
  All answer scheme exact, eip155:8453, canonical payTo 0x9b8a27e03ceba490953cda8ab1291c0e13baf72f.

The 2026-11-24 "RETIRED" fleet-wide label became stale when the fleet was
restored (2026-12-29). index.html's SERVICES block is generated separately from
buyer-kit/kit.json by scripts/build_tool_finder_from_kit.py.

Usage:
  python3 scripts/refresh_status_labels.py           # rewrite pages
  python3 scripts/refresh_status_labels.py --check   # exit 1 if stale labels remain
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

LIVE = "live 402 verified 2026-12-30"

# Literal replacements (applied to every *.html page, in order).
LITERAL = [
    # briefsnap generic rows
    ("RETIRED 2026-11-24 (scale-to-zero, reversible; not purchase-eligible)",
     f"$1.00-$3.00 ({LIVE}; summarize $1.00, extract-actions $1.50, eli5 $1.00, compare-docs $3.00)"),
    # vault-pro
    ("RETIRED 2026-11-24 (scale-to-zero, reversible; was $0.05)",
     f"$0.05 ({LIVE})"),
    # sentry-forge
    ("RETIRED 2026-11-24 (scale-to-zero, reversible; human-billed $5.00 held)",
     f"$5.00 ({LIVE})"),
    # briefsnap per-route rows
    ("RETIRED 2026-11-24 (scale-to-zero, reversible; was $1.00)",
     f"$1.00 ({LIVE})"),
    ("RETIRED 2026-11-24 (scale-to-zero, reversible; was $1.50)",
     f"$1.50 ({LIVE})"),
    ("RETIRED 2026-11-24 (scale-to-zero, reversible; was $3.00)",
     f"$3.00 ({LIVE})"),
    # staci-tradingagents
    ("RETIRED 2026-11-24 (scale-to-zero, reversible; was $5.00 human-billed)",
     f"$5.00 ({LIVE})"),
    # gateway tool raen_ticker_analysis (mcp-clients.html)
    ("RETIRED 2026-11-24 (tradingagents scaled to zero; tool routes to the synthetic demo while retired)",
     f"$0.001 ({LIVE}; raen-mcp-gateway tool raen_ticker_analysis, synthetic demo payload)"),
    # stale ladder-deploy note (ladder is live: royal-ruby 5000, contract-eye 5000, dispute-forge 10000,
    # nanobanana 10000, nft-alpha 5000, dispatch 10000, escrow 5000, suprapack 5000)
    ("2026-11-24 ladder, deploy rolling out", f"2026-11-24 ladder, {LIVE}"),
    ("; A/B ends once the deploy lands", ""),
    # nanobanana bulk note is not in kit.json; drop the rolling-out claim
    ("(kept; bulk 10+ @ $0.008 + $0.001 liveness ack rolling out)", f"(kept; {LIVE})"),

    # stale pre-ladder price summaries in prose (live 402 verified 2026-12-30)
    ("law citations $0.05", "law citations $0.005"),
    ("contract analysis $0.05", "contract analysis $0.005"),
    ("NFT signals $0.02", "NFT signals $0.005"),
    ("NFT signal $0.02", "NFT signal $0.005"),
    ("dispute letters $0.10", "dispute letters $0.01"),
    ("intent router $0.50", "intent router $0.01"),
    ("intent dispatch $0.50", "intent dispatch $0.01"),
    ("escrow $0.05", "escrow $0.005"),
    ("summaries $1.00-1.50", "summaries $1.00-3.00"),
    ("call dispatch ($0.50)", "call dispatch ($0.01)"),
    ("dispatch ($0.50)", "dispatch ($0.01)"),
    ("$0.50 dispatch", "$0.01 dispatch"),
    ("dispatch $0.50", "dispatch $0.01"),
    ("Paid meta-router ($0.50/call)", "Paid meta-router ($0.01/call)"),
    ("<tr><td>dispatch <code>/dispatch</code></td><td>$0.50</td><td>no (dead zone)</td></tr>",
     "<tr><td>dispatch <code>/dispatch</code></td><td>$0.01</td><td>upper edge</td></tr>"),
]

# Whole-line updates for hand-written summary lines that list several stale prices.
SPECIAL = [
    ("amp-agents.html",
     '<p class="small">Full price table is in the machine block above (agent-crawler-readable). Highlights: royal-ruby $0.05 · contract-eye $0.05 · nanobanana $0.01 · nft-alpha $0.02 · escrow $0.05 · vault-pro $0.05 · dispatch $0.50 · dispute-forge $0.10 · dispute-forge-worker $0.75 · briefsnap $1.00/$1.50/$3.00 ladder · tradingagents $0.05 (synthetic demo disclosed) · staci-tradingagents $5.00 (simulation disclosed) · sentry-forge $5.00.</p>',
     '<p class="small">Full price table is in the machine block above (agent-crawler-readable). The canonical priced kit is buyer-kit/kit.json: 12 priced SKUs across 7 services ($0.001–$5.00, generated 2026-12-12, live 402 verified 2026-12-30). The live 402 challenge at call time is authoritative.</p>'),
]

# tradingagents rows: the label depends on WHICH host the row points at.
TRADINGAGENTS_LABEL = "RETIRED 2026-11-24 (scale-to-zero, reversible; ladder would be $0.005)"
TRADINGAGENTS_RE = re.compile(re.escape(TRADINGAGENTS_LABEL))

STALE_PATTERNS = [
    "RETIRED 2026-11-24",
    "deploy rolling out",
    "A/B ends once the deploy lands",
    "law citations $0.05",
    "contract analysis $0.05",
    "dispute letters $0.10",
    "intent router $0.50",
    "call dispatch ($0.50)",
    "$0.50 dispatch",
]


def fix_text(text: str, rel: str = "") -> str:
    for name, old, new in SPECIAL:
        if rel == name:
            text = text.replace(old, new)
    for old, new in LITERAL:
        text = text.replace(old, new)

    # per-line tradingagents label
    def repl_line(line: str) -> str:
        if TRADINGAGENTS_LABEL not in line:
            return line
        price = "$5.00" if "staci-tradingagents" in line else "$0.05"
        return line.replace(TRADINGAGENTS_LABEL, f"{price} ({LIVE})")

    return "\n".join(repl_line(l) for l in text.split("\n"))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true", help="exit 1 if stale labels remain")
    args = ap.parse_args(argv)

    files = sorted(list(ROOT.glob("*.html")) + list(ROOT.glob("*/*.html")) + [ROOT / "llms.txt"])
    changed, remaining = [], []
    for p in files:
        text = p.read_text(encoding="utf-8")
        new = fix_text(text, p.relative_to(ROOT).as_posix())
        if new != text:
            changed.append(p.name)
            if not args.check:
                p.write_text(new, encoding="utf-8", newline="\n")
        for pat in STALE_PATTERNS:
            if pat in new:
                remaining.append((p.name, pat))
    print(f"scanned {len(files)} html files; {'would change' if args.check else 'changed'} {len(changed)}")
    if args.check:
        if changed or remaining:
            for name in changed[:20]:
                print(f"  WOULD CHANGE {name}")
            for name, pat in remaining[:40]:
                print(f"  STALE {name}: {pat}")
            return 1
        print("OK: no stale RETIRED / rolling-out labels in *.html")
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
