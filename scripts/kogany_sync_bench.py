#!/usr/bin/env python3
# Copyright (c) 2026 The Ycash developers
# Distributed under the MIT software license, see the accompanying
# file COPYING or https://www.opensource.org/licenses/mit-license.php .
"""Compare the speed and memory of two koganyd builds on one machine (beta7 plan, gate G-10).

  scripts/kogany_sync_bench.py sync  --a BIN --b BIN --config TOML --work DIR --to HEIGHT
                                     --peer HOST:PORT [--seed-state DIR] [--digest-tool BIN]
  scripts/kogany_sync_bench.py serve --a BIN --b BIN --config TOML --work DIR --seed-state DIR
                                     [--address ADDR]... [--mempool-file FILE] [--peer HOST:PORT]
  common: [--rounds 2] [--limit 5] [--memory-limit 10] [--min-free-gb 20] [--json FILE]

A is the baseline (beta6), B the candidate. The two run in turn, A, B, B, A, never side by side,
each on its own fresh directory, which is deleted after the run. Before each run the script waits
until the load average is below --max-load, at most --load-wait seconds.

`sync` measures the time from the start of the process until it has finalized `--to` and stops by
itself (`state.debug_stop_at_height`), and the peak memory. Without `--seed-state` it syncs from
genesis; with it, from a copy of that directory ("5,000 blocks near the tip").
`serve` starts the node on a copy of `--seed-state` and measures start-up (until the first RPC
answer), `getblock` with verbosity 0 and 2 on the same heights, `getaddressutxos` for each
`--address`, `getblocktemplate` with the transactions of `--mempool-file` (one raw transaction in
hex on each line) in the mempool, shutdown, and the peak memory. For `getblock` the medians of all
heights are added up, and once more those of the slowest tenth, so that a few heavy blocks count.
All reads are warm: each call is made once before it is timed. What the node refuses to answer, and
what has no --address or --mempool-file, is listed as not measured; then the result is never PASS.

`--config` is a koganyd configuration for the network. The script replaces every path, port and
peer in it. `--seed-state` is the database directory of a STOPPED node,
<cache_dir>/state/v30/<network>. It is only read, and refused while a node holds it.

Both builds must take the same blocks from the same source, so `--peer` should be a private node
that knows no other peers (ycashd with -connect=0). Peers seen during a run are recorded, and more
than one of them is reported.

Verdict for each metric, from the medians. Noise is the larger spread (highest minus lowest) of
the two builds:

  difference   "no conclusion" if the noise is as large as the difference, or with one round
  gate         PASS if B stays inside the limit even with the noise added; FAIL if it is outside
               even with the noise taken off; UNDECIDED otherwise: more rounds or a quieter machine

Exit 0: every metric passes. 1: one fails. 3: none fails, but one is undecided or not measured.
2: an error. Python 3.11 or later, standard library only.
"""

import argparse
import fcntl
import hashlib
import json
import os
import platform
import shutil
import signal
import socket
import statistics
import struct
import subprocess
import sys
import tempfile
import time
import tomllib
import urllib.error
import urllib.request

RPC_TIMEOUT = 120
REQUIRED_ROUNDS = 2


class BenchError(Exception):
    pass


# ---------------------------------------------------------------- statistics

def summarize(values):
    return {'n': len(values), 'median': statistics.median(values), 'min': min(values),
            'max': max(values), 'spread': max(values) - min(values)}


