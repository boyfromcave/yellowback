#!/usr/bin/env python3
# Copyright (c) 2026 The Ycash developers
# Distributed under the MIT software license, see the accompanying
# file COPYING or https://www.opensource.org/licenses/mit-license.php .
"""Tests of kogany_sync_bench.py that need no node: python3 scripts/test_kogany_sync_bench.py"""

import contextlib
import io
import os
import sys
import tempfile
import types
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kogany_sync_bench as bench  # noqa: E402


class FakeNode:
    """A node that answers everything at once."""
    peak_mb = 100.0

    def __init__(self, *_args):
        self.rpc = self

    def call(self, method, *_params, **_kw):
        return 100 if method == 'getblockcount' else {}

    def timed(self, method, *params):
        return 0.001, self.call(method, *params)

    def wait_answer(self, _timeout):
        return 1.0

    def stop(self):
        return 1.0

    def wait_exit(self, _timeout, _watch):
        self.exit = 0
        return 10.0

    def kill(self):
        pass


def serve(**options):
    args = types.SimpleNamespace(seed_state='seed', peer=None, timeout=1, blocks=20,
                                 block_range=100, repeat=3, address=[], mempool_file=None)
    vars(args).update(options)
    with mock.patch.object(bench, 'Node', FakeNode), mock.patch.object(bench, 'copy_seed'):
        return bench.run_serve(args, 'koganyd', '/nowhere', {}, {})


def judge(values, missing, load=0.0):
    runs = [{'build': build, 'round': number, 'load_before': load, 'values': values,
             'missing': missing, 'record': {}} for number, build in bench.run_order(2)]
    limits = types.SimpleNamespace(limit=5.0, memory_limit=10.0, max_load=2.0)
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        summary, code = bench.report(runs, limits)
    return summary['result'], code, out.getvalue()


class Verdict(unittest.TestCase):
    def test_noise_decides(self):
        for a, b, gate, conclusion in (
                ([100, 101], [100, 101], 'PASS', False), ([100, 101], [102, 103], 'PASS', True),
                ([100, 101], [120, 121], 'FAIL', True), ([100, 130], [120, 121], 'UNDECIDED', False),
                ([100], [120], 'UNDECIDED', False), ([100, 101], [104, 107], 'UNDECIDED', True)):
            verdict = bench.verdict(a, b, 5)
            self.assertEqual(verdict['gate'], gate)
            self.assertEqual('no conclusion' not in verdict['difference'], conclusion)


class Runs(unittest.TestCase):
    def test_order_is_abba(self):
        self.assertEqual(''.join(build for _, build in bench.run_order(3)), 'ABBAAB')

    def test_waits_for_a_quiet_machine(self):
        loads, slept = iter([9.0, 5.0, 1.5]), []
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(bench.wait_for_quiet(2.0, 60, lambda: next(loads), slept.append), 1.5)
        self.assertEqual(len(slept), 2)

    def test_the_wait_ends_and_says_so(self):
        slept, out = [], io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(bench.wait_for_quiet(2.0, 60, lambda: 9.0, slept.append), 9.0)
        self.assertEqual(sum(slept), 60)
        self.assertIn('still 9.0 after 60 s', out.getvalue())
        self.assertEqual(judge({'start-up seconds': 1.0}, {}, load=9.0)[0], 'UNDECIDED')


class Serve(unittest.TestCase):
    def test_no_pass_without_address_and_mempool(self):
        values, missing = serve()
        self.assertEqual(set(missing), {'getaddressutxos', 'template ms'})
        result, code, text = judge(values, missing)
        self.assertEqual((result, code), ('UNDECIDED', 3))
        self.assertEqual(text.count('NOT MEASURED'), 2)
        self.assertIn('reads are warm', text)

    def test_no_pass_for_a_sync_without_the_digest_tool(self):
        args = types.SimpleNamespace(seed_state=None, peer='one:1', to=100, timeout=1, digest_tool=None)
        with mock.patch.object(bench, 'Node', FakeNode):
            values, missing = bench.run_sync(args, 'koganyd', '/nowhere', {}, {})
            self.assertEqual(judge(values, missing)[:2], ('UNDECIDED', 3))
            args.digest_tool = 'state_digest'
            with mock.patch.object(bench, 'digest', return_value='tip 100 all'), \
                    mock.patch.object(bench, 'state_dir'):
                values, missing = bench.run_sync(args, 'koganyd', '/nowhere', {}, {})
        self.assertEqual(judge(values, missing)[:2], ('PASS', 0))

    def test_everything_measured_passes(self):
        with tempfile.NamedTemporaryFile('w', suffix='.txt') as f:
            f.write('00\n')
            f.flush()
            values, missing = serve(address=['one'], mempool_file=f.name)
        self.assertEqual(missing, {})
        self.assertEqual(judge(values, missing)[:2], ('PASS', 0))

    def test_an_empty_mempool_file_measures_nothing(self):
        with tempfile.NamedTemporaryFile('w', suffix='.txt') as f:
            _, missing = serve(address=['one'], mempool_file=f.name)
        self.assertEqual(set(missing), {'template ms'})

    def test_slow_heavy_blocks_are_seen(self):
        a = bench.total_and_slowest('getblock 2', [1.0] * 50)
        b = bench.total_and_slowest('getblock 2', [1.0] * 40 + [3.0] * 10)
        self.assertEqual(set(a), {'getblock 2 all ms', 'getblock 2 slowest ms'})
        for name in a:
            self.assertEqual(bench.verdict([a[name]] * 2, [b[name]] * 2, 5)['gate'], 'FAIL')
        self.assertEqual(b['getblock 2 slowest ms'], 15.0)


class Config(unittest.TestCase):
    def test_every_listener_is_replaced(self):
        base = {'health': {'listen_addr': '0.0.0.0:8080'},
                'metrics': {'endpoint_addr': '0.0.0.0:9999'},
                'rpc': {'listen_addr': '0.0.0.0:1', 'admin_listen_addr': '0.0.0.0:2',
                        'indexer_listen_addr': '0.0.0.0:3'},
                'zcashd_compat': {'enabled': True, 'zcashd_path': '/other/zcashd'},
                'network': {'listen_addr': '[::]:8833',
                            'zakura': {'listen_addr': '0.0.0.0:4', 'bootstrap_peers': ['far@1.2.3.4:5']}}}
        config, _ = bench.node_config(base, '/nowhere', None, None)
        text = bench.toml_text(config)
        self.assertNotIn('0.0.0.0', text)
        self.assertNotIn('[::]', text)
        self.assertNotIn('1.2.3.4', text)
        self.assertNotIn('/other', text)
        addresses = [config['health']['listen_addr'], config['rpc']['listen_addr'],
                     config['rpc']['admin_listen_addr'], config['network']['listen_addr'],
                     config['network']['zakura']['listen_addr']]
        self.assertEqual(len(set(addresses)), 5)

    def test_an_unknown_listener_is_refused(self):
        with self.assertRaisesRegex(bench.BenchError, 'new.listen_addr'):
            bench.node_config({'new': {'listen_addr': '0.0.0.0:5'}}, '/nowhere', None, None)


if __name__ == '__main__':
    unittest.main()
