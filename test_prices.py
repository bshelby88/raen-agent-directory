#!/usr/bin/env python3
"""test_prices.py - fail if tool-finder/index.html, agents.json or llms.txt embeds any price that differs from kit.json.

Run: python3 test_prices.py
"""
from __future__ import annotations

import json
import re
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import build_from_kit as gen  # noqa: E402


def extract_block(html: str) -> str:
    m = re.search(re.escape(gen.BEGIN_MARK) + r"(.*?)" + re.escape(gen.END_MARK), html, re.S)
    if not m:
        raise AssertionError("generated BEGIN/END marker block missing from index.html")
    return m.group(1)


def extract_js_json(block: str, name: str):
    m = re.search(r"const " + re.escape(name) + r" = (\[.*?\]);", block, re.S)
    if not m:
        raise AssertionError(f"const {name} = [...] not found in generated block")
    return json.loads(m.group(1))


def extract_js_meta(block: str) -> dict:
    m = re.search(r"const KIT_META = (\{.*?\});", block, re.S)
    if not m:
        raise AssertionError("const KIT_META = {...} not found in generated block")
    return json.loads(m.group(1))


def http_js_prices():
    path = gen.MCP_HTTP_JS.resolve()
    if not path.is_file():
        return None
    m = re.search(r"TOOL_PRICES_USD\s*=\s*\{(.*?)\};", path.read_text(encoding="utf-8"), re.S)
    if not m:
        raise AssertionError(f"TOOL_PRICES_USD not found in {path}")
    return {k: float(v) for k, v in re.findall(r"(\w+)\s*:\s*([0-9.]+)", m.group(1))}


