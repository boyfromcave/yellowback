#!/usr/bin/env python3
# Copyright (c) 2026 The Ycash developers
# Distributed under the MIT software license, see the accompanying
# file COPYING or https://www.opensource.org/licenses/mit-license.php .
"""Look for coins and spends that already have one of beta7's new forms (beta7 plan, TR-8a, MS-10).

  scripts/scan_pq_forms.py --network NAME --rpc HOST:PORT --auth FILE --from HEIGHT [--to HEIGHT]
                           [--tx-rpc HOST:PORT --tx-auth FILE] [--state FILE] [--pause SECONDS] [--json FILE]

Read-only. FILE for --auth is the node's cookie, or a file with "user:password". Blocks and
transactions are fetched as raw bytes and parsed here; hashes, links, Merkle roots and the ids of
looked-up transactions are checked. Proof of work is not.

Findings:

  out-bonsai          an output 20 <32> 53 c2 (scheme 3)
  out-multisig        an output 20 <32> 52 c3
  vault-scheme3       a vault or intent script whose owner slot names scheme 3
  script-scheme3      any other output, scriptSig or P2SH redeem script with OP_CHECKPQSIG after a 3
  script-c3           any other output, scriptSig or P2SH redeem script with opcode 0xc3
  tag-scheme3         a coinbase price tag (version 2) that names payout scheme 3
  spend-empty         a post-quantum coin (scheme 1, 2 or 3) spent with an empty scriptSig
  spend-0x11          a signature that ends in 0x11
  spend-of-form       a spend of a coin whose script, or redeem script, is one of the forms above

Findings that a person must judge:

  script-not-judged   OP_CHECKPQSIG without a scheme pushed directly before it
  spend-not-judged    a spend with post-quantum opcodes whose scriptSig is not push-only
  coin-unknown        a deposit in a Yugen bundle of a coin the node does not know (consensus skips it)

Not visible: the conditions of a P2SH coin that is not spent yet. The result says so.

Transfers inside a Yugen bundle are read too; the chain may have skipped them.

Every spent output is looked up, which needs a transaction index: ycashd with -txindex=1, or koganyd.
--tx-rpc names a second node of the same network for this. --state makes the scan resumable, by the
same file of this script only: every record holds its SHA-256.

Exit 0: whole range scanned, nothing found. 1: whole range scanned, findings. 2: REFUSED or an error,
3: interrupted; the range is then NOT complete. Python 3.11 or later, standard library only.
"""

import argparse
import base64
import collections
import hashlib
import http.client
import json
import os
import sys
import time

# Raise it whenever a form is added or its test changes: an older state file is then refused.
FORMS_VERSION = 2

OP_PUSHDATA1, OP_PUSHDATA2, OP_PUSHDATA4 = 0x4c, 0x4d, 0x4e
OP_CHECKPQSIG, OP_CHECKPQMULTISIG = 0xc2, 0xc3
SHARED_MARKER = 0x11
# The size of the last chunk of a signature with its hash type: 7,857, 667 and 7,813 bytes in 520s.
LAST_SIG_CHUNKS = {57: 1, 147: 2, 13: 3}

with open(os.path.abspath(__file__), 'rb') as _f:       # at the start, so that it is the code that runs
    SCRIPT_SHA256 = hashlib.sha256(_f.read()).hexdigest()

LIMITS = 'Not visible, so not covered: the conditions of a P2SH coin that is not spent yet.'

OVERWINTER_GROUP, SAPLING_GROUP, YUGEN_GROUP = 0x03C48270, 0x892F2085, 0x59474E47


class ScanError(Exception):
    pass


class Refused(ScanError):
    pass


class UnknownCoin(Refused):
    """The node has an index and does not know this coin."""


class RpcError(ScanError):
    def __init__(self, method, error):
        super().__init__('%s: %s' % (method, error))
        self.code = error.get('code') if isinstance(error, dict) else None
        self.text = str(error.get('message', '')) if isinstance(error, dict) else str(error)


