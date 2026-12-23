#!/usr/bin/env python3
# Copyright (c) 2026 The Ycash developers
# Distributed under the MIT software license, see the accompanying
# file COPYING or https://www.opensource.org/licenses/mit-license.php .
"""Tests of scan_pq_forms.py and replay_compare.py that need no node: python3 scripts/test_replay_tools.py

The scripts below are rows of the merged vector files, by name: ycash6 src/test/data/ at 70063b524 and later
(pq_shared_vectors, pq_bonsai_vectors, vault_vectors, yellowback_tag_vectors, yellowback_pq_vectors) and
scripts/data/pq_multisig_static.json. With YCASH6_TEST_DATA=<that directory> every row of the shared and
Bonsai files is read as well.
"""

import base64
import copy
import hashlib
import http.server
import json
import os
import struct
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import replay_compare as rc  # noqa: E402
import scan_pq_forms as scan  # noqa: E402

H = bytes.fromhex
with open(os.path.join(HERE, 'data', 'pq_multisig_static.json')) as _f:
    STATIC = json.load(_f)
MULTISIG = H(STATIC['policies'][0]['script'])
BONSAI = H('20bda93a634062abaa4d21388c94bf1264ff3c00eb1355c79a3d78f1997c13603053c2')      # keys[0], hd-0
VAULT = ('04575945432081b192e91f79be078b0430e4a8ddd0abf60dc6f0fc96a4eefd6d7586d76f15c20290006d75765187637520b97b8d54'
         'e00798efbcf1ef513d398554570042984498bffff3cd3b2b2a3bd7fd51c067765287637502e803b17520c554ba62cf5f3a25601f8d'
         '6d0e6ff2ce41f3917407402ca623dd83e292e6b258%sc267765387637520b97b8d54e00798efbcf1ef513d39855457004298449'
         '8bffff3cd3b2b2a3bd7fdc16920c554ba62cf5f3a25601f8d6d0e6ff2ce41f3917407402ca623dd83e292e6b258%sc26754880'
         '0b1686868')                                                                       # vaults, bridge-default
INTENT = ('045759454320a63b491a4ae9d7b8091738ae0af7cfe0ac2c23357bfa606ab9a6e724e8335c2e203b10acc1ec466156e1f588238110'
          'bff8431b0de01187b65060636d155faeafd46d757651876375029000b26776528763752081b192e91f79be078b0430e4a8ddd0abf'
          '60dc6f0fc96a4eefd6d7586d76f15c252c067538820b97b8d54e00798efbcf1ef513d398554570042984498bffff3cd3b2b2a3bd7'
          'fdc16920c554ba62cf5f3a25601f8d6d0e6ff2ce41f3917407402ca623dd83e292e6b258%sc26868')   # intents, bridge-default
HASH = '948fe603f61dc036b5c596dc09fe3ce3f3d30dc90f024c85f3c82db2ccab679d'
CHANNEL = ('6320' + HASH + '%sc269210279be667ef9dcbbac55a06295ce870b07029bfcdb2dce28d959f2815b16f81798ac6751b17520'
           + HASH + '%sc268')                                                               # chan sch=0 refund=1
TAG = '02e8030031594544210201d80e000000000000000003' + '1cde33a065551c900b1fa50adf4f5e23eae7c4564fa105bb28c7a6a8162189b5'
TAG_V1 = '24594544210101d80e0000000000000300a9f6c6b2d90bdddfe7a222700dfc6c6c0cba01e5'
# cases, "fn-dsa: 2 coins": a leader and a member of one address
SHARED_TX = H(
    '0400008085202f890279183379b085ea5101f433274844b7543c04e8e45424e9f682bffbf30d5aec0000000000fd29064d080239defadc'
    '46e0a697105946e2e364cf8fa1dae6757f93678a3550739078151da1c5ef64a30f6ef2f16a2bc5320a66f4d3c31a355a7e667a75f746ed'
    '379d492a04def4d3f5f3f8897903316ffa30a190d8cff31473708a7a4325f86e7ba70aed36a573a4148e3355a6caacc94fc5a4fae0e146'
    '6156ff6a8438c9cf6af3367a8f7c638cb40b2ca363b10f9c44d54116aa51d632dc1c6e52bcf4ae90ec1853a3e9bb21b46bed683bdf6aed'
    'e68bbdc1a3460e1c330393f43046bfa9d7e6eca6bc760441b2850b1ce8a909cec29ba4b9b598ad75526c61553d8afcb025f4f9dd42154d'
    '506881e5c764b0ca9ca524e8b3b1c372633bc9def23c4a8d05cb51a84a7916ae975f31d07725f9eda58a88d497c7c3fd98a46164844334'
    'dcdce953bc4a91b2b47a20d8383c42588425bbdcee69ccd0376aacc38aa22c30e43b80d7e2d034fe42cc222fa7934d837b5d9e8f38cb35'
    '0d1e756f95d12e6f6f9f029160f439977789b2404d0c71e8e1c565130dba81c25cbaaeea239343bb896f9b4c9af12384764aa97eba0d6d'
    'ea59fb804475525cbb1364da3ce9b39d0862aaa812a1bd4a7277c4eccab993fdcfd60c909ec85f234e461a56562361a6c3de5c8a9caae4'
    '51521194fe5270adbaa397b4c33d0862f2c52946b0a2eaa17217e2f8d0c7e5a3a1df8097dbb5ee3bfb2d93fdf1004a0f4d3ab6de67b239'
    '792468eda550155d8acd0ea1758cbab8269234c56b4c9366babca9e8e557b5b2951626254667213fccbb4616bfbf5d7945056da7a5d0b4'
    'd60c41254cd3aef5c2b2f19d1eea5786915273e62523a769f21d7b533af21c0a57638abf4a4926965c350f323f05d032684d550b56a346'
    '2bc13b43906545f4627c78f984012333cdb3bac7a5045e6034d0482388c78bcacd4896bc6c9f3a12faf155d98197800000000000000000'
    '0000000011524d080209ae291f27041df8700ee9d65920fb2e1e7f77ed5b77a999e027926b2a9384bfcbc4888d8efcd332ede04f9bc089'
    '65f265f363d5075a43a1c698ccd7c5de2498772cbd61636e4b0866bd124b0edf5762a543669b452141acd569d74e1e72bcd84858e226d9'
    '1957e0c046a6a29e41f2ae1c9ebd8bc648c82d42ee04b96455751f4a16590e49fd0fb2027b89ec951431c0e579123e0a28622410507b40'
    '0801743c57ea86bce335dfd4b858b98e95f069a23a11da56695aecb2a8358a8448307ce0a9545e114539d4c9b92c449eb159af39cc1372'
    '3f0ef78638a45e0d60fbe4f987a09f6ec9163487f1054a4cc0595a345214f415b3ddb1055cfacb7d902e3cde5085bee714b8ca29c5db43'
    '8932c434ba7c9e645670c1b07e190947deef8633287c824deff3c1218a0a7a3090908c47519e97c78751251a5d6a56fc9485190240a564'
    '66333a1237f860296250e549a9f1eb1faded8337216e1f6f55730be81c34a0da32f14310648f654262bb633822d40e0a319d4738463e57'
    '388f3217d24a1acd188485e5a7b205d787386e5855aa435d06dcb7e02017c926e985c7f4ddd9bfcef22001af2701f98371121f2d162462'
    '95b42cf081e4392840d2a6293a35423de438a514e4e30a8e496b8638c2d84eec09f003f12f021cb3f13d0527dc14509c3426bcd2882ec4'
    '50f2ca018928718e98ffab450946ebf3598b0809f2b5f7696f94b8ad7575de88a5bd4d7901ddafe0b82718baf5cc2580df900ee9e6703d'
    'aeb96e94cedb029e918b220ff5d4a74397157ec6f816a5592122578feea2ad845ff6a50b2fb649197456e4060479e9592748d062aca2f1'
    '3ba3fb83105c557dae59008d7685f929896ff53226f48b4b849242a7ea817b32256a0bcc939fb74598c27e978b0e3e8fd25cac7b5f5ce8'
    '897d52237b5d5739d463b320c957e50324c11b249ac9a607b88af9996b8be6dc1aa58f14a3a137554078280156e799e1b2072564f458b1'
    '4c56d9dbc608cc3d367c495722e184618dacf83c0ac9d312046f525d8924222dae7a5d8c2be3c6724c16ea7b9819179f25ed919b0c154d'
    '0e0ca3af4ee83d88c51ae855482d80be6a29e96f38a17783dec277137a2f996b89562e7944671c8cfdb1a82b9b04091f7cf48622355ab7'
    '05f5f509cd63c6255cdd290b2d1a376879c7100c741d727b9999cd0013b8e2b7ca08184f7d13e1b9452815f4b821c8670e0a1df6d1ad5d'
    '4e5371f63397cda520bac31643ecdc31de39c3cac11971a4f1494b207652feffffff25de4ecab9fd93c1aca98d74c4d2efade5908152bb'
    'e249ff9298aad26a9492e30100000000feffffff0260ea0000000000001976a914d08b84e170401857abd6efc31080d9272d1ea86988ac'
    'b8880000000000002320fe502148186f76e295373478bc4505496050d049af98720a549d3545691c83c251c2c5c9070010ca0700000000'
    '0000000000000000')
