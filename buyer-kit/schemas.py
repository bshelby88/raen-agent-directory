"""Export the RAEN SKU ladder as ready-to-import tool schemas for agent runtimes.

No dependencies. Reads kit.json (prices decoded from LIVE 402 challenges) and
prints tool definitions an autonomous agent can register directly:

  python3 schemas.py                 # MCP tools/list entries (JSON array)
  python3 schemas.py --format openai  # OpenAI function-calling tools
  python3 schemas.py --format jsonl   # one tool per line + x402 payment metadata

inputSchema is INFERRED from the working example request recorded in kit.json.
For raen-mcp-gateway tools the live `tools/list` at https://raen-mcp-gateway.fly.dev/mcp
is authoritative - fetch it when you need exact argument schemas.
"""
import json
import sys


def jtype(v):
    if isinstance(v, bool):
        return 'boolean'
    if isinstance(v, (int, float)):
        return 'number'
    if isinstance(v, list):
        return 'array'
    if isinstance(v, dict):
        return 'object'
    return 'string'


def schema_from(example):
    if not isinstance(example, dict) or not example:
        return {'type': 'object', 'properties': {}, 'additionalProperties': True}
    props = {k: {'type': jtype(v)} for k, v in example.items()}
    return {'type': 'object', 'properties': props, 'required': list(example.keys())}


def tool_name(e):
    if e['service'] == 'raen-mcp-gateway':
        return e.get('sku') or 'raen_tool'
    return f"{e['service']}_{e.get('sku') or 'call'}".replace('-', '_')


def schema_for(e):
    body = e.get('request_body') or {}
    if e['service'] == 'raen-mcp-gateway':
        args = ((body.get('params') or {}).get('arguments')) or {}
        s = schema_from(args)
        s['additionalProperties'] = True
        return s
    return schema_from(body)


def description(e):
    d = (e.get('description') or '').split(' \u2014 ')[0].strip()
    return (f"{d} Price ${e['price_usdc']:.3f} USDC (x402 exact, Base). "
            f"{e.get('method', 'POST')} {e['route']}")


def x402(e):
    return {'route': e['route'], 'method': e.get('method', 'POST'),
            'price_usdc': e['price_usdc'], 'amount_raw': e['amount_raw'],
            'scheme': e['scheme'], 'network': e['network'],
            'asset': e.get('asset'), 'payTo': e.get('payTo'),
            'curl': e.get('curl')}


def main(argv):
    fmt = 'mcp'
    if '--format' in argv:
        fmt = argv[argv.index('--format') + 1]
    if fmt not in ('mcp', 'openai', 'jsonl'):
        print('--format must be mcp, openai or jsonl', file=sys.stderr)
        return 2
    try:
        kit = json.load(open('kit.json', encoding='utf-8'))
    except OSError:
        print('kit.json not found - run this from the buyer-kit directory', file=sys.stderr)
        return 1
    out = []
    for e in kit.get('entries', []):
        base = {'name': tool_name(e), 'description': description(e), 'inputSchema': schema_for(e)}
        if fmt == 'mcp':
            out.append(base)
        elif fmt == 'openai':
            out.append({'type': 'function',
                        'function': {'name': base['name'], 'description': base['description'],
                                     'parameters': base['inputSchema']}})
        else:
            row = dict(base)
            row['x402'] = x402(e)
            out.append(row)
    if fmt == 'jsonl':
        for o in out:
            print(json.dumps(o))
    else:
        print(json.dumps(out, indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
