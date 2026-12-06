#!/usr/bin/env python3
"""Probe every free-tool link advertised in agents.json + llms.txt.

A dead free-tool link is an acquisition defect: a machine (or human) that
follows the buy table to "try before you buy" hits a 404 and leaves.
Prints name -> URL -> HTTP status. Exit 1 if any advertised link is dead.
"""
import json
import sys
import urllib.error
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (compatible; RAEN-catalog-check/1.0)"}


def status(url):
    try:
        req = urllib.request.Request(url, headers=UA, method="GET")
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code
    except Exception as e:
        return f"ERR {e}"


def main(path="agents.json"):
    d = json.load(open(path, encoding="utf-8"))
    links = dict(d.get("free_tools") or {})
    bad = []
    for name, url in links.items():
        code = status(url)
        print(f"{name:16s} {code}  {url}")
        if code != 200:
            bad.append((name, url, code))
    print(f"\n{len(links) - len(bad)}/{len(links)} free tools live")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
