"""Verify the RAEN machine-buyer kit against LIVE 402 challenges.

For every entry in kit.json: probe the route, decode the payment-required
header, and assert scheme/network/payTo/amount match what the kit advertises.
Exit code 0 = all entries verified, 1 = at least one mismatch.
"""
import json, base64, urllib.request, urllib.error, sys

KIT = json.load(open('kit.json', encoding='utf-8'))

def probe(entry):
    body = entry.get('request_body')
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(entry['route'], data=data, headers={'Content-Type': 'application/json', 'User-Agent': 'Mozilla/5.0'})
    try:
        r = urllib.request.urlopen(req, timeout=45)
        return r.status, dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers)
    except Exception as e:
        return 'ERR', {'x-exc': str(e)}

bad = 0
for e in KIT['entries']:
    st, hd = probe(e)
    h = {k.lower(): v for k, v in hd.items()}
    ch = h.get('payment-required')
    label = f"{e['service']}/{e.get('sku') or e['route']}"
    if not ch:
        print('FAIL', label, 'status', st, 'no payment-required header'); bad += 1; continue
    acc = (json.loads(base64.b64decode(ch)).get('accepts') or [{}])[0]
    checks = {
        'status': st == 402,
        'scheme': acc.get('scheme') == e['scheme'],
        'network': acc.get('network') == e['network'],
        'payTo': str(acc.get('payTo', '')).lower() == str(e['payTo']).lower(),
        'amount': int(str(acc.get('amount') or -1)) == int(e['amount_raw']),
    }
    if all(checks.values()):
        print('PASS', label, '$%.6f' % (e['amount_raw'] / 1e6))
    else:
        print('FAIL', label, {k: v for k, v in checks.items() if not v}, 'live_amount', acc.get('amount')); bad += 1
sys.exit(1 if bad else 0)
