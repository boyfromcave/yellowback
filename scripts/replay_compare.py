#!/usr/bin/env python3
# Copyright (c) 2026 The Ycash developers
# Distributed under the MIT software license, see the accompanying
# file COPYING or https://www.opensource.org/licenses/mit-license.php .
"""Compare the chain state of two nodes at one height (beta7 plan, T.1.5, TR-8a).

  scripts/replay_compare.py collect --line ycash6|ycash-dd|kogany --rpc HOST:PORT --auth FILE
                                    --height HEIGHT --addresses FILE --out FILE [--state-digest FILE]
  scripts/replay_compare.py compare A.json B.json [--digest-tool BIN] [--yed-not-served] [--table FILE]

`collect` only reads. The node's tip must be exactly HEIGHT. For a ycashd: replay with
-stopatheight=HEIGHT, then restart with -connect=0 and without -stopatheight. It needs
-insightexplorer=1 with -txindex=1 for the addresses, and -yellowback=1 for the YED state. The address
file has 200 addresses, one on each line, the same for every node. For a koganyd, --state-digest is
the report of kogany's state_digest tool (ZS-10a) on the stopped node's directory.

`compare` prints one row for each value of T.1.5. A is the baseline (beta6), B is beta7; for a koganyd
and a ycash6 the order does not matter.

  equal          both nodes gave the same value for the same block
  DIFFERENT      both gave it and it is not the same
  NOT COMPARED   a side did not give it, or it shows nothing (no address has a coin); the row says why
  none           T.1.5 has no such value for this pair; the row says why

EQUAL needs every row "equal" or "none". Where neither node serves yed_getstatehash, --yed-not-served
says that this is expected (before the YED module starts).

`compare` exits with 0: EQUAL. 1: DIFFERENT. 2: NOT COMPARED, REFUSED or an error. Python 3.11 or
later, standard library only.
"""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from scan_pq_forms import SCRIPT_SHA256 as SCAN_SHA256  # noqa: E402
from scan_pq_forms import Refused, Rpc, RpcError, ScanError, version_of  # noqa: E402

with open(os.path.abspath(__file__), 'rb') as _f:       # at the start, so that it is the code that runs
    SCRIPT_SHA256 = hashlib.sha256(_f.read()).hexdigest()
SCRIPTS = {'replay_compare.py': SCRIPT_SHA256, 'scan_pq_forms.py': SCAN_SHA256}      # the second one is imported

FORMAT = 'ycash-replay-snapshot-1'
LINES = ('ycash6', 'ycash-dd', 'kogany')
PAIRS = {('ycash6', 'ycash6'), ('ycash-dd', 'ycash-dd'), ('kogany', 'kogany'), ('kogany', 'ycash6')}
ADDRESSES = 200
EQUAL, DIFFERENT, MISSING, NONE = 'equal', 'DIFFERENT', 'NOT COMPARED', 'none'
UTXO_FIELDS = ('address', 'txid', 'outputIndex', 'script', 'satoshis', 'height')


# ---------------------------------------------------------------- collect

def read_addresses(path, fewer):
    with open(path) as f:
        addresses = [line.strip() for line in f if line.strip() and not line.startswith('#')]
    if len(set(addresses)) != len(addresses):
        raise Refused('%s names an address twice' % path)
    if not addresses or (len(addresses) != ADDRESSES and not fewer):
        raise Refused('%s has %d addresses, T.1.5 asks for %d' % (path, len(addresses), ADDRESSES))
    return addresses


def fields(answer, names, source):
    missing = [n for n in names if not isinstance(answer, dict) or answer.get(n) is None]
    if missing:
        raise ScanError('%s gave no %s' % (source, ', '.join(missing)))
    return {n: answer[n] for n in names}


def pools(answer):
    """{name: zatoshi} for every value pool; a pool the node does not monitor has no value."""
    if not isinstance(answer, list) or not answer:
        raise ScanError('no list of pools')
    out = {}
    for pool in answer:
        name = str(next((pool[k] for k in ('id', 'pqscheme', 'tag') if k in pool), None))
        if name == 'None' or name in out:
            raise ScanError('a pool without a name of its own')
        out[name] = pool.get('chainValueZat') if pool.get('monitored') is True else None
        if type(out[name]) is not int:
            raise ScanError('the node does not know the value of pool %s' % name)
    return out