# ---------------------------------------------------------------- node

class Rpc:
    """One connection, one question at a time."""

    def __init__(self, address, auth, timeout=120, pause=0.0):
        host, _, port = address.rpartition(':')
        self.address, self.auth_file, self.pause = address, auth, pause
        self.http = http.client.HTTPConnection(host or '127.0.0.1', int(port), timeout=timeout)

    def call(self, method, *params):
        if self.pause:
            time.sleep(self.pause)
        with open(self.auth_file) as f:        # read each time: a restarted node has a new cookie
            auth = base64.b64encode(f.read().strip().encode()).decode()
        body = json.dumps({'jsonrpc': '1.0', 'id': 1, 'method': method, 'params': list(params)})
        headers = {'Authorization': 'Basic ' + auth, 'Content-Type': 'application/json'}
        for attempt in (1, 2):
            try:
                self.http.request('POST', '/', body, headers)
                response = self.http.getresponse()
                data = response.read()
                break
            except (OSError, http.client.HTTPException) as e:
                self.http.close()              # an idle connection may have been closed: once more
                if attempt == 2:
                    raise ScanError('%s: no answer from %s: %s' % (method, self.address, e)) from None
        if response.status == 401:
            raise ScanError('%s refuses the user and password in the --auth file' % self.address)
        try:
            answer = json.loads(data, parse_float=str)
        except ValueError:
            raise ScanError('%s: HTTP %d and no JSON from %s' % (method, response.status, self.address)) from None
        if not isinstance(answer, dict) or answer.get('error') is not None:
            raise RpcError(method, answer.get('error') if isinstance(answer, dict) else answer)
        if 'result' not in answer:
            raise ScanError('%s: an answer without a result' % method)
        return answer['result']


# ---------------------------------------------------------------- bytes

def sha256d(data):
    return hashlib.sha256(hashlib.sha256(data).digest()).digest()


def show(hash_bytes):
    return hash_bytes[::-1].hex()


class Reader:
    def __init__(self, data):
        self.data, self.at = data, 0

    def take(self, n):
        end = self.at + n
        if end > len(self.data):
            raise ScanError('the data ends at byte %d, %d more are needed' % (len(self.data), end - len(self.data)))
        out = self.data[self.at:end]
        self.at = end
        return out

    def uint(self, n):
        return int.from_bytes(self.take(n), 'little')

    def size(self):
        first = self.uint(1)
        return first if first < 253 else self.uint({253: 2, 254: 4, 255: 8}[first])

    def var(self):
        return self.take(self.size())


class Tx:
    """txid (memory order), vin [(txid, n, scriptSig)], vout [script], records of a Yugen bundle."""
    __slots__ = ('txid', 'vin', 'vout', 'records', 'bundle')

    def coins(self):
        """The scripts of the coins at this txid: a bundle's coins are its records' outputs."""
        return [s for _, outs in self.records for s in outs] if self.bundle else self.vout

    def is_coinbase(self):
        return len(self.vin) == 1 and self.vin[0][0] == bytes(32) and self.vin[0][1] == 0xffffffff


def read_tx(r):
    start = r.at
    header = r.uint(4)
    overwintered, version = header >> 31, header & 0x7fffffff
    group = r.uint(4) if overwintered else None
    if overwintered and (version, group) not in ((3, OVERWINTER_GROUP), (4, SAPLING_GROUP), (4, YUGEN_GROUP)):
        raise ScanError('a transaction of version %d, group %08x, which this script cannot read' % (version, group))
    v4 = overwintered and version == 4
    tx = Tx()
    tx.vin = []
    for _ in range(r.size()):
        prev = r.take(32), r.uint(4)
        tx.vin.append(prev + (r.var(),))
        r.take(4)
    tx.vout = []
    for _ in range(r.size()):
        r.take(8)
        tx.vout.append(r.var())
    r.take(4)
    if overwintered:
        r.take(4)
    spends = outputs = 0
    if v4:
        r.take(8)
        spends = r.size()
        r.take(384 * spends)
        outputs = r.size()
        r.take(948 * outputs)
    if version >= 2:
        joinsplits = r.size()
        if joinsplits:
            r.take((1698 if v4 else 1802) * joinsplits + 32 + 64)
    if spends or outputs:
        r.take(64)
    tx.records, tx.bundle = [], False
    if group == YUGEN_GROUP:
        field = r.var()
        body = r.data[start:r.at]
        r.var(), r.var()                       # the two proofs, which the id does not cover
        tx.txid = sha256d(body + b'\0\0')
        if field[:1] == b'\x80':
            tx.bundle, tx.records = True, read_bundle(field)
    else:
        tx.txid = sha256d(r.data[start:r.at])
    return tx


