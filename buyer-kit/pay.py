"""RAEN x402 payer scaffold - zero dependencies.

Turns a live 402 challenge into the exact EIP-712 typed data you must sign,
and (given a signature) assembles the X-PAYMENT header for the retry.

  python3 pay.py https://royal-ruby-x402.fly.dev/api/ping --from 0xYourWallet
  python3 pay.py <route> --body-json '{"prompt":"a red cube"}' --from 0x...
  python3 pay.py <route> --from 0x... --signature 0x... --send

Nothing here signs for you and nothing is sent unless you pass --send.
This is a template: the challenge decode + typed-data build are tested live;
the signed retry path depends on your signer and is not tested by the kit.
"""
import argparse, base64, json, os, secrets, sys, time, urllib.error, urllib.request

USDC_BASE = '0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913'
CHAIN_ID = 8453

TYPES = {
    'TransferWithAuthorization': [
        {'name': 'from', 'type': 'address'},
        {'name': 'to', 'type': 'address'},
        {'name': 'value', 'type': 'uint256'},
        {'name': 'validAfter', 'type': 'uint256'},
        {'name': 'validBefore', 'type': 'uint256'},
        {'name': 'nonce', 'type': 'bytes32'},
    ]
}


def probe(url, body):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, headers={
        'Content-Type': 'application/json', 'User-Agent': 'Mozilla/5.0'})
    try:
        r = urllib.request.urlopen(req, timeout=45)
        return r.status, {k.lower(): v for k, v in r.headers.items()}, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, {k.lower(): v for k, v in e.headers.items()}, e.read().decode()
    except Exception as e:
        return 'ERR', {}, str(e)


def decode(hdrs):
    h = hdrs.get('payment-required')
    if not h:
        return None
    return json.loads(base64.b64decode(h + '=' * (-len(h) % 4)))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('url')
    ap.add_argument('--body-json', default='{}', help='JSON request body (default {})')
    ap.add_argument('--from', dest='payer', help='payer wallet address (0x...)')
    ap.add_argument('--signature', help='0x signature over the printed typed data')
    ap.add_argument('--send', action='store_true', help='retry the request with X-PAYMENT (spends real USDC)')
    a = ap.parse_args()
    body = json.loads(a.body_json)

    st, hd, txt = probe(a.url, body)
    ch = decode(hd)
    if not ch:
        print('no 402 challenge (status %s): %s' % (st, txt[:300]))
        return 1
    acc = (ch.get('accepts') or [{}])[0]
    amount = int(str(acc.get('amount') or 0))
    asset = acc.get('asset') or USDC_BASE
    pay_to = acc.get('payTo')
    network = acc.get('network') or 'eip155:8453'
    extra = acc.get('extra') or {}
    print('challenge: %s' % json.dumps({
        'amount_raw': amount, 'price_usdc': amount / 1e6, 'asset': asset,
        'payTo': pay_to, 'network': network, 'scheme': acc.get('scheme'),
        'maxTimeoutSeconds': acc.get('maxTimeoutSeconds')}, indent=1))
    if acc.get('scheme') != 'exact':
        print('WARNING: scheme is %r, this scaffold assumes exact' % acc.get('scheme'))
    if network != 'eip155:8453':
        print('WARNING: network is %r; chainId printed below is 8453 (Base)' % network)

    now = int(time.time())
    auth = {
        'from': a.payer or '0xYOUR_PAYER_ADDRESS',
        'to': pay_to,
        'value': str(amount),
        'validAfter': str(max(0, now - 600)),
        'validBefore': str(now + int(acc.get('maxTimeoutSeconds') or 300)),
        'nonce': '0x' + secrets.token_hex(32),
    }
    typed = {
        'types': {'EIP712Domain': [
            {'name': 'name', 'type': 'string'},
            {'name': 'version', 'type': 'string'},
            {'name': 'chainId', 'type': 'uint256'},
            {'name': 'verifyingContract', 'type': 'address'}], **TYPES},
        'primaryType': 'TransferWithAuthorization',
        'domain': {
            'name': extra.get('name') or 'USD Coin',
            'version': extra.get('version') or '2',
            'chainId': CHAIN_ID,
            'verifyingContract': asset,
        },
        'message': auth,
    }
    print('\ntyped data to sign (eth_account.Account.sign_typed_data):')
    print(json.dumps(typed, indent=1))

    if not a.signature:
        print('\nnext: sign the typed data, then re-run with --signature 0x... (add --send to retry)')
        return 0
    payload = {
        'x402Version': int(ch.get('x402Version') or 2),
        'scheme': 'exact',
        'network': network,
        'payload': {'signature': a.signature, 'authorization': auth},
    }
    header = base64.b64encode(json.dumps(payload).encode()).decode()
    print('\nX-PAYMENT header:\n' + header)
    if not a.send:
        print('\n(dry run - pass --send to retry the request and spend the USDC)')
        return 0
    data = json.dumps(body).encode()
    req = urllib.request.Request(a.url, data=data, headers={
        'Content-Type': 'application/json', 'X-PAYMENT': header,
        'User-Agent': 'Mozilla/5.0'})
    try:
        r = urllib.request.urlopen(req, timeout=120)
        print('PAID', r.status)
        print(r.read().decode()[:2000])
        print('payment-response:', r.headers.get('payment-response'))
        return 0
    except urllib.error.HTTPError as e:
        print('retry failed', e.code)
        print(e.read().decode()[:1000])
        return 1


if __name__ == '__main__':
    sys.exit(main())
