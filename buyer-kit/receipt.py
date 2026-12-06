"""RAEN x402 receipt verifier - zero dependencies.

Closes the buyer loop: after pay.py settles a call, prove on-chain that the
USDC transfer actually landed at the payTo the 402 challenge advertised, for
at least the quoted amount.

  python3 verify.py --tx 0x<txhash> --pay-to 0x<payTo> --min-amount 1000
  python3 verify.py --tx 0x<txhash> --pay-to 0x<payTo>          # amount optional

Reads a Base mainnet receipt over public JSON-RPC (no API key, no explorer).
Exit 0 = verified, 1 = mismatch/not found, 2 = RPC unavailable.

The Transfer topic is the standard ERC-20 (and EIP-3009) event:
  Transfer(address indexed from, address indexed to, uint256 value)
so it catches both transfer() and transferWithAuthorization() settles.
"""
import argparse, json, sys, urllib.request

USDC_BASE = '0x833589fcd6edb6e08f4c7c32d4f71b54bda02913'
TRANSFER = '0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef'
RPCS = [
    'https://mainnet.base.org',
    'https://base.publicnode.com',
    'https://base.drpc.org',
]


def rpc(url, method, params):
    body = json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params}).encode()
    req = urllib.request.Request(url, data=body, headers={
        'Content-Type': 'application/json', 'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode())


def receipt(tx):
    last = None
    for url in RPCS:
        try:
            res = rpc(url, 'eth_getTransactionReceipt', [tx])
            if res.get('error'):
                last = 'RPC error: %s' % str(res['error'])[:120]
                continue
            if res.get('result'):
                return res['result'], url
            last = 'tx not found on %s' % url
        except Exception as e:
            last = '%s: %s' % (url, str(e)[:100])
    return None, last


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--tx', required=True, help='Base tx hash (0x...)')
    ap.add_argument('--pay-to', required=True, help='payTo from the 402 challenge')
    ap.add_argument('--min-amount', type=int, default=0,
                    help='minimum raw USDC amount (6 decimals) from the challenge')
    ap.add_argument('--asset', default=USDC_BASE, help='token contract (default Base USDC)')
    a = ap.parse_args()

    tx = a.tx.lower()
    pay_to = '0x' + a.pay_to.lower().replace('0x', '').rjust(64, '0')
    asset = a.asset.lower()

    rec, src = receipt(tx)
    if not rec:
        print('NOT VERIFIED: %s' % src)
        return 2
    print('receipt from', src, 'block', int(rec.get('blockNumber', '0x0'), 16),
          'status', rec.get('status'))

    if a.min_amount and int(rec.get('status', '0x0'), 16) != 1:
        print('NOT VERIFIED: transaction reverted')
        return 1

    total = 0
    hits = 0
    for log in rec.get('logs', []):
        topics = [t.lower() for t in log.get('topics', [])]
        if log.get('address', '').lower() != asset or not topics or topics[0] != TRANSFER:
            continue
        if len(topics) < 3 or topics[2] != pay_to:
            continue
        value = int(log.get('data', '0x0'), 16)
        total += value
        hits += 1
        print('  Transfer to payTo: %d raw (%.6f USDC) from 0x%s'
              % (value, value / 1e6, topics[1][-40:]))

    if hits == 0:
        print('NOT VERIFIED: no %s Transfer log to payTo %s in this tx' % (a.asset, a.pay_to))
        return 1
    if a.min_amount and total < a.min_amount:
        print('NOT VERIFIED: received %d raw < quoted %d raw' % (total, a.min_amount))
        return 1
    print('VERIFIED: %d raw (%.6f USDC) settled to payTo' % (total, total / 1e6))
    return 0


if __name__ == '__main__':
    sys.exit(main())