def read_bundle(field):
    """[(inputs, output scripts)] for each transfer of a Yugen bundle (ycash6 src/primitives/yugen.h)."""
    r = Reader(field)
    r.take(1)
    r.take(129 * r.uint(1))
    for _ in range(r.uint(2)):
        r.take(r.uint(1))

    def node(depth):
        tag, k = r.uint(1), r.uint(1)
        if not 1 <= k <= 4 or tag > 1 or (tag == 1 and depth >= 5):
            raise ScanError('a Yugen bundle whose tree this script cannot read')
        if tag == 0 or k >= 2:
            r.take(2 * (3 if k <= 2 else 4))
        return k if tag == 0 else sum(node(depth + 1) for _ in range(k))

    records = []
    for _ in range(node(0)):
        flags = int.from_bytes(r.take(232)[2:4], 'little')
        value = int.from_bytes(r.take(8), 'little', signed=True) if flags & 16 else 0
        for package, memo in ((1, 4), (2, 8)):
            if flags & package:
                r.take(2186 if flags & memo else 1674)
        vin, vout = [], []
        if value:
            for _ in range(r.size()):
                r.take(8)
                vout.append(r.var())
        if value < 0:
            for _ in range(r.size()):
                prev = r.take(32), r.uint(4)
                vin.append(prev + (r.var(),))
        records.append((vin, vout))
    r.take(64)
    if r.at != len(field):
        raise ScanError('a Yugen bundle with %d bytes left over' % (len(field) - r.at))
    return records


class Block:
    __slots__ = ('hash', 'prev', 'txs')


def read_block(data):
    r = Reader(data)
    block = Block()
    r.take(4)
    block.prev, root = r.take(32), r.take(32)
    r.take(32 + 4 + 4 + 32)
    r.var()
    block.hash = sha256d(data[:r.at])
    block.txs = [read_tx(r) for _ in range(r.size())]
    if not block.txs:
        raise ScanError('a block without transactions')
    # Bytes after the last transaction are the Yugen proofs of the block (or nothing); the Merkle
    # root below proves that the list of transactions is whole.
    level = [tx.txid for tx in block.txs]
    if len(set(level)) != len(level):
        raise ScanError('a transaction is in the block twice')
    while len(level) > 1:
        level += level[-1:] * (len(level) % 2)
        level = [sha256d(level[i] + level[i + 1]) for i in range(0, len(level), 2)]
    if level[0] != root:
        raise ScanError('the transactions do not give the Merkle root of the header')
    return block


# ---------------------------------------------------------------- forms

def operations(script):
    """[(opcode, pushed bytes or None)] up to a push that runs past the end, and whether it was whole."""
    out, at, n = [], 0, len(script)
    while at < n:
        op = script[at]
        at += 1
        if op > OP_PUSHDATA4:
            out.append((op, None))
            continue
        if op < OP_PUSHDATA1:
            size = op
        else:
            width = {OP_PUSHDATA1: 1, OP_PUSHDATA2: 2, OP_PUSHDATA4: 4}[op]
            if at + width > n:
                return out, False
            size = int.from_bytes(script[at:at + width], 'little')
            at += width
        if at + size > n:
            return out, False
        out.append((op, script[at:at + size]))
        at += size
    return out, True