def verdict(a, b, limit):
    """Judge B against A for a metric where lower is better. `limit` is in percent of A."""
    sa, sb = summarize(a), summarize(b)
    base = sa['median']
    if base <= 0:
        raise BenchError('a median of %r cannot be compared' % base)
    diff = 100.0 * (sb['median'] - base) / base
    noise = 100.0 * max(sa['spread'], sb['spread']) / base
    out = {'a': sa, 'b': sb, 'difference_percent': diff, 'noise_percent': noise, 'limit': limit}
    if min(sa['n'], sb['n']) < REQUIRED_ROUNDS:
        out['difference'] = 'no conclusion (one round shows no noise)'
        out['gate'] = 'UNDECIDED'
        return out
    if noise >= abs(diff):
        out['difference'] = 'no conclusion (difference %+.1f %%, noise %.1f %%)' % (diff, noise)
    else:
        out['difference'] = 'B is %.1f %% %s (noise %.1f %%)' % (
            abs(diff), 'higher' if diff > 0 else 'lower', noise)
    if diff + noise <= limit:
        out['gate'] = 'PASS'
    elif diff - noise > limit:
        out['gate'] = 'FAIL'
    else:
        out['gate'] = 'UNDECIDED'
    return out


# ---------------------------------------------------------------- configuration

def toml_key(key):
    plain = key and all(c.isascii() and (c.isalnum() or c in '-_') for c in key)
    return key if plain else json.dumps(key)


def toml_value(value):
    if isinstance(value, bool):
        return 'true' if value else 'false'
    if isinstance(value, (int, float)):
        return repr(value)
    if isinstance(value, str):
        return json.dumps(value)
    if isinstance(value, list):
        return '[%s]' % ', '.join(toml_value(v) for v in value)
    if isinstance(value, dict):
        return '{ %s }' % ', '.join('%s = %s' % (toml_key(k), toml_value(v))
                                    for k, v in value.items())
    raise BenchError('cannot write %r to a TOML file' % (value,))


def toml_text(table, path=()):
    """The few kinds of TOML a koganyd configuration uses: tables, scalars and arrays."""
    lines = ['[%s]' % '.'.join(toml_key(p) for p in path)] if path else []
    lines += ['%s = %s' % (toml_key(k), toml_value(v))
              for k, v in table.items() if not isinstance(v, dict)]
    text = '\n'.join(lines) + '\n'
    for key, value in table.items():
        if isinstance(value, dict):
            text += toml_text(value, path + (key,))
    return text


def free_ports(count):
    socks = [socket.socket() for _ in range(count)]
    try:
        for s in socks:
            s.bind(('127.0.0.1', 0))
        return [s.getsockname()[1] for s in socks]
    finally:
        for s in socks:
            s.close()


def check_listeners(config, ports, path=''):
    """Refuse a configuration with an address or port this script did not choose."""
    for key, value in config.items():
        name = path + key
        if isinstance(value, dict):
            check_listeners(value, ports, name + '.')
        elif (key.endswith(('_addr', '_addrs', '_port', '_endpoint')) or 'listen' in key) \
                and value not in ['127.0.0.1:%d' % port for port in ports]:
            raise BenchError('%s = %r: the script does not know this address; take it out of '
                             '--config' % (name, value))


def node_config(base, root, peer, stop_at):
    """The base configuration with every path, port and peer replaced."""
    config = json.loads(json.dumps(base))
    p2p, v2, rpc = free_ports(3)
    network = config.setdefault('network', {})
    network['listen_addr'] = '127.0.0.1:%d' % p2p
    network['initial_mainnet_peers'] = [peer] if peer else []
    network['initial_testnet_peers'] = [peer] if peer else []
    network['cache_dir'] = os.path.join(root, 'network')
    network['identity_dir'] = os.path.join(root, 'identity')
    network.pop('external_addr', None)
    network.setdefault('zakura', {}).update(listen_addr='127.0.0.1:%d' % v2, bootstrap_peers=[])
    config['rpc'] = dict(config.get('rpc', {}), listen_addr='127.0.0.1:%d' % rpc,
                         enable_cookie_auth=False, cookie_dir=os.path.join(root, 'rpc'))
    config['rpc'].pop('indexer_listen_addr', None)
    listeners = [p2p, v2, rpc]
    for table, name in (('health', 'listen_addr'), ('rpc', 'admin_listen_addr')):
        if config.get(table, {}).get(name) is not None:
            listeners += free_ports(1)
            config[table][name] = '127.0.0.1:%d' % listeners[-1]
    state = config.setdefault('state', {})
    state.update(cache_dir=os.path.join(root, 'state'), ephemeral=False,
                 delete_old_database=False)
    state.pop('debug_stop_at_height', None)
    if stop_at is not None:
        state['debug_stop_at_height'] = stop_at
    config.pop('metrics', None)
    config.pop('zcashd_compat', None)
    tracing = config.setdefault('tracing', {})
    for name in ('log_file', 'opentelemetry_endpoint', 'flamegraph'):
        tracing.pop(name, None)
    tracing['use_color'] = False
    check_listeners(config, listeners)
    return config, rpc


