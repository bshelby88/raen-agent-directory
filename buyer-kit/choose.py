"""Choose the RAEN SKU that fits your need - then re-verify its price before paying.

No dependencies. Reads kit.json (generated from LIVE 402 challenges) and ranks
entries by keyword overlap with your query, filtered by --max price.

  python3 choose.py "contract review" --max 0.02
  python3 choose.py "ticker" --json
  python3 choose.py "image" --probe     # re-probe the winner's live 402 first

Exit codes: 0 match found, 1 no match, 2 probe drift (do NOT pay).
"""
import base64
import json
import sys
import urllib.error
import urllib.request

STOP = {'the', 'a', 'an', 'to', 'for', 'of', 'and', 'or', 'in', 'on', 'with', 'my',
        'me', 'i', 'is', 'it', 'that', 'this', 'api', 'usdc', 'x402', 'call'}


def tokens(s):
    clean = ''.join(c.lower() if c.isalnum() else ' ' for c in (s or ''))
    return [t for t in clean.split() if t not in STOP and len(t) > 1]


def score(q, e):
    hay = tokens(' '.join(str(e.get(k) or '') for k in ('service', 'sku', 'route', 'description')))
    hs = set(hay)
    return sum(1 for t in q if t in hs), sum(hay.count(t) for t in q)


def probe(e):
    body = e.get('request_body')
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(e['route'], data=data,
                                 headers={'Content-Type': 'application/json',
                                          'User-Agent': 'Mozilla/5.0'})
    try:
        r = urllib.request.urlopen(req, timeout=45)
        return r.status, {k.lower(): v for k, v in r.headers.items()}
    except urllib.error.HTTPError as ex:
        return ex.code, {k.lower(): v for k, v in ex.headers.items()}
    except Exception as ex:
        return 'ERR', {'x-exc': str(ex)}


def probe_ok(e):
    st, hd = probe(e)
    h = hd.get('payment-required')
    if st != 402 or not h:
        return False, f'status={st} (expected 402 with payment-required)'
    try:
        acc = (json.loads(base64.b64decode(h)).get('accepts') or [{}])[0]
    except Exception:
        return False, 'payment-required header did not decode'
    checks = {
        'scheme': acc.get('scheme') == e['scheme'],
        'network': acc.get('network') == e['network'],
        'payTo': str(acc.get('payTo', '')).lower() == str(e['payTo']).lower(),
        'amount': int(str(acc.get('amount') or -1)) == int(e['amount_raw']),
    }
    bad = {k: v for k, v in checks.items() if not v}
    return (not bad), (f'live amount={acc.get("amount")} payTo={acc.get("payTo")}' if bad else
                       f'live amount={acc.get("amount")} payTo matches kit')


def main(argv):
    opts = {'max': None, 'json': False, 'probe': False, 'top': 3}
    words = []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == '--max':
            i += 1
            opts['max'] = float(argv[i])
        elif a == '--top':
            i += 1
            opts['top'] = int(argv[i])
        elif a == '--json':
            opts['json'] = True
        elif a == '--probe':
            opts['probe'] = True
        else:
            words.append(a)
        i += 1
    if not words:
        print(__doc__)
        return 1
    try:
        kit = json.load(open('kit.json', encoding='utf-8'))
    except OSError:
        print('kit.json not found - run this from the buyer-kit directory', file=sys.stderr)
        return 1

    q = tokens(' '.join(words))
    ranked = []
    for e in kit.get('entries', []):
        if opts['max'] is not None and e['price_usdc'] > opts['max'] + 1e-12:
            continue
        s1, s2 = score(q, e)
        if s1:
            ranked.append((s1, s2, e))
    ranked.sort(key=lambda r: (-r[0], -r[1], r[2]['price_usdc']))

    if not ranked:
        print(f'no SKU matched {words!r}' + (f' under ${opts["max"]}' if opts['max'] is not None else ''),
              file=sys.stderr)
        cheap = sorted(kit.get('entries', []), key=lambda e: e['price_usdc'])[:3]
        for e in cheap:
            print(f'  cheapest available: ${e["price_usdc"]:.3f} {e["service"]} {e.get("sku") or ""}',
                  file=sys.stderr)
        return 1

    results = []
    for s1, s2, e in ranked[:opts['top']]:
        item = {'service': e['service'], 'sku': e.get('sku'), 'route': e['route'],
                'price_usdc': e['price_usdc'], 'amount_raw': e['amount_raw'],
                'description': e.get('description'), 'request_body': e.get('request_body'),
                'curl': e.get('curl'), 'match': {'tokens': s1, 'hits': s2}}
        if opts['probe']:
            ok, detail = probe_ok(e)
            item['probe'] = {'ok': ok, 'detail': detail}
        results.append(item)

    if opts['json']:
        print(json.dumps({'query': words, 'max': opts['max'], 'results': results}, indent=1))
    else:
        for idx, r in enumerate(results):
            tag = 'BEST' if idx == 0 else f'#{idx + 1}'
            print(f'[{tag}] ${r["price_usdc"]:.3f}  {r["service"]}  {r["sku"] or ""}')
            print(f'      {r["route"]}')
            if r['description']:
                print(f'      {r["description"][:160]}')
            print(f'      {r["curl"]}')
            if 'probe' in r:
                print(f'      PROBE {"PASS" if r["probe"]["ok"] else "DRIFT"}: {r["probe"]["detail"]}')
    if opts['probe'] and not results[0]['probe']['ok']:
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