SHARED_COIN = H('2015bdcb6386dbfc72fcb4fdd688bf82750b593f5c886a288e27e8027b51dbdd5652c2')
P2PKH = H('76a914' + '22' * 20 + '88ac')
P2SH = H('a914' + '33' * 20 + '87')
DER = H('3006020101020101')                                # the smallest DER signature, without a hash type


def kinds(found):
    return [k for k, _ in found]


def compact(n):
    return bytes([n]) if n < 253 else b'\xfd' + struct.pack('<H', n) if n < 65536 else b'\xfe' + struct.pack('<I', n)


def var(data):
    return compact(len(data)) + data


def push(data):
    n = len(data)
    return (bytes([n]) if n < 0x4c else b'\x4c' + bytes([n]) if n < 256 else b'\x4d' + struct.pack('<H', n)) + data


def signature(size, last):
    data = b'\x07' * (size - 1) + bytes([last])
    return b''.join(push(data[i:i + 520]) for i in range(0, size, 520))


def make_tx(vin, vout, group=0x892F2085, field=None, proofs=(b'', b''), sapling=(0, 0), joinsplits=0, version=4):
    old = version < 3
    out = struct.pack('<I', version if old else 1 << 31 | version)
    out += b'' if old else struct.pack('<I', group)
    out += compact(len(vin)) + b''.join(p + struct.pack('<I', n) + var(s) + b'\xff' * 4 for p, n, s in vin)
    out += compact(len(vout)) + b''.join(b'\x01' + bytes(7) + var(s) for s in vout) + bytes(4)
    out += b'' if old else bytes(4)
    if version == 4:
        out += bytes(8) + compact(sapling[0]) + bytes(384 * sapling[0]) + compact(sapling[1]) + bytes(948 * sapling[1])
    if version >= 2:
        size = 1698 if version == 4 else 1802
        out += compact(joinsplits) + (bytes(size * joinsplits + 96) if joinsplits else b'')
    if any(sapling):
        out += bytes(64)
    if field is not None:
        out += var(field)
        return out + var(proofs[0]) + var(proofs[1]), scan.sha256d(out + b'\0\0')
    return out, scan.sha256d(out)


def bundle(transfers):
    """transfers: [(value, inputs, output scripts)]"""
    out = b'\x80\x01' + bytes(129) + struct.pack('<H', 1) + var(b'payee')
    n = len(transfers)
    out += b'\x00' + bytes([n]) + bytes(2 * (3 if n <= 2 else 4))
    for value, vin, vout in transfers:
        out += bytes(2) + struct.pack('<H', 16 | 1 | 4 if value else 2) + bytes(228)
        out += struct.pack('<q', value) if value else b''
        out += bytes(2186 if value else 1674)
        if value:
            out += compact(len(vout)) + b''.join(bytes(8) + var(s) for s in vout)
        if value < 0:
            out += compact(len(vin)) + b''.join(p + struct.pack('<I', i) + var(s) for p, i, s in vin)
    return out + bytes(64)