# ---------------------------------------------------------------- directories

def lock_holder(lock_path):
    """The process that holds the RocksDB lock, or None. Asks only; takes no lock."""
    if not os.path.exists(lock_path):
        return None
    if sys.platform == 'darwin':
        layout, order = 'qqihh', ('start', 'len', 'pid', 'type', 'whence')
    else:
        layout, order = 'hhqqi', ('type', 'whence', 'start', 'len', 'pid')
    query = {'start': 0, 'len': 0, 'pid': 0, 'type': fcntl.F_WRLCK, 'whence': os.SEEK_SET}
    with open(lock_path, 'rb') as f:
        packed = struct.pack(layout, *(query[name] for name in order))
        answer = dict(zip(order, struct.unpack(layout, fcntl.fcntl(f, fcntl.F_GETLK, packed))))
    return None if answer['type'] == fcntl.F_UNLCK else answer['pid']


def check_seed(path):
    if not os.path.isfile(os.path.join(path, 'CURRENT')):
        raise BenchError('%s is not a state database: name <cache_dir>/state/v30/<network>' % path)
    pid = lock_holder(os.path.join(path, 'LOCK'))
    if pid is not None:
        raise BenchError('%s is in use by the running process %d: stop that node, or use a copy '
                         'made while it was stopped' % (path, pid))


def tree_bytes(path):
    return sum(os.lstat(os.path.join(d, f)).st_size for d, _, fs in os.walk(path) for f in fs)


def copy_seed(seed, root):
    """Copy the seed to the place where a node with `root` looks for it.

    A real copy, not a clone or links: the two builds must not share cached pages or blocks."""
    check_seed(seed)
    network = os.path.basename(os.path.normpath(seed))
    version = os.path.basename(os.path.dirname(os.path.normpath(seed)))
    target = os.path.join(root, 'state', 'state', version, network)
    os.makedirs(target)
    for name in sorted(os.listdir(seed)):
        source = os.path.join(seed, name)
        if not os.path.isfile(source):
            raise BenchError('%s: unexpected directory entry' % source)
        with open(source, 'rb') as src, open(os.path.join(target, name), 'wb') as dst:
            while chunk := src.read(1 << 22):
                dst.write(chunk)
    check_seed(seed)


def state_dir(root):
    base = os.path.join(root, 'state', 'state')
    found = [d for d, _, files in os.walk(base) if 'CURRENT' in files]
    if len(found) != 1:
        raise BenchError('expected one state database under %s, found %d' % (base, len(found)))
    return found[0]


# ---------------------------------------------------------------- the node

class Rpc:
    def __init__(self, port):
        self.url = 'http://127.0.0.1:%d' % port
        # A proxy from the environment must not see these calls.
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def call(self, method, *params, timeout=RPC_TIMEOUT):
        body = json.dumps({'jsonrpc': '1.0', 'id': 1, 'method': method, 'params': params})
        request = urllib.request.Request(self.url, body.encode(),
                                         {'Content-Type': 'application/json'})
        try:
            with self.opener.open(request, timeout=timeout) as response:
                raw = response.read()
        except urllib.error.HTTPError as error:
            raw = error.read()
        try:
            answer = json.loads(raw)
        except ValueError:
            raise BenchError('%s: the answer is not JSON' % method) from None
        if answer.get('error'):
            raise BenchError('%s: %s' % (method, answer['error'].get('message')))
        return answer['result']

    def timed(self, method, *params):
        started = time.monotonic()
        result = self.call(method, *params)
        return time.monotonic() - started, result


