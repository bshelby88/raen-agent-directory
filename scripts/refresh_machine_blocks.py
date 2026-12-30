#!/usr/bin/env python3
"""refresh_machine_blocks.py - re-render the x402 machine-conversion block on
every directory page that already carries one, from scripts/inject_machine_block.py.

The generator is the single source of truth for the block (price rows, AS_OF
date, fingerprint). This script keeps existing blocks from drifting from it.

Usage:
  python3 scripts/refresh_machine_blocks.py           # rewrite blocks in place
  python3 scripts/refresh_machine_blocks.py --check   # exit 1 if any block is stale
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent

spec = importlib.util.spec_from_file_location("inject_machine_block", HERE / "inject_machine_block.py")
inject = importlib.util.module_from_spec(spec)
spec.loader.exec_module(inject)

START = "<!-- x402 MACHINE-CONVERSION BLOCK"
END = "</section>"


def block_for(eol: str) -> str:
    return inject.build_block("\n").replace("\n", eol)


def main(argv=None) -> int:
    check = "--check" in (argv if argv is not None else sys.argv[1:])
    changed, stale = [], []
    for p in sorted(ROOT.glob("*.html")) + sorted(ROOT.glob("*/*.html")):
        text = p.read_text(encoding="utf-8")
        i = text.find(START)
        if i < 0:
            continue
        j = text.find(END, i)
        if j < 0:
            raise SystemExit(f"opening block without closing </section>: {p}")
        eol = "\r\n" if "\r\n" in text[i:j + len(END)] else "\n"
        new_block = block_for(eol)
        if text[i:j + len(END)] != new_block:
            stale.append(p.relative_to(ROOT).as_posix())
            if not check:
                text = text[:i] + new_block + text[j + len(END):]
                p.write_text(text, encoding="utf-8", newline="")
    print(f"blocks checked; {'would change' if check else 'changed'} {len(stale)}")
    if check:
        for f in stale[:30]:
            print(f"  STALE {f}")
        return 1 if stale else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