def number(op, data):
    """The script number a push leaves on the stack, in any encoding of at most five bytes, else None."""
    if op == 0x4f:
        return -1
    if 0x51 <= op <= 0x60:
        return op - 0x50
    if data is None or len(data) > 5:
        return None
    if not data:
        return 0
    n = int.from_bytes(data, 'little')
    if data[-1] & 0x80:
        return -(n & ~(0x80 << 8 * (len(data) - 1)))
    return n


def is_push(op):
    return op <= 0x60 and op != 0x50


def is_fixed(script, opcode, schemes):
    return len(script) == 35 and script[0] == 0x20 and script[33] - 0x50 in schemes and script[34] == opcode


def is_pq_coin(script):
    """Exactly 20 <32> OP_1|OP_2|OP_3 c2: the coin of which a shared-signature group is made."""
    return is_fixed(script, OP_CHECKPQSIG, (1, 2, 3))


def is_p2sh(script):
    return len(script) == 23 and script[:2] == b'\xa9\x14' and script[22] == 0x87


F = None                                       # any push
VAULT = (F, F, F, 0x6d, 0x75, 0x76, 0x51, 0x87, 0x63, 0x75, F, 0x51, 0xc0, 0x67, 0x76, 0x52, 0x87, 0x63, 0x75, F, 0xb1,
         0x75, F, F, 0xc2, 0x67, 0x76, 0x53, 0x87, 0x63, 0x75, F, 0xc1, 0x69, F, F, 0xc2, 0x67, 0x54, 0x88, F, 0xb1,
         0x68, 0x68, 0x68)
INTENT = (F, F, F, 0x6d, 0x75, 0x76, 0x51, 0x87, 0x63, 0x75, F, 0xb2, 0x67, 0x76, 0x52, 0x87, 0x63, 0x75, F, 0x52,
          0xc0, 0x67, 0x53, 0x88, F, 0xc1, 0x69, F, F, 0xc2, 0x68, 0x68)
SKELETONS = (('vault', VAULT, (23, 35)), ('intent', INTENT, (28,)))


def matches(ops, skeleton):
    return len(ops) == len(skeleton) and all(
        is_push(op) if want is F else op == want for (op, _), want in zip(ops, skeleton))


def forms(script, output=True):
    """[(kind, why)] for one script that can be, or was, evaluated: an output, or a scriptSig or redeem script."""
    if OP_CHECKPQSIG not in script and OP_CHECKPQMULTISIG not in script:
        return []
    if output and is_fixed(script, OP_CHECKPQSIG, (3,)):
        return [('out-bonsai', '20 <32> 53 c2: a post-quantum coin of scheme 3')]
    if output and is_fixed(script, OP_CHECKPQMULTISIG, (2,)):
        return [('out-multisig', '20 <32> 52 c3: a Falcon multisig coin')]
    ops, whole = operations(script)
    found = []
    note = '' if whole else '; the script ends inside a push'
    if script[:1] == b'\x6a':
        note += '; it begins with OP_RETURN, so nobody can spend it'
    after_three = [i for i, (op, _) in enumerate(ops) if op == OP_CHECKPQSIG and i and number(*ops[i - 1]) == 3]
    if after_three:
        for name, skeleton, slots in SKELETONS:
            if whole and matches(ops, skeleton) and any(number(*ops[i]) == 3 for i in slots):
                found.append(('vault-scheme3', 'the %s template with scheme 3 in its owner slot' % name))
                break
        else:
            found.append(('script-scheme3', 'OP_CHECKPQSIG after a 3, as operation %d%s' % (after_three[0], note)))
    computed = [i for i, (op, _) in enumerate(ops) if op == OP_CHECKPQSIG and not (i and is_push(ops[i - 1][0]))]
    if computed:
        found.append(('script-not-judged', 'OP_CHECKPQSIG as operation %d without a scheme pushed directly before it%s'
                      % (computed[0], note)))
    multi = [i for i, (op, _) in enumerate(ops) if op == OP_CHECKPQMULTISIG]
    if multi:
        found.append(('script-c3', 'opcode 0xc3 as operation %d, %s%s' % (
            multi[0], 'not the fixed output' if output else 'not in an output', note)))
    return found