def transparent_pools(answer):
    fields(answer, ('transparent', 'pools', 'pq_by_scheme'), 'transparentPools')
    out = {'transparent': pools([dict(answer['transparent'], id='transparent')])['transparent']}
    for part in ('pools', 'pq_by_scheme', 'vault_by_module'):
        if part in answer:
            out.update({'%s:%s' % (part, k): v for k, v in pools(answer[part]).items()})
    return out


def yugen(answer, height):
    if fields(answer, ('tip_height',), 'yugen_getinfo')['tip_height'] != height:
        raise ScanError('the answer is for height %s' % answer['tip_height'])
    out = fields(answer, ('active', 'activation_height'), 'yugen_getinfo')
    names = ('tree_size', 'root', 'pool_balance_zat')
    if 0 <= out['activation_height'] <= height or any(n in answer for n in names):
        out.update(fields(answer, names, 'yugen_getinfo'))
    return out


def utxos(node, addresses):
    out = []
    for address in addresses:
        answer = node.call('getaddressutxos', {'addresses': [address]})
        if not isinstance(answer, list):
            raise ScanError('getaddressutxos gave no list for %s' % address)
        for coin in answer:
            coin = fields(coin, UTXO_FIELDS, 'getaddressutxos')
            if coin['address'] != address:
                raise ScanError('getaddressutxos gave a coin of another address for %s' % address)
            out.append([coin[n] for n in UTXO_FIELDS])
    return sorted(out, key=lambda c: (c[5], c[1], c[2]))


def collect(node, line, height, addresses, state_digest=None, first=0):
    def tip():
        info = node.call('getblockchaininfo')
        return info, (info['blocks'], info['bestblockhash'])

    info, before = tip()
    if before[0] != height:
        raise Refused('the tip of the node is %d, not %d' % (before[0], height))
    best = before[1]
    if not 0 <= first <= height:
        raise Refused('--from %d is not between 0 and %d' % (first, height))
    snapshot = {'format': FORMAT, 'scripts': SCRIPTS, 'line': line, 'version': version_of(node),
                'height': height, 'hash': best, 'genesis': node.call('getblockhash', 0), 'first': first,
                'addresses': hashlib.sha256('\n'.join(addresses).encode()).hexdigest(),
                'address_count': len(addresses), 'values': {}}
    try:
        snapshot['build'] = node.call('getinfo').get('build')
    except RpcError:
        snapshot['build'] = None

    def value(name, get):
        try:
            snapshot['values'][name] = {'value': get()}
        except (ScanError, KeyError, TypeError, AttributeError) as e:
            snapshot['values'][name] = {'error': '%s: %s' % (type(e).__name__, e) if not isinstance(e, ScanError)
                                        else str(e), 'not_served': isinstance(e, RpcError) and e.code == -32601}

    def coin_set():
        answer = fields(node.call('gettxoutsetinfo'), ('height', 'bestblock', 'txouts', 'total_amount',
                                                       'hash_serialized'), 'gettxoutsetinfo')
        at(answer.pop('height'), answer.pop('bestblock'))
        return answer

    def at(got_height, got_hash):
        if (got_height, got_hash) != before:
            raise ScanError('the answer is for block %s %s' % (got_height, got_hash))

    def vault():
        answer = fields(node.call('vault_getinfo'), ('height', 'statehash'), 'vault_getinfo')
        at(answer['height'], best)
        return answer['statehash']

    def yed():
        answer = fields(node.call('yed_getstatehash'), ('height', 'blockhash', 'statehash'), 'yed_getstatehash')
        at(answer['height'], answer['blockhash'])
        return answer['statehash']

    def digest():
        if state_digest is None:
            raise ScanError('no --state-digest was given')
        with open(state_digest) as f:
            return f.read()

    value('block hashes', lambda: [node.call('getblockhash', h) for h in range(first, height + 1)])
    if line == 'kogany':
        value('state digest', digest)
    else:
        value('coin set', coin_set)
    value('vault state', vault)
    value('YED state', yed)
    value('valuePools', lambda: pools(info['valuePools']))
    value('transparentPools', lambda: transparent_pools(info['transparentPools']))
    value('Yugen state', lambda: yugen(node.call('yugen_getinfo'), height))
    value('address coins', lambda: utxos(node, addresses))
    if tip()[1] != before:
        raise ScanError('the tip of the node moved while it was read')
    return snapshot


# ---------------------------------------------------------------- compare

