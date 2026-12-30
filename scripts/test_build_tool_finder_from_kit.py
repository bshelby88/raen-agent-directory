#!/usr/bin/env python3
"""Tests for the generated tool finder and machine blocks.

Run: python3 scripts/test_build_tool_finder_from_kit.py
"""
import importlib.util
import json
import re
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def load_module(name, filename):
    spec = importlib.util.spec_from_file_location(name, HERE / filename)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


kitmod = load_module("build_tool_finder_from_kit", "build_tool_finder_from_kit.py")
inject = load_module("inject_machine_block", "inject_machine_block.py")

INDEX = ROOT / "index.html"
KIT = ROOT / "buyer-kit" / "kit.json"


class ToolFinderFromKitTest(unittest.TestCase):
    def setUp(self):
        self.kit, self.sha = kitmod.load_kit(KIT)
        self.template = INDEX.read_text(encoding="utf-8")
        m = re.search(r'"generated": "([0-9]{4}-[0-9]{2}-[0-9]{2})"', self.template)
        self.assertIsNotNone(m, "index.html has no generated date")
        self.date = m.group(1)
        self.out = kitmod.render_index(self.template, self.kit, self.sha, self.date)
        i = self.out.find("const SERVICES = [")
        j = self.out.find("];", i)
        self.services = json.loads(self.out[i + len("const SERVICES = "):j + 1])

    def test_kit_counts(self):
        rows = kitmod.kit_rows(self.kit)
        meta = kitmod.build_meta(self.kit, self.sha, rows, self.date)
        self.assertEqual(meta["sku_count"], 12)
        self.assertEqual(meta["service_count"], 7)
        self.assertEqual(meta["price_usd_min"], 0.001)
        self.assertEqual(meta["price_usd_max"], 5.0)

    def test_every_kit_sku_and_price_present(self):
        priced = {(s["service"], s["sku"]): s for s in self.services if s["price_usdc"] not in (None, 0.0)}
        self.assertEqual(len(priced), 12)
        for e in self.kit["entries"]:
            s = priced[(e["service"], e["sku"])]
            self.assertEqual(s["price_usdc"], e["price_usdc"])
            self.assertEqual(s["route"], e["route"])
            self.assertEqual(s["price"], kitmod.fmt_usd(e["price_usdc"]) + "/call")

    def test_categories_cover_questions(self):
        q = self.template[self.template.index("const QUESTIONS = ["):]
        qkeys = set(re.findall(r'\["([a-z]+)","', q.split("]},", 1)[0]))
        skeys = {s["key"] for s in self.services}
        self.assertTrue(qkeys <= skeys, f"QUESTIONS keys with no service: {qkeys - skeys}")

    def test_excluded_and_free_entries_have_no_invented_price(self):
        excluded = [s for s in self.services if s.get("service") in {u["name"] for u in kitmod.EXCLUDED_SURFACES}]
        self.assertEqual(len(excluded), 5)
        for s in excluded:
            self.assertIsNone(s["price_usdc"])
            self.assertEqual(s["price"], kitmod.NOT_IN_KIT)
        free = [s for s in self.services if s["price_usdc"] == 0.0]
        self.assertEqual(len(free), 2)

    def test_no_stale_labels_in_generated_block(self):
        i = self.out.find(kitmod.BEGIN_JS)
        j = self.out.find(kitmod.END_JS)
        block = self.out[i:j]
        for stale in ("RETIRED", "rolling out", "deploy rolling out"):
            self.assertNotIn(stale, block)

    def test_idempotent_and_check_mode(self):
        again = kitmod.render_index(self.out, self.kit, self.sha, self.date)
        self.assertEqual(again, self.out)
        self.assertEqual(kitmod.main(["--check", "--date", self.date]), 0)

    def test_check_detects_stale(self):
        stale = self.template.replace("$1.00/call", "$9.99/call", 1)
        tmp = HERE / "_tmp_stale_index.html"
        try:
            tmp.write_text(stale, encoding="utf-8")
            self.assertEqual(kitmod.main(["--check", "--index", str(tmp), "--date", self.date]), 1)
        finally:
            if tmp.exists():
                tmp.unlink()


class MachineBlockTest(unittest.TestCase):
    def test_every_block_matches_generator(self):
        expected_lf = inject.build_block("\n")
        pages = sorted(ROOT.glob("*.html")) + sorted(ROOT.glob("*/*.html"))
        checked = 0
        for p in pages:
            text = p.read_text(encoding="utf-8")
            i = text.find("<!-- x402 MACHINE-CONVERSION BLOCK")
            if i < 0:
                continue
            j = text.find("</section>", i) + len("</section>")
            old = text[i:j]
            eol = "\r\n" if "\r\n" in old else "\n"
            expected = expected_lf.replace("\n", eol)
            self.assertEqual(old, expected, f"machine block stale in {p}")
            checked += 1
        self.assertEqual(checked, 88)

    def test_dispatch_price_is_live_001(self):
        rows = {(r[0], r[4]): r for r in inject.SKUS}
        self.assertEqual(rows[("dispatch", "$0.01")][2], "dispatch")
        self.assertNotIn(("dispatch", "$0.50"), rows)
        self.assertEqual(inject.AS_OF, "2026-12-30")


if __name__ == "__main__":
    unittest.main(verbosity=2)