class Chain:
    """A chain in memory with the RPC of a node; everything the scan checks is really there."""

    def __init__(self):
        self.blocks, self.hashes, self.txs = [], [], {}
        self.fail, self.index, self.version = {}, True, '/YcashCpp:6.25.0-beta6/'
        self.unspent = set()                   # what a node without an index finds all the same

    def add(self, *txs, coinbase=b'', outs=(P2PKH,), trailing=b''):
        height = len(self.blocks)
        first = make_tx([(bytes(32), 0xffffffff, scan.height_prefix(height) + coinbase)], list(outs))
        txs = [first] + list(txs)
        level = [t for _, t in txs]
        while len(level) > 1:
            level += level[-1:] * (len(level) % 2)
            level = [scan.sha256d(level[i] + level[i + 1]) for i in range(0, len(level), 2)]
        prev = self.hashes[-1] if self.hashes else bytes(32)
        header = bytes(4) + prev + level[0] + bytes(72) + var(b'\x05' * 36)
        self.blocks.append(header + compact(len(txs)) + b''.join(t for t, _ in txs) + trailing)
        self.hashes.append(scan.sha256d(header))
        self.txs.update({scan.show(i): t for t, i in txs})
        return [i for _, i in txs]

    def answer(self, method, params):
        if (method, *params) in self.fail:
            raise ValueError(self.fail[(method, *params)])
        tip = len(self.blocks) - 1
        if method == 'getnetworkinfo':
            return {'subversion': self.version, 'version': 6250005}
        if method == 'getblockchaininfo':
            return {'blocks': tip, 'bestblockhash': scan.show(self.hashes[tip])}
        if method == 'getblockhash':
            return scan.show(self.hashes[params[0]])
        if method == 'getblock':
            return self.blocks[[scan.show(h) for h in self.hashes].index(params[0])].hex()
        if method == 'getrawtransaction':
            if params[0] in self.txs and (self.index or params[0] in self.unspent):
                return self.txs[params[0]].hex()
            raise ValueError('No such mempool transaction. Use -txindex to enable blockchain transaction queries.'
                             if not self.index else 'No such mempool or blockchain transaction.')
        raise KeyError(method)


class Server:
    def __init__(self, chain):
        class Handler(http.server.BaseHTTPRequestHandler):
            protocol_version = 'HTTP/1.1'

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                answer = {'result': None, 'error': None, 'id': 1}
                status = 200
                if self.headers['Authorization'] != 'Basic ' + base64.b64encode(b'u:p').decode():
                    status = 401
                else:
                    try:
                        answer['result'] = chain.answer(body['method'], body['params'])
                    except KeyError:
                        answer['error'], status = {'code': -32601, 'message': 'Method not found'}, 404
                    except ValueError as e:
                        answer['error'], status = {'code': -5, 'message': str(e)}, 500
                data = json.dumps(answer).encode()
                self.send_response(status)
                self.send_header('Content-Length', str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *_):
                pass
        self.http = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.http.daemon_threads = True
        self.address = '127.0.0.1:%d' % self.http.server_address[1]
        threading.Thread(target=self.http.serve_forever, daemon=True).start()

    def close(self):
        self.http.shutdown()
        self.http.server_close()


class FormTest(unittest.TestCase):
    def check(self, script, *want):
        self.assertEqual(kinds(scan.forms(script)), list(want), script.hex())

    def test_fixed_outputs(self):
        self.check(BONSAI, 'out-bonsai')
        for row in STATIC['policies']:
            self.check(H(row['script']), 'out-multisig')

    def test_fixed_outputs_near_misses(self):
        for script in (H('20' + HASH + '51c2'), H('20' + HASH + '52c2'), H('20' + HASH + '54c2'),   # other schemes
                       H('20' + HASH + '00c2'), H('20' + HASH + '53c1'), H('20' + HASH + '53c4'),
                       H('20' + HASH + '53'), P2PKH, P2SH, b'', b'\x53',
                       H('21' + HASH + '53c2'),                     # the push swallows the 3
                       H('23') + MULTISIG, H('23') + BONSAI,        # data, not opcodes
                       H('6a23') + MULTISIG):
            self.check(script)
        # Near the fixed outputs, but not equal to them: still an opcode of a new form.
        self.check(H('20' + HASH + '0103c2'), 'script-scheme3')
        self.check(H('4c20' + HASH + '53c2'), 'script-scheme3')
        self.check(H('20' + HASH + '0203' + '00c2'), 'script-scheme3')
        self.check(BONSAI + b'\x51', 'script-scheme3')
        self.check(BONSAI[1:], *kinds(scan.forms(BONSAI[1:])))
        for script in (H('20' + HASH + '51c3'), H('20' + HASH + '53c3'), MULTISIG + b'\x51', b'\xc3', H('0063c36851')):
            self.check(script, 'script-c3')
        self.check(b'\x53\xc2\xc3', 'script-scheme3', 'script-c3')

    def test_a_scheme_that_only_running_the_script_gives(self):
        for script in ('c2', '20' + HASH + '5361c2', '20' + HASH + '515293c2', '20' + HASH + '78c2',
                       '5320' + HASH + '7cc2', '6320' + HASH + '536720' + HASH + '5268c2', '20' + HASH + '5261c2'):
            self.check(H(script), 'script-not-judged')
        self.check(H('20' + HASH + '53c2c2'), 'script-scheme3', 'script-not-judged')
        self.check(push(b'\xc2') + H('20' + HASH + '52c2'))            # data, and a scheme that is plain

    def test_cut_push_and_op_return(self):
        self.check(H('4c'))
        self.check(H('4dc3'))
        self.check(H('c34c'), 'script-c3')
        self.assertIn('ends inside a push', scan.forms(H('c305'))[0][1])
        self.assertIn('nobody can spend', scan.forms(H('6ac3'))[0][1])
        self.check(H('05c3c3'))                                     # inside the push that is cut

    def test_vault_and_intent(self):
        for scheme in ('51', '52'):
            self.check(H(VAULT % (scheme, scheme)))
            self.check(H(INTENT % scheme))
        for owner in (('53', '53'), ('0103', '0103'), ('53', '51'), ('51', '53')):
            found = scan.forms(H(VAULT % owner))
            self.assertEqual(kinds(found), ['vault-scheme3'], owner)
            self.assertIn('vault template', found[0][1])
        found = scan.forms(H(INTENT % '53'))
        self.assertEqual(kinds(found), ['vault-scheme3'])
        self.assertIn('intent template', found[0][1])
        self.check(H(VAULT % ('54', '54')))
        self.check(H(VAULT % ('53', '53')) + b'\x61', 'script-scheme3')       # not the template any more

    def test_channel(self):
        self.check(H(CHANNEL % ('51', '51')))
        self.check(H(CHANNEL % ('53', '53')), 'script-scheme3')

    def test_tags(self):
        def tags(script, height=1000):
            return scan.tag_forms(H(script), height)
        body = TAG[8:]
        self.assertEqual(kinds(tags(TAG[:6] + body)), ['tag-scheme3'])
        self.assertNotIn('does not read', tags(TAG[:6] + body)[0][1])
        for scheme in ('01', '02', '04', '00'):
            other = body[:34] + scheme + body[36:]
            self.assertEqual(len(other), len(body))
            self.assertEqual(tags(TAG[:6] + other), [])
        self.assertEqual(tags(TAG[:6] + body[:-2]), [])                       # one byte short
        self.assertEqual(tags(TAG[:6] + body.replace('594544210', '594544200', 1)), [])
        self.assertEqual(tags(TAG[:6] + body.replace('5945442102', '5945442101', 1)), [])   # version 1
        self.assertEqual(tags(TAG[:6] + TAG_V1), [])
        self.assertIn('does not read', tags(TAG[:6] + TAG_V1 + body)[0][1])    # the first tag decides
        self.assertNotIn('does not read', tags(TAG[:6] + body + TAG_V1)[0][1])
        self.assertIn('does not read', tags(TAG[:6] + body, height=1001)[0][1])

    def test_height_prefix(self):
        for height, want in ((1, '51'), (16, '60'), (17, '0111'), (127, '017f'), (128, '028000'), (1000, '02e803'),
                             (32768, '03008000'), (8388607, '03ffff7f'), (8388608, '0400008000')):
            self.assertEqual(scan.height_prefix(height).hex(), want)

    def test_numbers(self):
        for op, data, want in ((0x53, None, 3), (0, b'', 0), (1, b'\x03', 3), (2, b'\x03\0', 3), (1, b'\x83', -3),
                               (2, b'\x03\x80', -3), (6, b'\x03' + bytes(5), None), (0x4f, None, -1), (0x76, None, None)):
            self.assertEqual(scan.number(op, data), want)