def compare_pools(a, b, either):
    """A pool only one side knows must be zero, and only the new build may know more."""
    only_a, only_b = sorted(set(a) - set(b)), sorted(set(b) - set(a))
    wrong = ['%s: %d and %d' % (k, a[k], b[k]) for k in sorted(set(a) & set(b)) if a[k] != b[k]]
    wrong += ['%s only in A: %d' % (k, a[k]) for k in only_a if a[k] or not either]
    wrong += ['%s only in B: %d' % (k, b[k]) for k in only_b if b[k]]
    if wrong:
        return DIFFERENT, '; '.join(wrong)
    note = '%d pools' % len(set(a) & set(b))
    for name, keys in (('A', only_a), ('B', only_b)):
        if keys:
            note += '; only in %s and zero: %s' % (name, ', '.join(keys))
    return EQUAL, note


def first_difference(a, b, first=0):
    for i, (x, y) in enumerate(zip(a, b)):
        if x != y:
            return 'first at %d: %s and %s' % (first + i, x, y)
    return '%d and %d entries' % (len(a), len(b))


def compare_digests(tool, a, b):
    """kogany's own tool compares the two reports; it knows which rows may differ."""
    if not tool:
        return MISSING, 'no --digest-tool was given'
    with tempfile.TemporaryDirectory(prefix='tr8-digest-') as d:
        paths = [os.path.join(d, n) for n in ('a', 'b')]
        for path, text in zip(paths, (a, b)):
            with open(path, 'w') as f:
                f.write(text)
        done = subprocess.run([tool] + paths, capture_output=True, text=True)
    # Every line: it also names differing node files, which its exit code does not count.
    said = ' / '.join(line for line in done.stdout.splitlines() + done.stderr.splitlines() if line.strip())
    return {0: EQUAL, 1: DIFFERENT}.get(done.returncode, MISSING), said


def digest_is_of(text, height, block_hash):
    """The report's own tip line must name the height and the hash of the snapshot."""
    return any(line.split()[:3] == ['tip', str(height), block_hash] for line in text.splitlines())


def compare(a, b, digest_tool=None, yed_not_served=False):
    for snapshot in (a, b):
        if snapshot.get('format') != FORMAT:
            raise Refused('a file is not a snapshot of this script')
    pair = (a['line'], b['line'])
    cross = pair[0] != pair[1]
    if tuple(sorted(pair)) not in PAIRS:
        raise Refused('T.1.5 does not compare %s with %s' % pair)
    for name, text in (('genesis', 'networks'), ('height', 'heights'), ('addresses', 'address lists'),
                       ('first', 'ranges of block hashes')):
        if a[name] != b[name]:
            raise Refused('the snapshots have different %s: %s and %s' % (text, a[name], b[name]))
    rows = []

    def row(name, judge):
        sides = [s['values'].get(name, {'error': 'not in the snapshot'}) for s in (a, b)]
        lost = ['%s: %s' % (n, s['error']) for n, s in zip('AB', sides) if 'value' not in s]
        if lost:
            rows.append((name, MISSING, '; '.join(lost)))
        else:
            rows.append((name,) + judge(sides[0]['value'], sides[1]['value']))

    def same(note):
        return lambda x, y: (EQUAL, note(x)) if x == y else (DIFFERENT, '%s and %s' % (x, y))

    def drop(name, why):
        rows[-1] = (name, NONE, why)

    def not_served(name):
        return all(s['values'].get(name, {}).get('not_served') is True for s in (a, b))

    hashes = 'heights %d to %d' % (a['first'], a['height'])
    row('block hashes', lambda x, y: (EQUAL, hashes) if x == y and len(x) == a['height'] - a['first'] + 1
        and x[-1] == a['hash'] else (DIFFERENT, first_difference(x, y, a['first'])))
    if cross:
        rows.append(('coin set', NONE, 'kogany has no gettxoutsetinfo; compare koganyd beta6 with beta7 by state digest'))
    elif a['line'] == 'kogany':
        def digests(x, y):
            for name, s, text in (('A', a, x), ('B', b, y)):
                if not digest_is_of(text, s['height'], s['hash']):
                    return MISSING, '%s: the report is not of block %d %s' % (name, s['height'], s['hash'])
            return compare_digests(digest_tool, x, y)
        row('state digest', digests)
    else:
        row('coin set', same(lambda x: '%(txouts)s coins, %(total_amount)s YEC, %(hash_serialized)s' % x))
    row('vault state', same(str))
    row('YED state', same(str))
    if yed_not_served and not_served('YED state'):
        drop('YED state', 'served by neither node, as --yed-not-served says')
    for name in ('valuePools', 'transparentPools'):
        row(name, lambda x, y: compare_pools(x, y, cross))
    row('Yugen state', same(lambda x: ', '.join('%s %s' % i for i in x.items())))
    if a['line'] == 'ycash-dd' and not_served('Yugen state'):
        drop('Yugen state', 'ycash-dd has no Yugen')

    def coins(x, y):
        if x != y:
            return DIFFERENT, first_difference(x, y)
        if not x:
            return MISSING, 'none of the %d addresses has a coin on either node: the list shows nothing' % a['address_count']
        return EQUAL, '%d coins at %d of %d addresses' % (len(x), len({c[0] for c in x}), a['address_count'])
    row('address coins', coins)
    if a['hash'] != b['hash']:             # then no other row is about the same chain
        rows = [r if r[0] == 'block hashes' or r[1] == NONE else (r[0], MISSING, 'the tips are different blocks')
                for r in rows]
    states = [r[1] for r in rows]
    return rows, DIFFERENT if DIFFERENT in states else MISSING if MISSING in states else 'EQUAL'


