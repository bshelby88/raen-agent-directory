"""RAEN x402 payer scaffold - zero dependencies.

Turns a live 402 challenge into the exact EIP-712 typed data you must sign,
and (given a signature) assembles the payment header for the retry
(PAYMENT-SIGNATURE on x402 v2 walls, X-PAYMENT on v1).

  python3 pay.py https://royal-ruby-x402.fly.dev/api/ping --from 0xYourWallet
  python3 pay.py <route> --body-json '{"prompt":"a red cube"}' --from 0x... --max-price 0.01
  python3 pay.py <route> --from 0x... --auth-json @auth.json --signature 0x... --send

Safety rails (all checked BEFORE typed data is printed or a signature is used):
  * payTo MUST be the canonical RAEN treasury, network MUST be eip155:8453,
    asset MUST be Base USDC - anything else is refused.
  * --max-price refuses a quote above your ceiling.
  * --auth-json re-uses the exact nonce/validity window you signed earlier
    (a fresh run would otherwise mint a new nonce and invalidate the signature).

Nothing here signs for you and nothing is sent unless you pass --send.
"""
import argparse, base64, json, secrets, sys, time, urllib.error, urllib.request
from decimal import Decimal, InvalidOperation

USDC_BASE = '0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913'
CHAIN_ID = 8453
CANONICAL_PAYTO = '0x9b8a27e03CEbA490953cDa8AB1291c0E13bAf72f'
CANONICAL_NETWORK = 'eip155:8453'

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


class Refusal(Exception):
    """The live 402 challenge is not safe to sign."""


def usdc_to_atomic(value):
    """'0.01' -> 10000 atomic USDC units (6 decimals)."""
    try:
        d = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise Refusal('--max-price %r is not a decimal USDC amount' % (value,))
    if not d.is_finite() or d < 0:
        raise Refusal('--max-price must be a non-negative USDC amount')
    atomic = d * 1_000_000
    if atomic != atomic.to_integral_value():
        raise Refusal('--max-price %r has more than 6 decimals' % (value,))
    return int(atomic)


def validate_challenge(acc, max_price_atomic=None):
    """Return (amount, asset, payTo, network) or raise Refusal.

    Only a Base-USDC challenge paying the canonical RAEN treasury passes.
    """
    try:
        amount = int(str(acc.get('amount')))
    except (TypeError, ValueError):
        raise Refusal('amount %r is not an atomic integer' % (acc.get('amount'),))
    pay_to = acc.get('payTo')
    network = acc.get('network')
    asset = acc.get('asset') or USDC_BASE
    if (pay_to or '').lower() != CANONICAL_PAYTO.lower():
        raise Refusal('payTo %r is not the canonical RAEN treasury %s' % (pay_to, CANONICAL_PAYTO))
    if network != CANONICAL_NETWORK:
        raise Refusal('network %r is not %s (Base mainnet)' % (network, CANONICAL_NETWORK))
    if (asset or '').lower() != USDC_BASE.lower():
        raise Refusal('asset %r is not Base USDC %s' % (asset, USDC_BASE))
    if amount <= 0:
        raise Refusal('amount %r is not positive' % (amount,))
    if max_price_atomic is not None and amount > max_price_atomic:
        raise Refusal('quoted $%.6f (%d atomic) exceeds --max-price $%.6f (%d atomic)' % (
            amount / 1e6, amount, max_price_atomic / 1e6, max_price_atomic))
    return amount, asset, pay_to, network


def build_auth(payer, pay_to, amount, max_timeout, now, auth_json=None):
    """Build the EIP-3009 authorization, or replay the exact one you signed."""
    if auth_json:
        raw = auth_json
        if raw.startswith('@'):
            with open(raw[1:], encoding='utf-8') as f:
                raw = f.read()
        try:
            msg = json.loads(raw)
        except ValueError as e:
            raise Refusal('--auth-json is not JSON: %s' % e)
        keys = ('from', 'to', 'value', 'validAfter', 'validBefore', 'nonce')
        if set(msg) != set(keys):
            raise Refusal('--auth-json must have exactly %s' % (keys,))
        if str(msg['value']) != str(amount):
            raise Refusal('--auth-json value %s != live quote %s' % (msg['value'], amount))
        if str(msg['to']).lower() != pay_to.lower():
            raise Refusal('--auth-json to %s != treasury %s' % (msg['to'], pay_to))
        if payer and str(msg['from']).lower() != payer.lower():
            raise Refusal('--auth-json from %s != --from %s' % (msg['from'], payer))
        return {k: str(msg[k]) for k in keys}
    return {
        'from': payer or '0xYOUR_PAYER_ADDRESS',
        'to': pay_to,
        'value': str(amount),
        'validAfter': str(max(0, now - 600)),
        'validBefore': str(now + int(max_timeout or 300)),
        'nonce': '0x' + secrets.token_hex(32),
    }