class ToolFinderPrices(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.kit, cls.sha = gen.load_kit()
        cls.html = (HERE / "index.html").read_text(encoding="utf-8")
        cls.block = extract_block(cls.html)
        cls.services = extract_js_json(cls.block, "SERVICES")
        cls.tools = extract_js_json(cls.block, "GATEWAY_TOOLS")
        cls.meta = extract_js_meta(cls.block)
        cls.agents = json.loads((HERE / "agents.json").read_text(encoding="utf-8"))
        cls.llms = (HERE / "llms.txt").read_text(encoding="utf-8")
        cls.kit_prices = {(e["service"], e["sku"]): e["price_usdc"] for e in cls.kit["entries"]}
        cls.gateway_prices = {
            e["sku"]: e["price_usdc"] for e in cls.kit["entries"] if e["service"] == gen.GATEWAY_SERVICE
        }

    def test_header_names_kit_sha256_and_dates(self):
        self.assertEqual(self.meta["source"], gen.KIT_LABEL)
        self.assertEqual(self.meta["sha256"], self.sha)
        self.assertEqual(self.meta["data_date"], self.kit["generated_at"])
        self.assertIn(f"// sha256: {self.sha}", self.block)
        self.assertIn(f"// data date: {self.kit['generated_at']} (kit.json generated_at)", self.block)
        self.assertIn(f"// generation date: {self.meta['generated']}", self.block)
        self.assertEqual(self.agents["_generated"]["sha256"], self.sha)
        self.assertEqual(self.agents["_generated"]["generated_on"], self.meta["generated"])
        self.assertIn(f"sha256: {self.sha}", self.llms)
        self.assertIn(f"generation date: {self.meta['generated']}", self.llms)

    def test_every_embedded_service_price_matches_kit_json(self):
        embedded = {
            (s["service"], s["sku"]): s["price_usdc"]
            for s in self.services
            if s["price_usdc"] is not None
        }
        expected = {k: v for k, v in self.kit_prices.items() if k[0] != gen.GATEWAY_SERVICE}
        self.assertEqual(embedded, expected)

    def test_every_embedded_gateway_tool_price_matches_kit_json(self):
        embedded = {t["name"]: t["price_usdc"] for t in self.tools}
        self.assertEqual(embedded, self.gateway_prices)
        self.assertEqual([t["name"] for t in self.tools], gen.TOOL_ORDER)

    def test_gateway_tools_match_raen_mcp_http_js(self):
        declared = http_js_prices()
        if declared is None:
            self.skipTest("raen-mcp/src/http.js not present")
        self.assertEqual(declared, self.gateway_prices)

    def test_all_kit_entries_covered_by_index(self):
        covered = {
            (s["service"], s["sku"]) for s in self.services if s["price_usdc"] is not None
        }
        covered |= {(gen.GATEWAY_SERVICE, t["name"]) for t in self.tools}
        self.assertEqual(covered, set(self.kit_prices))

    def test_known_prices(self):
        got = {
            (s["service"], s["sku"]): s["price_usdc"]
            for s in self.services
            if s["price_usdc"] is not None
        }
        self.assertEqual(got[("royal-ruby", "ping")], 0.001)
        self.assertEqual(got[("royal-ruby", "law-lookup")], 0.005)
        self.assertEqual(got[("nanobanana", "generate-image")], 0.01)
        self.assertEqual(got[("briefsnap", "summarize")], 1.0)
        self.assertEqual(got[("sentry-forge", "dispute-pack")], 5.0)
        gateway = {t["name"]: t["price_usdc"] for t in self.tools}
        self.assertEqual(gateway["raen_ticker_analysis"], 0.001)
        self.assertEqual(gateway["raen_law_lookup"], 0.005)
        self.assertEqual(gateway["raen_dispute_letter"], 0.01)
        self.assertEqual(gateway["raen_image_generate"], 0.01)
        self.assertEqual(gateway["raen_contract_analysis"], 0.005)

    def test_unverified_services_have_no_price_and_are_not_in_kit(self):
        unverified = [s for s in self.services if s["price_usdc"] is None]
        self.assertTrue(unverified)
        kit_names = {k[0] for k in self.kit_prices}
        for s in unverified:
            self.assertIsNone(s["sku"])
            self.assertEqual(s["price"], gen.NOT_IN_KIT)
            self.assertNotIn(s["service"], kit_names)

    def test_agents_json_prices_match_kit_json(self):
        priced = {}
        unverified = []
        for svc in self.agents["services"]:
            if svc.get("skus"):
                for sku in svc["skus"]:
                    priced[(svc["name"], sku["sku"])] = sku["price_usdc"]
                self.assertEqual(svc["price_usdc_min"], min(s["price_usdc"] for s in svc["skus"]))
                self.assertEqual(svc["price_usdc_max"], max(s["price_usdc"] for s in svc["skus"]))
            else:
                unverified.append(svc)
        self.assertEqual(priced, self.kit_prices)
        self.assertTrue(unverified)
        for svc in unverified:
            self.assertIsNone(svc["price_usdc"])
            self.assertEqual(svc["price_note"], gen.NOT_IN_KIT)
        tools_priced = {
            t["name"]: t["price_usdc"] for t in self.agents["mcp_gateway"]["tools_priced"]
        }
        self.assertEqual(tools_priced, self.gateway_prices)

    def test_llms_txt_prices_match_kit_json(self):
        prices = {float(x) for x in re.findall(r"\$([0-9]+(?:\.[0-9]+)?)/call", self.llms)}
        self.assertEqual(prices, set(self.kit_prices.values()))
        for (svc, sku), price in self.kit_prices.items():
            needle = f"[{svc} · {sku}]("
            lines = [line for line in self.llms.splitlines() if needle in line]
            self.assertEqual(len(lines), 1, f"expected one paid line for {needle}")
            self.assertIn(f": {gen.fmt_usd(price)}/call", lines[0])
        for t in self.tools:
            self.assertIn(f"  - {t['name']}: {t['price']}", self.llms)
        self.assertNotIn("Twelve", self.llms)
        self.assertIn(gen.NOT_IN_KIT, self.llms)
        paid_lines = [
            line
            for line in self.llms.splitlines()
            if line.startswith("- [") and re.search(r"\$[0-9.]+/call", line)
        ]
        self.assertEqual(len(paid_lines), len(self.kit_prices))

    def test_known_stale_prices_removed(self):
        for stale in ["$1.00–$5.00/call", "$0.25/call", "$0.50/call", "$0.75/call", "all 11"]:
            self.assertNotIn(stale, self.html)
            self.assertNotIn(stale, self.llms)

    def test_all_question_keys_have_entries(self):
        for key in ["documents", "legal", "code", "data", "media", "workflows"]:
            self.assertTrue(
                any(s["key"] == key for s in self.services),
                f"no service in tool-finder category {key}",
            )
            self.assertIn(f'["{key}",', self.html)
        self.assertTrue(self.tools)
        self.assertIn('["gateway","MCP gateway tools"]', self.html)

    def test_generated_outputs_are_current(self):
        build_date = self.meta["generated"]
        self.assertEqual(gen.render_index(self.html, self.kit, self.sha, build_date), self.html)
        self.assertEqual(
            gen.render_agents(self.kit, self.sha, build_date),
            (HERE / "agents.json").read_text(encoding="utf-8"),
        )
        self.assertEqual(
            gen.render_llms_file(self.kit, self.sha, build_date),
            (HERE / "llms.txt").read_text(encoding="utf-8"),
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