class SpendTest(unittest.TestCase):
    def check(self, script_sig, spent, *want):
        self.assertEqual(kinds(scan.spend_forms(script_sig, spent)), list(want))

    def test_empty(self):
        for scheme in ('51', '52'):
            self.check(b'', H('20' + HASH + scheme + 'c2'), 'spend-empty')
        self.check(b'', BONSAI, 'spend-of-form', 'spend-empty')
        self.check(b'\0', H('20' + HASH + '52c2'))                            # OP_0 is not empty
        self.check(b'', P2SH, 'spend-not-judged')
        for other in (H('20' + HASH + '54c2'), H('20' + HASH + '0102c2'), P2PKH, b'\x51',
                      H(VAULT % ('52', '52')), H(INTENT % '52'), H(CHANNEL % ('52', '52'))):
            self.check(b'', other)

    def test_marker(self):
        pk = {1: push(b'\x02' * 32) + b'\x51', 2: push(b'\x02' * 520) + push(b'\x11' * 377) + b'\x52',
              3: push(b'\x11' * 40) + b'\x51'}
        for scheme, size, of in ((1, 7857, ()), (2, 667, ()), (3, 7813, ('spend-of-form',))):
            coin = H('20' + HASH) + bytes([0x50 + scheme, 0xc2])
            count = bytes([0x50 + (size + 519) // 520])
            self.check(signature(size, 0x11) + count + pk[scheme], coin, *of, 'spend-0x11')
            for last in (0x01, 0x31, 0x91, 0x10):
                self.check(signature(size, last) + count + pk[scheme], coin, *of)
        # a vault's owner branch: the selector follows the key
        self.check(signature(667, 0x11) + b'\x52' + pk[2] + b'\x52', H(VAULT % ('52', '52')), 'spend-0x11')
        self.check(push(DER + b'\x11') + push(b'\x02' * 33), P2PKH, 'spend-0x11')
        self.check(push(DER + b'\x01') + push(b'\x02' * 32 + b'\x11'), P2PKH)

    def test_marker_in_any_order(self):
        """Consensus takes a scriptSig that computes; each of these leaves the same stack for OP_CHECKPQSIG."""
        key = b'\x52' + push(b'\x02' * 520) + push(b'\x02' * 377) + b'\x52'
        coin = H('20' + HASH + '52c2')
        a, b, plain = push(b'\x07' * 520), push(b'\x07' * 146 + b'\x11'), push(b'\x07' * 146 + b'\x01')
        self.check(a + b + key, coin, 'spend-0x11')
        for script_sig in (b + b'\x6b' + a + b'\x6c' + key,               # TOALTSTACK, FROMALTSTACK
                           b + a + b'\x7c' + key,                         # SWAP
                           a + push(b'z') + b'\x75' + b + key,            # DROP
                           a + b'\x61' + b + key):                        # NOP
            self.check(script_sig, coin, 'spend-not-judged', 'spend-0x11')
        self.check(plain + a + b'\x7c' + key, coin, 'spend-not-judged')
        self.check(b'\x61', coin, 'spend-not-judged')
        # The last chunk below another item that only looks like part of a signature.
        self.check(b + a + key, coin, 'spend-0x11')
        # The opcode is in the scriptSig, and the coin has nothing post-quantum.
        self.check(a + b + key + coin, b'\x51', 'spend-not-judged', 'spend-0x11')
        self.check(a + plain + key + coin, b'\x51', 'spend-not-judged')
        # The coin, or the redeem script, pushes the end of the signature itself.
        self.check(a, b + coin, 'spend-0x11')
        self.check(a + push(b + coin), P2SH, 'spend-0x11')
        # Scheme 1: the end of the signature has 57 bytes and may be the first thing pushed.
        end = push(b'\x07' * 56 + b'\x11')
        self.check(end + b'\x6b' + a * 15 + b'\x6c\x60' + push(b'\x02' * 32) + b'\x51', H('20' + HASH + '51c2'),
                   'spend-not-judged', 'spend-0x11')
        self.check(end, P2PKH)                                              # no post-quantum opcode anywhere

    def test_redeem_script(self):
        self.check(b'\x51' + push(H('0063c36851')), P2SH, 'script-c3', 'spend-of-form')
        self.check(push(MULTISIG), P2SH, 'script-c3', 'spend-of-form')
        self.check(push(BONSAI), P2SH, 'script-scheme3', 'spend-of-form')
        self.check(b'\x51' + push(H('0063c36851')), P2PKH)                    # only data for another coin
        self.check(push(b'\x51' + push(MULTISIG)), P2SH)
        self.check(H('0063c368') + b'\x51', P2PKH, 'script-c3', 'spend-not-judged')      # the scriptSig itself
        self.check(H('5161') + push(b'\x51'), P2SH)                           # no post-quantum opcode anywhere
        self.check(b'\x51', P2SH, 'spend-not-judged')

    def test_spend_of_the_new_coins(self):
        self.check(b'\x51', MULTISIG, 'spend-of-form')
        self.check(b'\x51', H(VAULT % ('53', '53')), 'spend-of-form')

    def test_shared_vector(self):
        r = scan.Reader(SHARED_TX)
        tx = scan.read_tx(r)
        self.assertEqual(r.at, len(SHARED_TX))
        found = [kinds(scan.spend_forms(s, SHARED_COIN)) for _, _, s in tx.vin]
        self.assertEqual(found, [['spend-0x11'], ['spend-empty']])

    @unittest.skipUnless(os.environ.get('YCASH6_TEST_DATA'), 'YCASH6_TEST_DATA is not set')
    def test_whole_vector_files(self):
        def rows(name):
            with open(os.path.join(os.environ['YCASH6_TEST_DATA'], name)) as f:
                return json.load(f)
        for case in rows('pq_shared_vectors.json')['cases']:
            r = scan.Reader(H(case['tx']))
            tx = scan.read_tx(r)
            self.assertEqual(r.at, len(r.data), case['name'])
            for role, (_, _, script_sig), coin in zip(case['roles'], tx.vin, case['spent'], strict=True):
                found = kinds(scan.spend_forms(script_sig, H(coin['script'])))
                if role == 'MEMBER':
                    self.assertIn('spend-empty', found, case['name'])
                if case['valid'] and role == 'LEADER':
                    self.assertIn('spend-0x11', found, case['name'])
                if role == 'NONE' and case['valid'] and '0x11' not in case['name']:
                    self.assertEqual(found, [], case['name'])
        for case in rows('pq_bonsai_vectors.json')['spends']:
            coin = H(case['spent'][case['nIn']]['script'])
            if case['name'] not in ('scheme-4', 'scheme-1-output', 'scheme-2-output'):
                self.assertTrue(scan.forms(coin), case['name'])
                self.assertIn('spend-of-form', kinds(scan.spend_forms(H(case['scriptSig']), coin)), case['name'])
            else:
                self.assertEqual(scan.forms(coin), [], case['name'])


class ReadTest(unittest.TestCase):
    def test_transaction_layouts(self):
        vin, vout = [(b'\x01' * 32, 5, b'\x51')], [P2PKH, MULTISIG]
        for options in ({}, {'sapling': (1, 0)}, {'sapling': (0, 2)}, {'sapling': (1, 2), 'joinsplits': 1},
                        {'joinsplits': 2}, {'version': 1}, {'version': 2}, {'version': 2, 'joinsplits': 1},
                        {'version': 3, 'group': 0x03C48270, 'joinsplits': 1},
                        {'group': 0x59474E47, 'field': bytes(232), 'proofs': (b'a' * 300, b'b')}):
            raw, txid = make_tx(vin, vout, **options)
            r = scan.Reader(raw)
            tx = scan.read_tx(r)
            self.assertEqual((r.at, tx.txid, tx.vin, tx.vout), (len(raw), txid, vin, vout), options)
        for group in (0x26A7270A, 0x892F2084):
            with self.assertRaises(scan.ScanError):
                scan.read_tx(scan.Reader(make_tx(vin, vout, group=group)[0]))
        with self.assertRaises(scan.ScanError):
            scan.read_tx(scan.Reader(make_tx(vin, vout)[0][:-1]))

    def test_bundle_records(self):
        field = bundle([(5, [], [P2PKH, MULTISIG]), (0, [], []), (-5, [(b'\x02' * 32, 1, b'\x51')], [BONSAI])])
        tx = scan.read_tx(scan.Reader(make_tx([], [], group=0x59474E47, field=field)[0]))
        self.assertEqual(tx.coins(), [P2PKH, MULTISIG, BONSAI])
        self.assertEqual(tx.records[2][0], [(b'\x02' * 32, 1, b'\x51')])
        with self.assertRaises(scan.ScanError):
            scan.read_bundle(field + b'\0')


class ScanTest(unittest.TestCase):
    """The whole script against a node made of sockets, with a chain that holds every form."""

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.auth = os.path.join(self.dir.name, 'cookie')
        with open(self.auth, 'w') as f:
            f.write('u:p')
        self.chain = Chain()
        self.servers = {}

    def run_scan(self, *options, chain=None):
        chain = chain or self.chain
        if chain not in self.servers:
            self.servers[chain] = Server(chain)
            self.addCleanup(self.servers[chain].close)
        lines = []
        code = scan.main(['--network', 'test chain', '--rpc', self.servers[chain].address, '--auth', self.auth]
                         + [str(o) for o in options], lines.append)
        return code, '\n'.join(lines)

    def plain(self, n):
        for _ in range(n):
            self.chain.add()

    def every_form(self):
        c = self.chain
        self.plain(3)
        redeem = push(H('0063c36851'))
        coins = [BONSAI, MULTISIG, H(VAULT % ('53', '53')), H(INTENT % '53'), H('0063c36851'), P2SH,
                 H('20' + HASH + '52c2'), H('20' + HASH + '52c2'), P2PKH]
        funding = make_tx([(c.add()[0], 0, push(DER + b'\x01'))], coins)
        c.add(funding)
        t = funding[1]
        c.add(coinbase=H(TAG[8:]))
        shared = signature(667, 0x11) + b'\x52' + push(b'\x02' * 520) + push(b'\x02' * 377) + b'\x52'
        c.add(make_tx([(t, 6, shared), (t, 7, b'')], [P2PKH]))
        c.add(make_tx([(t, 5, b'\x51' + redeem)], [P2PKH]))
        inner = make_tx([], [], group=0x59474E47, field=bundle([(3, [], [MULTISIG]), (-3, [(t, 8, b'')], [])]))
        c.add(inner, trailing=b'proofs')
        c.add(make_tx([(inner[1], 0, b'\x51')], [P2PKH]))
        self.plain(3)

    WANT = [(4, 'out-bonsai'), (4, 'out-multisig'), (4, 'vault-scheme3'), (4, 'vault-scheme3'), (4, 'script-c3'),
            (5, 'tag-scheme3'), (6, 'spend-0x11'), (6, 'spend-empty'), (7, 'script-c3'), (7, 'spend-of-form'),
            (8, 'out-multisig'), (9, 'spend-of-form')]

    def test_finds_every_form(self):
        self.every_form()
        result = os.path.join(self.dir.name, 'result')
        code, out = self.run_scan('--from', 1, '--json', result)
        self.assertEqual(code, 1, out)
        with open(result) as f:
            found = json.load(f)
        self.assertEqual([(f['height'], f['kind']) for f in found['findings']], self.WANT)
        self.assertEqual(out.count('FOUND height'), len(self.WANT))
        self.assertIn('vin 1: spend-empty', out)
        tip = scan.show(self.chain.hashes[-1])
        self.assertIn('Tip of the node:    height 12, hash ' + tip, out)
        self.assertIn('/YcashCpp:6.25.0-beta6/', out)
        self.assertNotIn('Nothing found', out)

    def test_nothing_found_names_the_range(self):
        self.plain(6)
        code, out = self.run_scan('--from', 2, '--to', 4)
        self.assertEqual(code, 0, out)
        self.assertIn('heights 2 to 4, 3 blocks', out)
        self.assertIn('hash ' + scan.show(self.chain.hashes[4]), out)
        self.assertIn('hash ' + scan.show(self.chain.hashes[5]), out)
        self.assertIn('Nothing found', out)

    def test_no_index_is_refused(self):
        self.plain(3)
        self.chain.index = False
        self.chain.unspent = {scan.show(scan.read_block(self.chain.blocks[1]).txs[0].txid)}
        code, out = self.run_scan('--from', 1)
        self.assertEqual(code, 2)
        self.assertIn('REFUSED', out)
        self.assertIn('has no transaction index', out)
        self.assertNotIn('Nothing found', out)
        # a second node with an index helps
        other = copy.copy(self.chain)
        other.index = True
        server = Server(other)
        self.addCleanup(server.close)
        code, out = self.run_scan('--from', 1, '--tx-rpc', server.address, '--tx-auth', self.auth)
        self.assertEqual(code, 0, out)

    def test_an_error_is_never_scanned(self):
        self.every_form()
        state = os.path.join(self.dir.name, 'state')
        self.chain.fail = {('getblock', scan.show(self.chain.hashes[6]), 0): 'read error'}
        code, out = self.run_scan('--from', 1, '--state', state)
        self.assertEqual(code, 2)
        self.assertIn('NOT COMPLETE. Scanned: heights 1 to 5 of 1 to 12', out)
        self.assertNotIn('Nothing found', out)
        self.chain.fail = {}
        code, out = self.run_scan('--from', 1, '--state', state)
        self.assertEqual(code, 1)
        self.assertIn('resumed at height 6', out)
        with open(state) as f:
            self.assertEqual([(x['height'], x['kind']) for x in json.load(f)['findings']], self.WANT)

    def test_a_coin_that_cannot_be_found_stops_the_scan(self):
        self.every_form()
        spender = [t for t in self.chain.txs if scan.read_tx(scan.Reader(self.chain.txs[t])).records][0]
        del self.chain.txs[spender]
        code, out = self.run_scan('--from', 9)
        self.assertEqual(code, 2)
        self.assertIn('NOT COMPLETE. No height was scanned', out)

    def test_a_deposit_of_a_coin_that_does_not_exist(self):
        """Consensus skips such a transfer and takes the block: a finding, and the scan goes on."""
        self.plain(3)
        real = make_tx([(self.chain.add()[0], 0, push(DER + b'\x01'))], [P2PKH])
        self.chain.add(real)
        for prevout in ((b'\x99' * 32, 0, b'\xc3'), (real[1], 7, b'')):
            self.chain.add(make_tx([], [], group=0x59474E47, field=bundle([(-3, [prevout], [])])), trailing=b'p')
        self.chain.add(outs=[BONSAI])
        result = os.path.join(self.dir.name, 'result')
        code, out = self.run_scan('--from', 1, '--json', result)
        self.assertEqual(code, 1, out)
        with open(result) as f:
            self.assertEqual([(x['height'], x['kind']) for x in json.load(f)['findings']],
                             [(5, 'coin-unknown'), (5, 'script-c3'), (6, 'coin-unknown'), (7, 'out-bonsai')])
        self.assertIn('coin-unknown: a deposit of output 0 of an unknown coin: the node at', out)
        self.assertNotIn('index', out)
        # A node that fails in another way, or an ordinary input, still stops the scan.
        self.chain.fail = {('getrawtransaction', '99' * 32, 0): 'use -txindex'}
        self.assertEqual(self.run_scan('--from', 1)[0], 2)
        self.chain.fail = {}
        self.chain.add(make_tx([(b'\x99' * 32, 0, b'\x51')], [P2PKH]))
        self.assertEqual(self.run_scan('--from', 1)[0], 2)

    def test_the_result_names_what_no_scan_sees(self):
        self.plain(3)
        code, out = self.run_scan('--from', 1)
        self.assertEqual(code, 0)
        self.assertIn('P2SH coin that is not spent yet', out)
        self.chain.add(outs=[BONSAI, P2SH])
        code, out = self.run_scan('--from', 1)
        self.assertEqual(code, 1)
        self.assertIn('P2SH coin that is not spent yet', out)

    def test_state_is_tied_to_the_chain(self):
        self.plain(6)
        state = os.path.join(self.dir.name, 'state')
        self.assertEqual(self.run_scan('--from', 1, '--to', 4, '--state', state)[0], 0)
        self.assertEqual(self.run_scan('--from', 2, '--state', state)[0], 2)
        fork = Chain()
        fork.blocks, fork.hashes, fork.txs = self.chain.blocks[:3], self.chain.hashes[:3], dict(self.chain.txs)
        for _ in range(4):
            fork.add(coinbase=b'\x01')
        code, out = self.run_scan('--from', 1, '--state', state, chain=fork)
        self.assertEqual(code, 2)
        self.assertIn('reorganisation', out)
        with mock.patch.object(scan, 'FORMS_VERSION', 99):
            self.assertEqual(self.run_scan('--from', 1, '--state', state)[0], 2)

    def test_a_record_names_its_script_and_only_that_script_resumes_it(self):
        self.plain(6)
        with open(scan.__file__, 'rb') as f:
            own = hashlib.sha256(f.read()).hexdigest()
        state, result = (os.path.join(self.dir.name, n) for n in ('state', 'result'))
        code, out = self.run_scan('--from', 1, '--to', 4, '--state', state, '--json', result)
        self.assertEqual(code, 0)
        self.assertIn('SHA-256 ' + own, out)
        for path in (state, result):
            with open(path) as f:
                self.assertEqual(json.load(f)['script_sha256'], own)
        with mock.patch.object(scan, 'SCRIPT_SHA256', '00' * 32):
            code, out = self.run_scan('--from', 1, '--state', state)
        self.assertEqual(code, 2)
        self.assertIn('script_sha256', out)
        with open(state) as f:
            old = json.load(f)
        del old['script_sha256']
        with open(state, 'w') as f:
            json.dump(old, f)
        self.assertEqual(self.run_scan('--from', 1, '--state', state)[0], 2)

    def test_wrong_bytes_are_noticed(self):
        self.plain(6)
        good = self.chain.blocks[3]
        for bad, why in ((good.replace(P2PKH, P2PKH[:-1] + b'\xad'), 'Merkle root'), (self.chain.blocks[2], 'hash'),
                         (good[:-1], 'ends')):
            self.chain.blocks[3] = bad
            code, out = self.run_scan('--from', 2)
            self.assertEqual(code, 2)
            self.assertIn(why, out)
            self.assertIn('heights 2 to 2 of', out)

    def test_another_block_at_the_first_height(self):
        self.plain(6)
        self.chain.blocks[3] = self.chain.blocks[2]
        code, out = self.run_scan('--from', 3)
        self.assertEqual(code, 2)
        self.assertIn('the header gives the hash', out)

    def test_wrong_answers_to_a_lookup(self):
        self.plain(3)
        a, b = (make_tx([(bytes(32), 0xffffffff, bytes([n]))], [P2PKH]) for n in (1, 2))
        for prevout, told, why in ((0, b[0], 'gave another transaction'), (1, a[0], 'spends output 1')):
            chain = copy.deepcopy(self.chain)
            chain.add(make_tx([(a[1], prevout, b'\x51')], [P2PKH]))
            chain.txs[scan.show(a[1])] = told
            code, out = self.run_scan('--from', 3, chain=chain)
            self.assertEqual(code, 2)
            self.assertIn(why, out)

    def test_an_unforeseen_error_is_not_a_result(self):
        self.plain(3)
        with mock.patch.object(scan.Scan, 'scan_block', side_effect=IndexError('x')):
            code, out = self.run_scan('--from', 1)
        self.assertEqual(code, 2)
        self.assertIn('no result', out)

    def test_wrong_password(self):
        self.plain(3)
        with open(self.auth, 'w') as f:
            f.write('u:q')
        self.assertEqual(self.run_scan('--from', 1)[0], 2)


HEIGHT = 7


class Node:
    """The answers of a node at HEIGHT for replay_compare."""

    def __init__(self, line='ycash6'):
        self.address, self.line = 'fake', line
        self.hashes = ['%064x' % (h + 1) for h in range(HEIGHT + 1)]
        self.tip = HEIGHT
        pool = {'monitored': True, 'chainValueZat': 5}
        self.info = {'valuePools': [dict(pool, id='transparent'), dict(pool, id='sapling')],
                     'transparentPools': {'transparent': dict(pool), 'pools': [dict(pool, id='transparent_pq')],
                                          'pq_by_scheme': [dict(pool, pqscheme=1)],
                                          'vault_by_module': [dict(pool, tag='59454400', module='YED')]}}
        self.sets = {'txouts': 9, 'total_amount': '1.5', 'hash_serialized': 'ab'}
        self.state, self.yed = 'cd', 'ef'
        self.coins = {'a2': [{'address': 'a2', 'txid': '02', 'outputIndex': 0, 'script': '51', 'satoshis': 1, 'height': 2}]}
        self.yugen = {'active': True, 'activation_height': 3, 'tip_height': HEIGHT, 'tree_size': 1, 'root': 'aa',
                      'pool_balance_zat': 0}
        self.gone = {'gettxoutsetinfo'} if line == 'kogany' else {'yugen_getinfo'} if line == 'ycash-dd' else set()

    def call(self, method, *params):
        if method in self.gone:
            raise scan.RpcError(method, {'code': -32601, 'message': 'Method not found'})
        best = self.hashes[self.tip]
        return {
            'getblockchaininfo': lambda: dict(self.info, blocks=self.tip, bestblockhash=best),
            'getnetworkinfo': lambda: {'subversion': '/fake/', 'version': 1},
            'getinfo': lambda: {'build': 'b'},
            'getblockhash': lambda: self.hashes[params[0]],
            'gettxoutsetinfo': lambda: dict(self.sets, height=self.tip, bestblock=best),
            'vault_getinfo': lambda: {'height': self.tip, 'statehash': self.state},
            'yed_getstatehash': lambda: {'height': self.tip, 'blockhash': best, 'statehash': self.yed},
            'yugen_getinfo': lambda: self.yugen,
            'getaddressutxos': lambda: self.coins.get(params[0]['addresses'][0], []),
        }[method]()


class CompareTest(unittest.TestCase):
    addresses = ['a1', 'a2']

    def shot(self, node, digest=None):
        return json.loads(json.dumps(rc.collect(node, node.line, HEIGHT, self.addresses, digest)))

    def judge(self, a, b, **options):
        rows, result = rc.compare(self.shot(a), self.shot(b), **options)
        return {n: s for n, s, _ in rows}, result

    def test_equal(self):
        rows, result = self.judge(Node(), Node())
        self.assertEqual(result, 'EQUAL')
        self.assertEqual(set(rows.values()), {'equal'})
        self.assertEqual(len(rows), 8)

    def test_every_planted_difference(self):
        def plant(change):
            node = Node()
            change(node)
            return node
        coin = {'address': 'a1', 'txid': '01', 'outputIndex': 0, 'script': '51', 'satoshis': 1, 'height': 2}
        pool = {'monitored': True, 'chainValueZat': 5}
        for name, change in {
                'block hashes': lambda n: n.hashes.__setitem__(3, 'ff'),
                'coin set': lambda n: n.sets.update(hash_serialized='ac'),
                'vault state': lambda n: setattr(n, 'state', 'ce'),
                'YED state': lambda n: setattr(n, 'yed', 'ee'),
                'valuePools': lambda n: n.info['valuePools'][1].update(chainValueZat=6),
                'transparentPools': lambda n: n.info['transparentPools']['pq_by_scheme'].append(dict(pool, pqscheme=3)),
                'Yugen state': lambda n: n.yugen.update(root='ab'),
                'address coins': lambda n: n.coins.update(a1=[coin])}.items():
            rows, result = self.judge(Node(), plant(change))
            self.assertEqual(result, 'DIFFERENT', name)
            self.assertEqual([n for n, s in rows.items() if s != 'equal'], [name])

    def test_new_pools_must_be_zero_and_old_ones_stay(self):
        new = Node()
        new.info['valuePools'].append({'id': 'new', 'monitored': True, 'chainValueZat': 0})
        self.assertEqual(self.judge(Node(), new)[1], 'EQUAL')
        self.assertEqual(self.judge(new, Node())[1], 'DIFFERENT')

    def test_whatever_is_missing_is_not_compared(self):
        for method, name in (('gettxoutsetinfo', 'coin set'), ('vault_getinfo', 'vault state'),
                             ('yed_getstatehash', 'YED state'), ('yugen_getinfo', 'Yugen state'),
                             ('getaddressutxos', 'address coins')):
            for sides in ((0,), (1,), (0, 1)):
                nodes = Node(), Node()
                for i in sides:
                    nodes[i].gone = {method}
                rows, result = self.judge(*nodes)
                self.assertEqual((rows[name], result), ('NOT COMPARED', 'NOT COMPARED'), (method, sides))
        blind = Node()
        blind.info['valuePools'][0] = {'id': 'transparent', 'monitored': False, 'chainValueZat': 0}
        self.assertEqual(self.judge(blind, blind)[1], 'NOT COMPARED')
        early = Node()
        del early.yugen['root']
        self.assertEqual(self.judge(early, early)[1], 'NOT COMPARED')

    def test_addresses_without_coins_show_nothing(self):
        a, b = Node(), Node()
        a.coins, b.coins = {}, {}
        rows, result = rc.compare(self.shot(a), self.shot(b))
        self.assertIn(('address coins', 'NOT COMPARED', 'none of the 2 addresses has a coin on either node: '
                       'the list shows nothing'), rows)
        self.assertEqual(result, 'NOT COMPARED')
        self.assertEqual(self.judge(a, Node())[1], 'DIFFERENT')
        rows, _ = rc.compare(self.shot(Node()), self.shot(Node()))
        self.assertIn(('address coins', 'equal', '1 coins at 1 of 2 addresses'), rows)

    def test_the_whole_report_of_the_digest_tool_is_kept(self):
        said = ['file version: DIFFERENT'] + ['family %d: equal' % i for i in range(20)] + ['', 'result: equal']
        done = subprocess.CompletedProcess([], 0, '\n'.join(said), 'a warning')
        with mock.patch.object(rc.subprocess, 'run', return_value=done):
            state, text = rc.compare_digests('tool', 'a', 'b')
        self.assertEqual((state, text.split(' / ')), ('equal', [line for line in said if line] + ['a warning']))

    def test_yed_may_be_absent_only_when_said(self):
        a, b = Node(), Node()
        a.gone = b.gone = {'yed_getstatehash'}
        self.assertEqual(self.judge(a, b, yed_not_served=True)[1], 'EQUAL')
        self.assertEqual(self.judge(a, Node(), yed_not_served=True)[1], 'NOT COMPARED')

    def test_a_difference_is_not_hidden_by_a_gap(self):
        a, b = Node(), Node()
        a.gone, b.state = {'getaddressutxos'}, 'ce'
        self.assertEqual(self.judge(a, b)[1], 'DIFFERENT')

    def test_records_name_the_scripts(self):
        want = {}
        for module in (rc, scan):
            with open(module.__file__, 'rb') as f:
                want[os.path.basename(module.__file__)] = hashlib.sha256(f.read()).hexdigest()
        a, b = self.shot(Node()), self.shot(Node())
        self.assertEqual(a['scripts'], want)
        b['scripts'] = {'replay_compare.py': '00' * 32}
        text = '\n'.join(rc.table(a, b, *rc.compare(a, b)))
        self.assertEqual(text.count(want['replay_compare.py']), 2)              # recorded A, and compared
        self.assertIn('recorded by replay_compare.py SHA-256 ' + '00' * 32, text)

    def test_other_tips(self):
        other = Node()
        other.hashes[-1] = 'ff'
        rows, result = self.judge(Node(), other)
        self.assertEqual(result, 'DIFFERENT')
        self.assertNotIn('equal', rows.values())

    def test_height_and_movement(self):
        node = Node()
        node.tip = HEIGHT - 1
        with self.assertRaises(scan.Refused):
            self.shot(node)
        node = Node()
        calls = []
        real = node.call

        def moving(method, *params):
            calls.append(method)
            if calls.count('getblockchaininfo') == 2:
                node.hashes[-1] = 'ff'
            return real(method, *params)
        node.call = moving
        with self.assertRaises(scan.ScanError):
            self.shot(node)
        a, b = self.shot(Node()), self.shot(Node())
        b['height'] = 6
        with self.assertRaises(scan.Refused):
            rc.compare(a, b)

    def test_answers_for_another_block(self):
        node = Node()
        real = node.call
        node.call = lambda m, *p: dict(real(m, *p), height=6) if m in ('gettxoutsetinfo', 'vault_getinfo') else real(m, *p)
        rows, result = self.judge(Node(), node)
        self.assertEqual((rows['coin set'], rows['vault state'], result), ('NOT COMPARED',) * 3)

    def test_ycash_dd_has_no_yugen(self):
        rows, result = self.judge(Node('ycash-dd'), Node('ycash-dd'))
        self.assertEqual((rows['Yugen state'], result), ('none', 'EQUAL'))

    def test_kogany_with_ycash6(self):
        rows, result = self.judge(Node('kogany'), Node())
        self.assertEqual((rows['coin set'], result), ('none', 'EQUAL'))
        with self.assertRaises(scan.Refused):
            self.judge(Node('kogany'), Node('ycash-dd'))

    def test_kogany_with_kogany_needs_the_digest(self):
        node = Node('kogany')
        self.assertEqual(self.judge(node, node)[1], 'NOT COMPARED')
        with tempfile.TemporaryDirectory() as d:
            report, wrong = os.path.join(d, 'report'), os.path.join(d, 'wrong')
            with open(report, 'w') as f:
                f.write('state-digest 1\ntip %d %s\n' % (HEIGHT, node.hashes[-1]))
            with open(wrong, 'w') as f:
                f.write('state-digest 1\ntip %d %s\n' % (HEIGHT, node.hashes[0]))
            good, bad = self.shot(node, report), self.shot(node, wrong)
            self.assertEqual(rc.compare(good, good)[1], 'NOT COMPARED')
            for code, want in ((0, 'EQUAL'), (1, 'DIFFERENT'), (2, 'NOT COMPARED')):
                done = subprocess.CompletedProcess([], code, 'result: x', '')
                with mock.patch.object(rc.subprocess, 'run', return_value=done):
                    self.assertEqual(rc.compare(good, good, digest_tool='tool')[1], want)
                    self.assertEqual(rc.compare(good, bad, digest_tool='tool')[1], 'NOT COMPARED')

    def test_command_line(self):
        with tempfile.TemporaryDirectory() as d:
            paths = [os.path.join(d, n) for n in 'ab']
            for path, state in zip(paths, ('cd', 'ce')):
                node = Node()
                node.state = state
                with open(path, 'w') as f:
                    json.dump(self.shot(node), f)
            lines = []
            self.assertEqual(rc.main(['compare', paths[0], paths[0]], lines.append), 0)
            self.assertIn('RESULT at height 7: EQUAL', lines[-1])
            self.assertEqual(rc.main(['compare', *paths], lines.append), 1)
            with open(paths[1], 'w') as f:
                f.write('{}')
            self.assertEqual(rc.main(['compare', *paths], lines.append), 2)
            self.assertEqual(lines[-1], 'NOT COMPARED')
            with open(paths[1], 'w') as f:
                f.write('a\nb\na\n')
            for text, fewer in (('a\nb\na\n', True), ('a\nb\n', False), ('', True)):
                with open(paths[1], 'w') as f:
                    f.write(text)
                with self.assertRaises(scan.Refused):
                    rc.read_addresses(paths[1], fewer)


if __name__ == '__main__':
    unittest.main()