def scripts_of(scripts):
    return ', '.join('%s SHA-256 %s' % i for i in scripts.items()) or 'an unknown script'


def table(a, b, rows, result):
    out = ['Height %d, hash %s%s' % (a['height'], a['hash'], '' if a['hash'] == b['hash'] else ' and ' + b['hash'])]
    for name, s in (('A', a), ('B', b)):
        out.append('%s: %s, %s, build %s; recorded by %s' % (name, s['line'], s['version'], s['build'],
                                                             scripts_of(s.get('scripts') or {})))
    out.append('Compared by ' + scripts_of(SCRIPTS))
    out += ['', '| Value | Result | Detail |', '|---|---|---|']
    out += ['| %s | %s | %s |' % (n, s, d.replace('|', '\\|').replace('\n', ' ')) for n, s, d in rows]
    return out + ['', 'RESULT at height %d: %s' % (a['height'], result)]


def main(argv=None, out=print):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = ap.add_subparsers(dest='command', required=True)
    c = sub.add_parser('collect')
    c.add_argument('--line', required=True, choices=LINES)
    c.add_argument('--rpc', required=True, metavar='HOST:PORT')
    c.add_argument('--auth', required=True, metavar='FILE')
    c.add_argument('--height', required=True, type=int)
    c.add_argument('--addresses', required=True, metavar='FILE')
    c.add_argument('--fewer-addresses', action='store_true', help='for tests: accept a list that is not 200 long')
    c.add_argument('--from', dest='first', type=int, default=0, help='first height of the block hashes (default 0)')
    c.add_argument('--state-digest', metavar='FILE')
    c.add_argument('--timeout', type=float, default=1800, help='seconds to wait for one answer')
    c.add_argument('--out', required=True, metavar='FILE')
    m = sub.add_parser('compare')
    m.add_argument('a')
    m.add_argument('b')
    m.add_argument('--digest-tool', metavar='BIN')
    m.add_argument('--yed-not-served', action='store_true')
    m.add_argument('--table', metavar='FILE')
    args = ap.parse_args(argv)
    try:
        if args.command == 'collect':
            node = Rpc(args.rpc, args.auth, timeout=args.timeout)
            snapshot = collect(node, args.line, args.height, read_addresses(args.addresses, args.fewer_addresses),
                               args.state_digest, args.first)
            with open(args.out, 'w') as f:
                json.dump(snapshot, f)
            for name, v in snapshot['values'].items():
                out('%-18s %s' % (name, 'read' if 'value' in v else 'NOT READ: ' + v['error']))
            return 0
        snapshots = []
        for path in (args.a, args.b):
            with open(path) as f:
                snapshots.append(json.load(f))
        rows, result = compare(*snapshots, digest_tool=args.digest_tool, yed_not_served=args.yed_not_served)
        text = table(*snapshots, rows, result)
        for line in text:
            out(line)
        if args.table:
            with open(args.table, 'w') as f:
                f.write('\n'.join(text) + '\n')
        return {'EQUAL': 0, DIFFERENT: 1}.get(result, 2)
    except Exception as e:                 # any other end would leave with 1, which means "DIFFERENT"
        out('%s: %s' % ('REFUSED' if isinstance(e, Refused) else 'ERROR', e if isinstance(e, ScanError) else repr(e)))
        out('NOT COMPARED')
        return 2


if __name__ == '__main__':
    sys.exit(main())