def height_prefix(height):
    """CScript() << height, as BIP 34 wants it at the start of a coinbase scriptSig."""
    if height == 0:
        return b'\0'
    if height <= 16:
        return bytes([0x50 + height])
    n = height.to_bytes((height.bit_length() + 8) // 8, 'little')
    return bytes([len(n)]) + n


def tag_forms(script_sig, height):
    """The price tag (ycash6 src/yellowback/tag.cpp, FindTag): a byte search, the first pattern decides."""
    prefix = height_prefix(height)
    first, found = True, []
    for at in range(len(script_sig)):
        push = script_sig[at]
        if push not in (0x24, 0x31) or script_sig[at + 1:at + 5] != b'YED!':
            continue
        body = script_sig[at + 5:at + 5 + 45]
        deciding = first and script_sig.startswith(prefix) and at >= len(prefix)
        if at >= len(prefix):
            first = False
        if push == 0x31 and len(body) == 45 and body[0] == 2 and body[12] == 3:
            found.append(('tag-scheme3', 'a version 2 price tag at byte %d with payout scheme 3%s'
                          % (at, '' if deciding else '; a node does not read this one')))
    return found


def spend_forms(script_sig, spent):
    """[(kind, why)] for one input and the script of the coin it spends."""
    ops, whole = operations(script_sig)
    pushes = [data for _, data in ops if data is not None]
    redeem = pushes[-1] if is_p2sh(spent) and pushes and ops[-1][1] is not None and whole else None
    in_redeem = forms(redeem, output=False) if redeem is not None else []
    found = [(kind, 'the scriptSig: ' + why) for kind, why in forms(script_sig, output=False)]
    found += [(kind, 'the P2SH redeem script: ' + why) for kind, why in in_redeem]
    of = forms(spent) or in_redeem
    if of:
        found.append(('spend-of-form', 'spends a coin of the form %s' % ', '.join(sorted({k for k, _ in of}))))
    if not script_sig and is_pq_coin(spent):
        found.append(('spend-empty', 'an empty scriptSig on a post-quantum coin of scheme %d' % (spent[33] - 0x50)))
    # Complete in any order: the last chunk of a signature has 57, 147 or 13 bytes, and no opcode makes an item
    # of that length (hashes have 20 or 32 bytes, numbers at most 5), so one of these scripts pushes it.
    codes = [('scriptSig', ops), ('coin', operations(spent)[0])] + (
        [('redeem script', operations(redeem)[0])] if redeem is not None else [])
    post_quantum = any(op in (OP_CHECKPQSIG, OP_CHECKPQMULTISIG) for _, code in codes for op, _ in code)
    if post_quantum and not (whole and all(op <= 0x60 for op, _ in ops)):
        found.append(('spend-not-judged', 'the scriptSig of a spend with post-quantum opcodes does more than push data'))
    if is_p2sh(spent) and redeem is None:
        found.append(('spend-not-judged', 'the redeem script of this P2SH spend cannot be read from the scriptSig'))
    for where, code in codes:
        for i, (_, data) in enumerate(code):
            if data is None or data[-1:] != bytes([SHARED_MARKER]):
                continue
            if post_quantum and len(data) in LAST_SIG_CHUNKS:
                found.append(('spend-0x11', 'operation %d of the %s pushes the end of a scheme %d signature with 0x11; '
                              'the coin is %s' % (i, where, LAST_SIG_CHUNKS[len(data)],
                                                  'a post-quantum coin' if is_pq_coin(spent) else 'of another type')))
            elif where == 'scriptSig' and 9 <= len(data) <= 73 and data[0] == 0x30 and data[1] == len(data) - 3:
                found.append(('spend-0x11', 'operation %d is an ECDSA signature with hash type 0x11 (no new meaning)' % i))
    return found


# ---------------------------------------------------------------- scan

class Scan:
    def __init__(self, node, tx_node, cache=200_000):
        self.node, self.tx_node = node, tx_node
        self.coins, self.cache = collections.OrderedDict(), cache

    def check_index(self):
        """Refuse a node that cannot look up any transaction of the chain."""
        try:
            self.tx_node.call('getrawtransaction', '00' * 31 + '01', 0)
        except RpcError as e:
            if 'txindex' in e.text:
                raise Refused('the node at %s has no transaction index. Start it with -txindex=1, or name a node '
                              'that has one with --tx-rpc.' % self.tx_node.address) from None
        first = read_block(self.block_bytes(1))
        self.lookup(first.txs[0].txid)

    def block_bytes(self, height):
        data = self.node.call('getblock', self.node.call('getblockhash', height), 0)
        return bytes.fromhex(data)

    def lookup(self, txid):
        try:
            raw = self.tx_node.call('getrawtransaction', show(txid), 0)
        except RpcError as e:
            if e.code == -5 and 'txindex' not in e.text:
                raise UnknownCoin('the node at %s does not know transaction %s: %s'
                                  % (self.tx_node.address, show(txid), e.text)) from None
            raise Refused('the node at %s cannot look up transaction %s. It needs a full transaction index '
                          '(-txindex=1): %s' % (self.tx_node.address, show(txid), e.text)) from None
        r = Reader(bytes.fromhex(raw))
        tx = read_tx(r)
        if tx.txid != txid or r.at != len(r.data):
            raise ScanError('getrawtransaction %s gave another transaction' % show(txid))
        self.remember(tx)

    def remember(self, tx):
        self.coins[tx.txid] = tx.coins()
        if len(self.coins) > self.cache:
            self.coins.popitem(last=False)

    def spent(self, txid, n):
        if txid not in self.coins:
            self.lookup(txid)
        coins = self.coins[txid]
        if n >= len(coins):
            raise UnknownCoin('an input spends output %d of %s, which has %d' % (n, show(txid), len(coins)))
        return coins[n]

    def deposit_forms(self, txid, n, script_sig):
        """An input inside a bundle. Consensus skips the transfer if the coin does not exist
        (ycash6 src/yugen/state.cpp, S2), so that must not stop the scan."""
        try:
            spent = self.spent(txid, n)
        except UnknownCoin as e:
            return [('coin-unknown', 'a deposit of output %d of an unknown coin: %s' % (n, e))] + [
                (k, 'the scriptSig: ' + w) for k, w in forms(script_sig, output=False)]
        return spend_forms(script_sig, spent)

    def scan_block(self, height, block):
        """The findings of one block. Any lookup that fails raises, so the block is not counted."""
        found = []

        def add(tx, position, place, script, items):
            for kind, why in items:
                found.append({'height': height, 'block': show(block.hash), 'tx': show(tx.txid), 'position': position,
                              'place': place, 'kind': kind, 'why': why, 'script': script.hex()})

        for position, tx in enumerate(block.txs):
            if (position == 0) != tx.is_coinbase():
                raise ScanError('transaction %d of the block is not where a coinbase belongs' % position)
            skipped = '; inside a bundle, and the chain may have skipped this transfer'
            for i, script in enumerate(tx.vout):
                add(tx, position, 'vout %d' % i, script, forms(script))
            base = 0
            for t, (_, outs) in enumerate(tx.records):
                for i, script in enumerate(outs):
                    add(tx, position, 'transfer %d output %d (coin %d)' % (t, i, base + i), script,
                        [(k, w + skipped) for k, w in forms(script)])
                base += len(outs)
            if position == 0:
                add(tx, 0, 'vin 0', tx.vin[0][2], tag_forms(tx.vin[0][2], height))
            else:
                for i, (txid, n, script_sig) in enumerate(tx.vin):
                    add(tx, position, 'vin %d' % i, script_sig, spend_forms(script_sig, self.spent(txid, n)))
            for t, (vin, _) in enumerate(tx.records):
                for i, (txid, n, script_sig) in enumerate(vin):
                    add(tx, position, 'transfer %d input %d' % (t, i), script_sig,
                        [(k, w + skipped) for k, w in self.deposit_forms(txid, n, script_sig)])
            # Remembered in block order: a transaction can spend one that is earlier in its own block.
            self.remember(tx)
        return found


def version_of(node):
    info = node.call('getnetworkinfo')
    if not info.get('subversion'):
        raise ScanError('%s does not say its version' % node.address)
    return '%s (%s)' % (info['subversion'], info.get('version'))


def describe(f):
    script = f['script'] if len(f['script']) <= 160 else f['script'][:160] + '...'
    return 'FOUND height %d tx %s (number %d in the block) %s: %s: %s [%s]' % (
        f['height'], f['tx'], f['position'], f['place'], f['kind'], f['why'], script)


def save(path, state):
    if path:
        with open(path + '.new', 'w') as f:
            json.dump(state, f, indent=1)
            f.flush()
            os.fsync(f.fileno())
        os.replace(path + '.new', path)


def load(path, fresh):
    if not path or not os.path.exists(path):
        return fresh
    with open(path) as f:
        state = json.load(f)
    for key in ('script_sha256', 'forms_version', 'network', 'genesis', 'from'):
        if state.get(key) != fresh[key]:
            raise Refused('the state file %s has %s %r, this scan has %r: use another --state file'
                          % (path, key, state.get(key), fresh[key]))
    return state


def run(args, out):
    node = Rpc(args.rpc, args.auth, pause=args.pause)
    tx_node = Rpc(args.tx_rpc, args.tx_auth, pause=args.pause) if args.tx_rpc else node
    try:
        return scan_range(args, node, tx_node, out)
    finally:
        node.http.close()
        tx_node.http.close()


def scan_range(args, node, tx_node, out):
    versions = version_of(node)
    if tx_node is not node:
        versions += ', transactions from ' + version_of(tx_node)
    genesis = node.call('getblockhash', 0)
    if tx_node is not node and tx_node.call('getblockhash', 0) != genesis:
        raise Refused('the two nodes are on different networks')
    tip = node.call('getblockchaininfo')['blocks']
    last = tip if args.to is None else args.to
    if not 1 <= args.first <= last <= tip:
        raise Refused('the range %d to %d is not inside 1 to %d, the tip of the node' % (args.first, last, tip))
    scan = Scan(node, tx_node)
    scan.check_index()
    state = load(args.state, {'script_sha256': SCRIPT_SHA256, 'forms_version': FORMS_VERSION,
                              'network': args.network, 'genesis': genesis, 'from': args.first, 'next': args.first, 'last_hash': None, 'findings': [],
                              'versions': [], 'transactions': 0})
    if versions not in state['versions']:
        state['versions'].append(versions)
    if state['next'] > last + 1:
        raise Refused('the state file is already past height %d' % last)
    if state['next'] > args.first:
        if node.call('getblockhash', state['next'] - 1) != state['last_hash']:
            raise Refused('block %d is no longer the one that was scanned (a reorganisation): start again with a '
                          'new --state file' % (state['next'] - 1))
        out('resumed at height %d, %d findings so far' % (state['next'], len(state['findings'])))
        for f in state['findings']:
            out(describe(f))
    began, done = time.monotonic(), state['next']
    try:
        for height in range(state['next'], last + 1):
            try:
                expected = node.call('getblockhash', height)
                block = read_block(bytes.fromhex(node.call('getblock', expected, 0)))
                if show(block.hash) != expected:
                    raise ScanError('the header gives the hash %s, the node said %s' % (show(block.hash), expected))
                if state['last_hash'] is not None and show(block.prev) != state['last_hash']:
                    raise ScanError('the block does not follow the one scanned before it (a reorganisation)')
                found = scan.scan_block(height, block)
            except ScanError as e:
                e.args = ('height %d: %s' % (height, e),)
                raise
            for f in found:
                out(describe(f))
            state['findings'] += found
            state['transactions'] += len(block.txs)
            state['next'], state['last_hash'] = height + 1, expected
            if height % 500 == 0:
                save(args.state, state)
            if height % args.progress == 0:
                out('... height %d, %.0f blocks a second' % (height, (height + 1 - done) / max(time.monotonic() - began, 1e-9)))
        if node.call('getblockhash', last) != state['last_hash']:
            raise ScanError('block %d changed during the scan (a reorganisation)' % last)
        tip = node.call('getblockchaininfo')
        tip_line = 'height %d, hash %s' % (tip['blocks'], tip['bestblockhash'])
    except (ScanError, KeyboardInterrupt) as e:
        save(args.state, state)
        interrupted = isinstance(e, KeyboardInterrupt)
        out('%s: %s' % ('INTERRUPTED' if interrupted else 'REFUSED' if isinstance(e, Refused) else 'ERROR',
                        e if not interrupted else 'stopped by hand'))
        if state['next'] > args.first:
            out('NOT COMPLETE. Scanned: heights %d to %d of %d to %d (hash of %d: %s), %d findings.' % (
                args.first, state['next'] - 1, args.first, last, state['next'] - 1, state['last_hash'],
                len(state['findings'])))
        else:
            out('NOT COMPLETE. No height was scanned.')
        return 3 if interrupted else 2
    save(args.state, state)
    out('Network:   %s (genesis %s)' % (args.network, genesis))
    out('Node:      %s' % '; '.join(state['versions']))
    out('Script:    scan_pq_forms.py, SHA-256 %s' % SCRIPT_SHA256)
    out('Scanned:   heights %d to %d, %d blocks, %d transactions, forms version %d' % (
        args.first, last, last - args.first + 1, state['transactions'], FORMS_VERSION))
    out('Last block scanned: height %d, hash %s' % (last, state['last_hash']))
    out('Tip of the node:    %s' % tip_line)
    if state['findings']:
        kinds = collections.Counter(f['kind'] for f in state['findings'])
        out('FINDINGS: %d (%s)' % (len(state['findings']), ', '.join('%s %d' % k for k in sorted(kinds.items()))))
    else:
        out('Nothing found in this range.')
    out(LIMITS)
    if args.json:
        with open(args.json, 'w') as f:
            json.dump(dict(state, to=last, tip=tip['blocks'], tip_hash=tip['bestblockhash'], complete=True,
                           limits=LIMITS), f, indent=1)
    return 1 if state['findings'] else 0


def main(argv=None, out=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--network', required=True, help='the name to print, for example "fast testnet"')
    ap.add_argument('--rpc', required=True, metavar='HOST:PORT')
    ap.add_argument('--auth', required=True, metavar='FILE')
    ap.add_argument('--tx-rpc', metavar='HOST:PORT', help='another node, with a transaction index')
    ap.add_argument('--tx-auth', metavar='FILE')
    ap.add_argument('--from', dest='first', type=int, required=True, metavar='HEIGHT')
    ap.add_argument('--to', type=int, metavar='HEIGHT', help='default: the tip at the start')
    ap.add_argument('--state', metavar='FILE')
    ap.add_argument('--json', metavar='FILE', help='write the result of a complete scan')
    ap.add_argument('--pause', type=float, default=0.0, metavar='SECONDS', help='wait before each question')
    ap.add_argument('--progress', type=int, default=5000, metavar='BLOCKS')
    args = ap.parse_args(argv)
    if bool(args.tx_rpc) != bool(args.tx_auth):
        ap.error('--tx-rpc and --tx-auth go together')
    out = out or (lambda line: print(line, flush=True))
    try:
        return run(args, out)
    except Exception as e:                 # any other end would leave with 1, which means "findings"
        out('%s: %s' % ('REFUSED' if isinstance(e, Refused) else 'ERROR', e if isinstance(e, ScanError) else repr(e)))
        out('NOT COMPLETE. This run gives no result.')
        return 2


if __name__ == '__main__':
    sys.exit(main())