class Node:
    """One koganyd process. Peak memory comes from the kernel, when the process has ended."""

    def __init__(self, binary, root, config, rpc_port):
        path = os.path.join(root, 'kogany.toml')
        with open(path, 'w') as f:
            f.write(toml_text(config))
        self.log_path = os.path.join(root, 'koganyd.log')
        self.log = open(self.log_path, 'wb')
        self.rpc = Rpc(rpc_port)
        self.exit = None
        self.peak_mb = None
        self.started = time.monotonic()
        self.pid = subprocess.Popen([binary, '-c', path, 'start'], stdin=subprocess.DEVNULL,
                                    stdout=self.log, stderr=subprocess.STDOUT,
                                    start_new_session=True).pid

    def poll(self):
        """The time since the start if the process has ended, else None."""
        if self.exit is None:
            pid, status, usage = os.wait4(self.pid, os.WNOHANG)
            if pid == 0:
                return None
            self.ended = time.monotonic()
            self.exit = os.waitstatus_to_exitcode(status)
            # ru_maxrss is in bytes on macOS and in KiB elsewhere.
            self.peak_mb = usage.ru_maxrss / (1 << 20 if sys.platform == 'darwin' else 1 << 10)
            self.log.close()
        return self.ended - self.started

    def log_tail(self):
        with open(self.log_path, 'rb') as f:
            return b'\n'.join(f.read().splitlines()[-15:]).decode(errors='replace')

    def wait_exit(self, timeout, each=None):
        deadline = time.monotonic() + timeout
        last = 0.0
        while (elapsed := self.poll()) is None:
            if time.monotonic() > deadline:
                raise BenchError('koganyd did not end in %d s; its log ends:\n%s'
                                 % (timeout, self.log_tail()))
            if each and time.monotonic() - last > 5:
                each()
                last = time.monotonic()
            time.sleep(0.02)
        return elapsed

    def wait_answer(self, timeout):
        deadline = time.monotonic() + timeout
        while True:
            if self.poll() is not None:
                raise BenchError('koganyd ended with %d at start; its log ends:\n%s'
                                 % (self.exit, self.log_tail()))
            try:
                self.rpc.call('getblockcount', timeout=5)
                return time.monotonic() - self.started
            except (OSError, BenchError):
                if time.monotonic() > deadline:
                    raise BenchError('koganyd did not answer within %d s; its log ends:\n%s'
                                     % (timeout, self.log_tail())) from None
                time.sleep(0.05)

    def stop(self, timeout=300):
        os.kill(self.pid, signal.SIGTERM)
        started = time.monotonic()
        self.wait_exit(timeout)
        return time.monotonic() - started

    def kill(self):
        """Clean up after an error. A process the system cannot end is left, not waited for."""
        if self.poll() is not None:
            return
        os.kill(self.pid, signal.SIGKILL)
        for _ in range(100):
            if self.poll() is not None:
                return
            time.sleep(0.1)
        print('warning: process %d did not end' % self.pid, file=sys.stderr)


# ---------------------------------------------------------------- the scenarios

def run_order(rounds):
    """A B, B A, A B, ...: what changes slowly over time meets both builds alike."""
    return [(number + 1, build) for number in range(rounds)
            for build in ('AB' if number % 2 == 0 else 'BA')]


def wait_for_quiet(max_load, longest, load=lambda: os.getloadavg()[0], sleep=time.sleep):
    """Wait until the load is at most `max_load`. Returns the load the run starts with."""
    waited = 0
    while (now := load()) > max_load:
        if waited >= longest:
            print('the load is still %.1f after %d s of waiting: this run is not to be trusted'
                  % (now, waited), flush=True)
            break
        if waited == 0:
            print('waiting for the load to fall from %.1f to %.1f' % (now, max_load), flush=True)
        sleep(5)
        waited += 5
    return now