def build_payment(ch, acc, auth, signature):
    """Return (header_name, payload) for the challenge's x402 version.

    x402 v2 walls read the PAYMENT-SIGNATURE header and require the exact
    `accepted` requirements object from the 402 challenge - a v1-shaped
    payload is answered with "No matching payment requirements". v1 walls
    read X-PAYMENT and want scheme/network at the top level.

    Extensions are deliberately NOT echoed: the server treats an absent echo
    as valid, while a mismatched echo fails with extension_echo_mismatch.
    """
    version = int(ch.get('x402Version') or 2)
    inner = {'signature': signature, 'authorization': auth}
    if version == 1:
        return 'X-PAYMENT', {
            'x402Version': 1,
            'scheme': acc.get('scheme') or 'exact',
            'network': acc.get('network'),
            'payload': inner,
        }
    payload = {'x402Version': version, 'accepted': acc, 'payload': inner}
    if ch.get('resource') is not None:
        payload['resource'] = ch['resource']
    return 'PAYMENT-SIGNATURE', payload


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
    ap.add_argument('--max-price', help='max USDC price (e.g. 0.01); refuse to compose typed data above it')
    ap.add_argument('--auth-json', help='authorization message from an earlier run (inline JSON or @file)')
    ap.add_argument('--auth-out', help='write the authorization message here for a later --auth-json @file run')
    ap.add_argument('--signature', help='0x signature over the printed typed data')
    ap.add_argument('--send', action='store_true', help='retry the request with the payment header (spends real USDC)')
    a = ap.parse_args()
    body = json.loads(a.body_json)

    if a.send and not a.signature:
        print('REFUSING: --send needs --signature')
        return 2
    if (a.signature or a.send) and not (a.payer or a.auth_json):
        print('REFUSING: --signature/--send need --from (the payer address)')
        return 2
    try:
        max_price_atomic = usdc_to_atomic(a.max_price) if a.max_price is not None else None
    except Refusal as e:
        print('REFUSING: %s' % e)
        return 2

    st, hd, txt = probe(a.url, body)
    ch = decode(hd)
    if not ch:
        print('no 402 challenge (status %s): %s' % (st, txt[:300]))
        return 1
    acc = (ch.get('accepts') or [{}])[0]
    try:
        amount, asset, pay_to, network = validate_challenge(acc, max_price_atomic)
    except Refusal as e:
        print('REFUSING: %s' % e)
        return 2
    extra = acc.get('extra') or {}
    print('challenge: %s' % json.dumps({
        'amount_raw': amount, 'price_usdc': amount / 1e6, 'asset': asset,
        'payTo': pay_to, 'network': network, 'scheme': acc.get('scheme'),
        'maxTimeoutSeconds': acc.get('maxTimeoutSeconds')}, indent=1))
    if acc.get('scheme') != 'exact':
        print('WARNING: scheme is %r, this scaffold assumes exact' % acc.get('scheme'))

    now = int(time.time())
    try:
        auth = build_auth(a.payer, pay_to, amount, acc.get('maxTimeoutSeconds'), now, a.auth_json)
    except Refusal as e:
        print('REFUSING: %s' % e)
        return 2
    if a.auth_out:
        with open(a.auth_out, 'w', encoding='utf-8') as f:
            json.dump(auth, f)
        print('auth saved to %s (re-run with --auth-json @%s)' % (a.auth_out, a.auth_out))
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
        print('\nnext: sign the typed data, then re-run with --signature 0x... --auth-json <the message above> (add --send to retry)')
        return 0
    header_name, payload = build_payment(ch, acc, auth, a.signature)
    header = base64.b64encode(json.dumps(payload).encode()).decode()
    print('\n%s header:\n%s' % (header_name, header))
    if not a.send:
        print('\n(dry run - pass --send to retry the request and spend the USDC)')
        return 0
    data = json.dumps(body).encode()
    req = urllib.request.Request(a.url, data=data, headers={
        'Content-Type': 'application/json', header_name: header,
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