def total_and_slowest(name, medians):
    """The sum over all calls, and over the slowest tenth of them (at least one)."""
    ordered = sorted(medians, reverse=True)
    tenth = ordered[:-(-len(ordered) // 10)]
    return {'%s all ms' % name: sum(ordered), '%s slowest ms' % name: sum(tenth)}



def digest(tool, path):
    done = subprocess.run([tool, path], capture_output=True, text=True)
    if done.returncode:
        raise BenchError('the digest tool failed: %s' % done.stderr.strip())
    lines = done.stdout.splitlines()
    tip = next(line for line in lines if line.startswith('tip '))
    return '%s %s' % (tip, lines[-1])


def run_sync(args, binary, root, base, record):
    if args.seed_state:
        copy_seed(args.seed_state, root)
    config, port = node_config(base, root, args.peer, args.to)
    node = Node(binary, root, config, port)
    peers = set()

    def watch():
        try:
            peers.update(p['addr'] for p in node.rpc.call('getpeerinfo', timeout=5))
        except (OSError, BenchError, KeyError, TypeError):
            pass

    try:
        seconds = node.wait_exit(args.timeout, watch)
        if node.exit != 0:
            raise BenchError('koganyd ended with %d; its log ends:\n%s'
                             % (node.exit, node.log_tail()))
    finally:
        node.kill()
    record['peers'] = sorted(peers)
    missing = {}
    if not args.digest_tool:
        missing['height and state'] = 'no --digest-tool was given'
    else:
        record['digest'] = digest(args.digest_tool, state_dir(root))
        tip = int(record['digest'].split()[1])
        if tip != args.to:
            raise BenchError('the run stopped at height %d, not at %d' % (tip, args.to))
    return {'sync seconds': seconds, 'peak memory MB': node.peak_mb}, missing


def run_serve(args, binary, root, base, record):
    copy_seed(args.seed_state, root)
    config, port = node_config(base, root, args.peer, None)
    values, missing = {}, {}
    node = Node(binary, root, config, port)
    try:
        values['start-up seconds'] = node.wait_answer(args.timeout)
        rpc = node.rpc
        tip = rpc.call('getblockcount')
        record['tip'] = tip

        def medians(name, calls):
            """The median time of each call in milliseconds, after one pass that is not counted."""
            try:
                for call in calls:
                    rpc.call(*call)
                passes = [[rpc.timed(*call)[0] for call in calls] for _ in range(args.repeat)]
                return [1000 * statistics.median(times) for times in zip(*passes)]
            except BenchError as error:
                missing[name] = str(error)
                return None

        count = min(args.blocks, tip)
        heights = sorted({tip - i * (args.block_range // max(count, 1) or 1)
                          for i in range(count)})
        heights = [str(h) for h in heights if h > 0]
        if not heights:
            missing['getblock'] = 'the state holds no block above genesis'
        for verbosity in (0, 2):
            name = 'getblock %d' % verbosity
            if times := medians(name, [('getblock', h, verbosity) for h in heights]):
                values.update(total_and_slowest(name, times))
        if not args.address:
            missing['getaddressutxos'] = 'no --address was given'
        for number, address in enumerate(args.address):
            name = 'getaddressutxos %d ms' % (number + 1)
            if times := medians(name, [('getaddressutxos', {'addresses': [address]})]):
                values[name] = times[0]

        if not args.mempool_file:
            missing['template ms'] = 'no --mempool-file was given'
        else:
            accepted, refused = 0, {}
            with open(args.mempool_file) as f:
                for line in filter(None, map(str.strip, f)):
                    try:
                        rpc.call('sendrawtransaction', line)
                        accepted += 1
                    except BenchError as error:
                        refused[str(error)] = refused.get(str(error), 0) + 1
            record['mempool'] = {'accepted': accepted, 'refused': refused}
            if refused or not accepted:
                missing['template ms'] = ('the mempool took %d transactions and refused: %s'
                                          % (accepted, refused))
            elif times := medians('template ms', [('getblocktemplate',)]):
                values['template ms'] = times[0]

        values['shutdown seconds'] = node.stop()
    finally:
        node.kill()
    values['peak memory MB'] = node.peak_mb
    return values, missing


# ---------------------------------------------------------------- the run

def sha256_of(path):
    with open(path, 'rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def build_info(path):
    version = subprocess.run([path, '--version'], capture_output=True, text=True, timeout=60)
    return {'path': path, 'version': version.stdout.strip(), 'sha256': sha256_of(path)}


def report(runs, args):
    """The table, and the exit code."""
    series = {}
    missing = {}
    for run in runs:
        for name, value in run['values'].items():
            series.setdefault(name, {'A': [], 'B': []})[run['build']].append(value)
        for name, why in run['missing'].items():
            missing.setdefault(name, '%s: %s' % (run['build'], why))
    results = {}
    if any(name.startswith('get') for name in series):
        print('\nreads are warm: each call was made once before it was timed')
    print('\n%-22s %12s %12s %12s %12s  %-9s %s'
          % ('metric', 'A median', 'A spread', 'B median', 'B spread', 'gate', 'difference'))
    for name, sides in series.items():
        if name in missing or not (sides['A'] and sides['B']):
            missing.setdefault(name, 'one build has no value')
            continue
        limit = args.memory_limit if name.startswith('peak memory') else args.limit
        v = results[name] = verdict(sides['A'], sides['B'], limit)
        print('%-22s %12.3f %12.3f %12.3f %12.3f  %-9s %s'
              % (name, v['a']['median'], v['a']['spread'], v['b']['median'], v['b']['spread'],
                 v['gate'], v['difference']))
    for name, why in missing.items():
        print('%-22s NOT MEASURED: %s' % (name, why))

    warnings = []
    peers = {p for run in runs for p in run['record'].get('peers', [])}
    if len(peers) > 1:
        warnings.append('blocks could come from %d peers: %s'
                        % (len(peers), ', '.join(sorted(peers))))
    digests = {run['record']['digest'] for run in runs if 'digest' in run['record']}
    if len(digests) > 1:
        warnings.append('the runs did not end in the same state: compare them with state_digest')
    if max(run['load_before'] for run in runs) > args.max_load:
        warnings.append('the machine was busy (load %.1f at the start of a run): times are not '
                        'to be trusted' % max(run['load_before'] for run in runs))
    for warning in warnings:
        print('WARNING: ' + warning)

    gates = [v['gate'] for v in results.values()]
    if 'FAIL' in gates or len(digests) > 1:
        code, word = 1, 'FAIL'
    elif 'UNDECIDED' in gates or missing or not gates or warnings:
        code, word = 3, 'UNDECIDED'
    else:
        code, word = 0, 'PASS'
    print('result: %s' % word)
    return {'metrics': results, 'missing': missing, 'warnings': warnings, 'result': word}, code


def parse(argv):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('scenario', choices=('sync', 'serve'))
    ap.add_argument('--a', required=True, help='koganyd, the baseline')
    ap.add_argument('--b', required=True, help='koganyd, the candidate')
    ap.add_argument('--config', required=True, help='koganyd configuration to start from')
    ap.add_argument('--work', required=True, help='an existing directory for the runs')
    ap.add_argument('--seed-state', help='the database directory of a stopped node, only read')
    ap.add_argument('--peer', help='the one node to take blocks from, HOST:PORT')
    ap.add_argument('--to', type=int, help='sync: the height to finalize')
    ap.add_argument('--digest-tool', help='sync: the state_digest binary; the ends must be equal')
    ap.add_argument('--address', action='append', default=[], help='serve: a busy address')
    ap.add_argument('--mempool-file', help='serve: raw transactions in hex, one on each line')
    ap.add_argument('--blocks', type=int, default=50, help='serve: heights to ask for')
    ap.add_argument('--block-range', type=int, default=5000, help='serve: spread below the tip')
    ap.add_argument('--repeat', type=int, default=5, help='serve: passes over the calls')
    ap.add_argument('--rounds', type=int, default=2)
    ap.add_argument('--limit', type=float, default=5.0, help='percent, for times')
    ap.add_argument('--memory-limit', type=float, default=10.0, help='percent')
    ap.add_argument('--max-load', type=float, default=2.0, help='a run should start at or below this load average')
    ap.add_argument('--load-wait', type=int, default=1800,
                    help='longest wait for that before each run, in seconds')
    ap.add_argument('--min-free-gb', type=float, default=20.0)
    ap.add_argument('--timeout', type=int, default=7 * 24 * 3600, help='seconds for one run')
    ap.add_argument('--json', help='write every value here')
    ap.add_argument('--keep', action='store_true', help='keep the directories of the runs')
    args = ap.parse_args(argv)
    if args.scenario == 'sync' and (args.to is None or not args.peer):
        ap.error('sync needs --to and --peer')
    if args.scenario == 'serve' and not args.seed_state:
        ap.error('serve needs --seed-state')
    if args.rounds < 1 or args.blocks < 1 or args.repeat < 1:
        ap.error('--rounds, --blocks and --repeat start at 1')
    for name in ('a', 'b', 'config', 'work', 'seed_state', 'digest_tool', 'mempool_file'):
        if (path := getattr(args, name)) is not None:
            path = os.path.abspath(path)
            if not os.path.exists(path):
                ap.error('%s does not exist' % path)
            setattr(args, name, path)
    return args


def end_on_signal(number, _frame):
    # As an exception, so that the running node is ended and its directory removed.
    raise BenchError('ended by signal %d' % number)


def main(argv=None):
    args = parse(argv)
    signal.signal(signal.SIGTERM, end_on_signal)
    signal.signal(signal.SIGHUP, end_on_signal)
    try:
        with open(args.config, 'rb') as f:
            base = tomllib.load(f)
        if args.seed_state:
            check_seed(args.seed_state)
        builds = {'A': build_info(args.a), 'B': build_info(args.b)}
        machine = {'system': platform.platform(), 'cpus': os.cpu_count()}
        print('machine %(system)s, %(cpus)d CPUs' % machine)
        for name, info in builds.items():
            print('%s %s\n  %s sha256 %s' % (name, info['version'], info['path'], info['sha256']))

        need = args.min_free_gb * 1e9 + (tree_bytes(args.seed_state) if args.seed_state else 0)
        runs = []
        for number, build in run_order(args.rounds):
            free = shutil.disk_usage(args.work).free
            if free < need:
                raise BenchError('%.1f GB free in %s, %.1f GB needed'
                                 % (free / 1e9, args.work, need / 1e9))
            load = wait_for_quiet(args.max_load, args.load_wait)
            root = tempfile.mkdtemp(prefix='bench-%s%d-' % (build, number), dir=args.work)
            record = {}
            try:
                scenario = run_sync if args.scenario == 'sync' else run_serve
                values, missing = scenario(args, builds[build]['path'], root, base, record)
            finally:
                if not args.keep:
                    shutil.rmtree(root, ignore_errors=True)
            runs.append({'build': build, 'round': number, 'load_before': load,
                         'values': values, 'missing': missing, 'record': record})
            print('%s round %d: %s' % (build, number, ', '.join(
                '%s %.3f' % item for item in values.items())), flush=True)
        summary, code = report(runs, args)
        if args.json:
            options = {k: v for k, v in vars(args).items() if k not in ('a', 'b')}
            with open(args.json, 'w') as f:
                json.dump({'machine': machine, 'builds': builds, 'options': options,
                           'runs': runs, **summary}, f, indent=1)
        return code
    except (BenchError, OSError, subprocess.SubprocessError, tomllib.TOMLDecodeError) as error:
        print('ERROR: %s' % error, file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
