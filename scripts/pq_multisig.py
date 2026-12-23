#!/usr/bin/env python3
# Copyright (c) 2026 The Ycash developers
# Distributed under the MIT software license, see the accompanying
# file COPYING or https://www.opensource.org/licenses/mit-license.php .
"""Reference model of Falcon multisig (docs/plans/yellowback-pq-multisig-spec.md).

Written from the specification, not from a node: every node line and every wallet is checked against it.
It holds the policy, output and address encodings, a script evaluator for OP_CHECKPQMULTISIG (0xc3) with the
ZIP-243 message, and the partial-transaction container.

  scripts/pq_multisig.py prove           # the three address versions: proof, and no overlap with any family
  scripts/pq_multisig.py sizes           # scriptSig, input, transaction and dust sizes, from built scripts
  scripts/pq_multisig.py vectors         # print scripts/data/pq_multisig_static.json (--write writes it)
  scripts/pq_multisig.py check           # regenerate the file and compare it byte for byte; replay every row
  scripts/pq_multisig.py selftest        # sign and evaluate the accepted and rejected spends of spec 3.9
  scripts/pq_multisig.py evaluate FILE   # replay pq_multisig_spends.json: every verdict must be the model's

Exit status 0 only if every check passes. Standard library only. Falcon itself (vectors, check, selftest,
evaluate) comes from ycash6's qa/rpc-tests/test_framework/pq.py: the verifier is pure Python, the signer is
the node's vendored C, built once with $CC. `--ycash6 DIR` or $YCASH6_DIR names that tree; the default is
ycash6/ beside scripts/, or the one of the workspace that a wt/ worktree belongs to.

The signing randomness below is fixed so that the vectors can be regenerated. A wallet never does that (spec 6).
"""
import argparse
import base64
import binascii
import functools
import hashlib
import importlib.util
import json
import os
import struct
import sys

import pq_addr_prefix as prefix

HERE = os.path.dirname(os.path.abspath(__file__))
STATIC_FILE = os.path.join(HERE, "data", "pq_multisig_static.json")

# --- Constants (spec 3.1) -------------------------------------------------------------------------------------

OP_CHECKPQSIG, OP_CHECKPQMULTISIG = 0xC2, 0xC3
POLICY_TAG = b"YcashPQMultisig1"
SCHEME_SLH, SCHEME_FALCON, SCHEME_BONSAI = 1, 2, 3
MAX_KEYS = 16
MAX_STANDARD_K = 5
SIGHASH_ALL = 1
PK_BYTES, SIG_BYTES = 897, 667                     # a signature with its hash type
CHUNKS = (520, SIG_BYTES - 520, 520, PK_BYTES - 520)     # 520, 147, 520, 377
MAX_STANDARD_SCRIPTSIG = 9000
MAX_SCRIPT, MAX_ELEMENT, MAX_OPS, MAX_STACK = 10000, 520, 201, 1000
MAX_MONEY = 21_000_000 * 100_000_000

BRANCH_PQREADY, BRANCH_VAULT = 0x50515231, 0x6D5B7A31
SAPLING_GROUP, YUGEN_GROUP = 0x892F2085, 0x59474E47

FLAGS = {name: 1 << bit for name, bit in {
    "P2SH": 0, "STRICTENC": 1, "LOW_S": 3, "NULLDUMMY": 4, "SIGPUSHONLY": 5, "MINIMALDATA": 6,
    "DISCOURAGE_UPGRADABLE_NOPS": 7, "CLEANSTACK": 8, "CHECKLOCKTIMEVERIFY": 9, "CHECKSEQUENCEVERIFY": 10,
    "VAULT": 11, "PQ_FALCON": 12, "PQ": 13, "PQ_BONSAI": 14}.items()}
BLOCK_FLAGS = ("P2SH", "CHECKLOCKTIMEVERIFY", "PQ", "PQ_FALCON")
RELAY_FLAGS = BLOCK_FLAGS + ("STRICTENC", "MINIMALDATA", "LOW_S", "NULLDUMMY", "CLEANSTACK",
                             "DISCOURAGE_UPGRADABLE_NOPS")

NETWORKS = ("main", "test", "regtest")             # the container's network byte is the index
PREFIXES = {"main": ("sqk", 0x4DDD99), "test": ("tqk", 0x4F65AE), "regtest": ("rqk", 0x4C5584)}
BONSAI = {"main": ("sqb", 0x4DDC8C), "test": ("tqb", 0x4F64A1), "regtest": ("rqb", 0x4C5477)}
YED_FORMS = {"main": "ybk", "test": "ytk", "regtest": "yrk"}         # no such address exists
BONSAI_YED_FORMS = {"main": "ybb", "test": "ytb", "regtest": "yrb"}  # nor this


class Unsupported(Exception):
    """The model does not cover this script or transaction. Never a verdict."""


class ContainerError(Exception):
    """A container is refused; str() is the RPC error text of spec 4.3."""


# --- Falcon, from ycash6 --------------------------------------------------------------------------------------

_ycash6_dir = None


@functools.lru_cache(maxsize=None)
def falcon():
    """ycash6's pq.py, loaded as a file: it needs no other module for what is used here."""
    root = os.path.dirname(HERE)
    tried = [_ycash6_dir] if _ycash6_dir else [os.path.join(root, "ycash6"),
                                                os.path.join(root, "..", "..", "ycash6")]
    for tree in tried:
        path = os.path.join(tree, "qa", "rpc-tests", "test_framework", "pq.py")
        if os.path.isfile(path):
            spec = importlib.util.spec_from_file_location("ycash_pq", os.path.abspath(path))
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            return module
    raise SystemExit("ycash6 tree not found (tried: %s); use --ycash6 DIR" % ", ".join(tried))


@functools.lru_cache(maxsize=None)
def pq_verify(scheme, pk, sig, message):
    return falcon().verify(scheme, pk, sig, message)


def sha256(data):
    return hashlib.sha256(data).digest()


# --- Policy, output, address (spec 3.2, 3.7) ------------------------------------------------------------------

def key_hash(pk, scheme=SCHEME_FALCON):
    return sha256(bytes([scheme]) + pk)


def raw_policy(k, n, hashes):
    """The bytes as given, valid or not."""
    return bytes([k, n]) + b"".join(hashes)


def parse_policy(data):
    """(k, n, hashes), or None: step 5 of spec 3.3."""
    if len(data) < 34:
        return None
    k, n = data[0], data[1]
    if not 1 <= n <= MAX_KEYS or not 1 <= k <= n or len(data) != 2 + 32 * n:
        return None
    hashes = [data[2 + 32 * i:34 + 32 * i] for i in range(n)]
    if any(a >= b for a, b in zip(hashes, hashes[1:])):
        return None
    return k, n, hashes


def make_policy(k, hashes):
    """The policy of a key set, in whatever order the hashes come."""
    policy = raw_policy(k, len(hashes), sorted(hashes))
    if parse_policy(policy) is None:
        raise ValueError("not a policy")
    return policy


def policy_hash(policy):
    return sha256(POLICY_TAG + bytes([SCHEME_FALCON]) + policy)


def output_script(phash):
    return b"\x20" + phash + bytes([0x50 + SCHEME_FALCON, OP_CHECKPQMULTISIG])


def single_script(khash, scheme=SCHEME_FALCON):
    return b"\x20" + khash + bytes([0x50 + scheme, OP_CHECKPQSIG])


def address(network, phash):
    return prefix.b58check(PREFIXES[network][1].to_bytes(3, "big") + phash)


def key_address(network, khash):
    return prefix.b58check(prefix.D9[(network, "yec", SCHEME_FALCON)][1].to_bytes(3, "big") + khash)


def b58decode_check(text):
    """The bytes under a Base58Check string, or None."""
    n = 0
    for c in text:
        if c not in prefix.B58:
            return None
        n = n * 58 + prefix.B58.index(c)
    data = b"\0" * (len(text) - len(text.lstrip("1"))) + n.to_bytes((n.bit_length() + 7) // 8, "big")
    if len(data) < 4 or sha256(sha256(data[:-4]))[:4] != data[-4:]:
        return None
    return data[:-4]


def decode_address(network, text):
    """The policy hash of a multisig address of this network, or None."""
    data = b58decode_check(text)
    if data is None or len(data) != 35 or data[:3] != PREFIXES[network][1].to_bytes(3, "big"):
        return None
    return data[3:]


def decode_key_address(network, text):
    data = b58decode_check(text)
    want = prefix.D9[(network, "yec", SCHEME_FALCON)][1].to_bytes(3, "big")
    return data[3:] if data is not None and len(data) == 35 and data[:3] == want else None


def make_record(network, policy):
    """The policy record of spec 4.2."""
    k, n, hashes = parse_policy(policy)
    return {"type": "ycash-pqmultisig", "version": 1, "network": network, "scheme": SCHEME_FALCON, "k": k, "n": n,
            "keys": [key_address(network, h) for h in hashes], "address": address(network, policy_hash(policy))}


def create_error(k, n):
    """What pqmultisig_create answers for k and n (spec 4.3): "" where a wallet may create the policy."""
    if not 2 <= n <= MAX_KEYS:
        return "pqmultisig-n-out-of-range"
    if not 1 <= k <= n:
        return "pqmultisig-k-out-of-range"
    return "pqmultisig-k-not-relayable" if k > MAX_STANDARD_K else ""


# --- Serialization --------------------------------------------------------------------------------------------

def compact_size(n):
    if n < 253:
        return bytes([n])
    if n <= 0xFFFF:
        return b"\xfd" + struct.pack("<H", n)
    if n <= 0xFFFFFFFF:
        return b"\xfe" + struct.pack("<I", n)
    return b"\xff" + struct.pack("<Q", n)


class Reader:
    """Bounded reader: every length is compared with what is left before anything is taken."""

    def __init__(self, data):
        self.data, self.pos = data, 0

    def left(self):
        return len(self.data) - self.pos

    def take(self, n):
        if n > self.left():
            raise ValueError("truncated")
        self.pos += n
        return self.data[self.pos - n:self.pos]

    def uint(self, size):
        return int.from_bytes(self.take(size), "little")

    def int64(self):
        return struct.unpack("<q", self.take(8))[0]

    def size(self):
        first = self.uint(1)
        if first < 253:
            return first
        width, least = {253: (2, 253), 254: (4, 0x10000), 255: (8, 0x100000000)}[first]
        n = self.uint(width)
        if n < least:
            raise ValueError("compactSize is not minimal")
        return n

    def var(self):
        return self.take(self.size())


class Tx:
    """A v4 Sapling-format transaction with transparent parts only."""

    def __init__(self, vin, vout, lock_time=0, expiry=0):
        self.vin = [list(i) for i in vin]           # [txid + index (36 bytes), scriptSig, sequence]
        self.vout = [tuple(o) for o in vout]        # (value, script)
        self.lock_time, self.expiry = lock_time, expiry

    def copy(self):
        return Tx(self.vin, self.vout, self.lock_time, self.expiry)

    def serialize(self):
        out = struct.pack("<II", 0x80000004, SAPLING_GROUP) + compact_size(len(self.vin))
        for prevout, script, sequence in self.vin:
            out += prevout + compact_size(len(script)) + script + struct.pack("<I", sequence)
        out += compact_size(len(self.vout))
        for value, script in self.vout:
            out += struct.pack("<q", value) + compact_size(len(script)) + script
        return out + struct.pack("<IIq", self.lock_time, self.expiry, 0) + b"\0\0\0"

    def txid(self):
        return sha256(sha256(self.serialize()))[::-1].hex()

    @classmethod
    def parse(cls, data):
        r = Reader(data)
        if r.uint(4) != 0x80000004 or r.uint(4) != SAPLING_GROUP:
            raise ValueError("not a v4 Sapling-format transaction")
        vin, vout = [], []
        for _ in range(r.size()):
            vin.append((r.take(36), r.var(), r.uint(4)))
        for _ in range(r.size()):
            vout.append((r.int64(), r.var()))
        tx = cls(vin, vout, r.uint(4), r.uint(4))
        if r.take(8) != bytes(8) or r.size() or r.size() or r.size():
            raise ValueError("a Sapling part or a JoinSplit")
        if r.left():
            raise ValueError("bytes after the transaction")
        return tx


def blake(person, data):
    return hashlib.blake2b(data, digest_size=32, person=person).digest()


def sighash(tx, n_in, script_code, amount, branch_id, hash_type=SIGHASH_ALL):
    """The ZIP-243 per-input hash, in memory order, for a transaction without shielded parts."""
    base, anyone = hash_type & 0x1F, bool(hash_type & 0x80)
    zero = bytes(32)
    outputs = [struct.pack("<q", v) + compact_size(len(s)) + s for v, s in tx.vout]
    prevouts = zero if anyone else blake(b"ZcashPrevoutHash", b"".join(i[0] for i in tx.vin))
    sequences = zero if anyone or base in (2, 3) else \
        blake(b"ZcashSequencHash", b"".join(struct.pack("<I", i[2]) for i in tx.vin))
    if base not in (2, 3):
        outs = blake(b"ZcashOutputsHash", b"".join(outputs))
    else:
        outs = blake(b"ZcashOutputsHash", outputs[n_in]) if base == 3 and n_in < len(outputs) else zero
    prevout, _, sequence = tx.vin[n_in]
    return blake(b"ZcashSigHash" + struct.pack("<I", branch_id),
                 struct.pack("<II", 0x80000004, SAPLING_GROUP) + prevouts + sequences + outs + zero * 3
                 + struct.pack("<IIqI", tx.lock_time, tx.expiry, 0, hash_type)
                 + prevout + compact_size(len(script_code)) + script_code
                 + struct.pack("<qI", amount, sequence))


# --- Script evaluation (spec 3.3) -----------------------------------------------------------------------------

def push(data):
    if not data:
        return b"\0"
    if len(data) == 1 and 1 <= data[0] <= 16:
        return bytes([0x50 + data[0]])
    if data == b"\x81":
        return b"\x4f"
    return push_long(data)


def push_long(data):
    """A length-prefixed push, never OP_n."""
    if len(data) <= 75:
        return bytes([len(data)]) + data
    if len(data) <= 255:
        return bytes([0x4C, len(data)]) + data
    return b"\x4d" + struct.pack("<H", len(data)) + data


def operations(script):
    """(opcode, data or None); ends with (None, None) where the script is cut off inside a push."""
    pos = 0
    while pos < len(script):
        op = script[pos]
        pos += 1
        if op > 0x4E:
            yield op, None
            continue
        size = op
        if op >= 0x4C:
            width = 1 << (op - 0x4C)
            if pos + width > len(script):
                yield None, None
                return
            size = int.from_bytes(script[pos:pos + width], "little")
            pos += width
        if pos + size > len(script):
            yield None, None
            return
        yield op, script[pos:pos + size]
        pos += size


def push_only(script):
    return all(op is not None and op <= 0x60 for op, _ in operations(script))


class ScriptError(Exception):
    pass


def truthy(item):
    return any(item[:-1]) or bool(item) and item[-1] not in (0, 0x80)


class Checker:
    """What a script needs from its transaction. `verifications` counts signature checks."""

    def __init__(self, tx, n_in, amount, branch_id):
        self.tx, self.n_in, self.amount, self.branch_id = tx, n_in, amount, branch_id
        self.verifications = 0

    def check(self, scheme, sig, pk, script_code):
        self.verifications += 1
        message = sighash(self.tx, self.n_in, script_code, self.amount, self.branch_id, sig[-1])
        return pq_verify(scheme, pk, sig[:-1], message)


def op_checkpqmultisig(stack, script, flags, checker):
    """Steps 2 to 11 of spec 3.3."""
    if len(stack) < 3:                                                       # 2
        raise ScriptError("INVALID_STACK_OPERATION")
    if stack[-1] != bytes([SCHEME_FALCON]) or not flags & FLAGS["PQ_FALCON"]:   # 3
        raise ScriptError("PQ_SCHEME")
    if len(stack[-2]) != 32:                                                 # 4
        raise ScriptError("PQ_SIZE")
    policy = parse_policy(stack[-3])                                         # 5
    if policy is None:
        raise ScriptError("PQ_MULTISIG_POLICY")
    if policy_hash(stack[-3]) != stack[-2]:                                  # 6
        raise ScriptError("PQ_MULTISIG_HASH")
    k, _, hashes = policy
    if len(stack) < 3 + 4 * k:                                               # 7
        raise ScriptError("INVALID_STACK_OPERATION")
    base = len(stack) - 3 - 4 * k
    signers = [stack[base + 4 * j:base + 4 * j + 4] for j in range(k)]
    if any(len(chunk) != size for s in signers for chunk, size in zip(s, CHUNKS)):   # 8
        raise ScriptError("PQ_CHUNK")
    if any(s[1][-1] != SIGHASH_ALL for s in signers):                        # 9
        raise ScriptError("SIG_HASHTYPE")
    position = -1
    for sig_a, sig_b, pk_a, pk_b in signers:                                 # 10
        khash = key_hash(pk_a + pk_b)
        if khash not in hashes[position + 1:]:
            raise ScriptError("PQ_MULTISIG_KEY")
        position = hashes.index(khash)
        if not checker.check(SCHEME_FALCON, sig_a + sig_b, pk_a + pk_b, script):
            raise ScriptError("PQ_MULTISIG_SIG")
    del stack[base:]                                                         # 11
    stack.append(b"\1")


def op_checkpqsig(stack, script, flags, checker):
    """OP_CHECKPQSIG as it is today (quantum spec), so that the two opcodes can be tested together."""
    if len(stack) < 2:
        raise ScriptError("INVALID_STACK_OPERATION")
    if stack[-1] == bytes([SCHEME_BONSAI]) and flags & FLAGS["PQ_BONSAI"]:
        raise Unsupported("scheme 3 is not in this model")
    if stack[-1] not in (b"\1", b"\2") or stack[-1] == b"\2" and not flags & FLAGS["PQ_FALCON"]:
        raise ScriptError("PQ_SCHEME")
    scheme = stack[-1][0]
    if len(stack[-2]) != 32:
        raise ScriptError("PQ_SIZE")
    lengths = (falcon().PUBKEY_SIZE[scheme], falcon().SIG_SIZE[scheme] + 1)
    below, parts = 2, []
    for length in lengths:
        if len(stack) < below + 1:
            raise ScriptError("INVALID_STACK_OPERATION")
        count = stack[-below - 1]
        if len(count) != 1 or not 1 <= count[0] <= -(-length // MAX_ELEMENT):
            raise ScriptError("PQ_CHUNK")
        end = len(stack) - below - 1
        if end < count[0]:
            raise ScriptError("INVALID_STACK_OPERATION")
        parts.append(stack[end - count[0]:end])
        below += 1 + count[0]
    if any(len(c) != MAX_ELEMENT for part in parts for c in part[:-1]):
        raise ScriptError("PQ_CHUNK")
    pk, sig = (b"".join(part) for part in parts)
    if (len(pk), len(sig)) != lengths:
        raise ScriptError("PQ_SIZE")
    if sig[-1] == 0x11:
        raise Unsupported("shared signatures are not in this model")
    if flags & FLAGS["STRICTENC"] and sig[-1] & 0x7F not in (1, 2, 3):
        raise ScriptError("SIG_HASHTYPE")
    ok = key_hash(pk, scheme) == stack[-2] and checker.check(scheme, sig, pk, script)
    del stack[len(stack) - below:]
    stack.append(b"\1" if ok else b"")


def eval_script(stack, script, flags, checker):
    """The part of EvalScript that these spends use. An opcode outside it raises Unsupported when executed."""
    if len(script) > MAX_SCRIPT:
        raise ScriptError("SCRIPT_SIZE")
    ops = pq_checks = 0
    branches = []

    def need(n):
        if len(stack) < n:
            raise ScriptError("INVALID_STACK_OPERATION")

    for op, data in operations(script):
        if op is None:
            raise ScriptError("BAD_OPCODE")
        if data is not None and len(data) > MAX_ELEMENT:
            raise ScriptError("PUSH_SIZE")
        if op > 0x60:
            ops += 1
            if ops > MAX_OPS:
                raise ScriptError("OP_COUNT")
        if op in range(0x7E, 0x82) or op in range(0x83, 0x87) or op in (0x8D, 0x8E, 0xAB) or op in range(0x95, 0x9A):
            raise ScriptError("DISABLED_OPCODE")
        run = all(branches)
        if op <= 0x4E:
            if run:
                if flags & FLAGS["MINIMALDATA"] and push(data)[0] != op:
                    raise ScriptError("MINIMALDATA")
                stack.append(data)
        elif op in (0x63, 0x64):                                             # IF, NOTIF
            value = False
            if run:
                if not stack:
                    raise ScriptError("UNBALANCED_CONDITIONAL")
                value = truthy(stack.pop()) == (op == 0x63)
            branches.append(value)
        elif op in (0x67, 0x68):                                             # ELSE, ENDIF
            if not branches:
                raise ScriptError("UNBALANCED_CONDITIONAL")
            if op == 0x67:
                branches[-1] = not branches[-1]
            else:
                branches.pop()
        elif not run:
            if op in (0x65, 0x66):                                           # VERIF, VERNOTIF
                raise ScriptError("BAD_OPCODE")
        elif op == 0x4F or 0x51 <= op <= 0x60:
            stack.append(b"\x81" if op == 0x4F else bytes([op - 0x50]))
        elif op == 0x61:                                                     # NOP
            pass
        elif op == 0x69:                                                     # VERIFY
            need(1)
            if not truthy(stack[-1]):
                raise ScriptError("VERIFY")
            stack.pop()
        elif op == 0x75:                                                     # DROP
            need(1)
            stack.pop()
        elif op == 0x76:                                                     # DUP
            need(1)
            stack.append(stack[-1])
        elif op == 0xA9:                                                     # HASH160
            need(1)
            stack.append(hash160(stack.pop()))
        elif op in (0x87, 0x88):                                             # EQUAL, EQUALVERIFY
            need(2)
            same = stack.pop() == stack.pop()
            if op == 0x87:
                stack.append(b"\1" if same else b"")
            elif not same:
                raise ScriptError("EQUALVERIFY")
        elif op in (OP_CHECKPQSIG, OP_CHECKPQMULTISIG):
            if not flags & FLAGS["PQ"]:                                      # step 0
                raise ScriptError("BAD_OPCODE")
            pq_checks += 1                                                   # step 1: one counter for both
            if pq_checks > 1:
                raise ScriptError("PQ_COUNT")
            (op_checkpqsig if op == OP_CHECKPQSIG else op_checkpqmultisig)(stack, script, flags, checker)
        elif 0xBA <= op <= 0xBF or op > OP_CHECKPQMULTISIG:
            raise ScriptError("BAD_OPCODE")
        else:
            raise Unsupported("opcode 0x%02x is not in this model" % op)
        if len(stack) > MAX_STACK:
            raise ScriptError("STACK_SIZE")
    if branches:
        raise ScriptError("UNBALANCED_CONDITIONAL")


def hash160(data):
    try:
        return hashlib.new("ripemd160", sha256(data)).digest()
    except ValueError as e:
        raise Unsupported("this Python has no RIPEMD-160") from e


def flag_bits(flags):
    """Flags as names, a comma-separated string or the number."""
    if isinstance(flags, int):
        return flags
    names = [f for f in flags.split(",") if f] if isinstance(flags, str) else flags
    return sum(FLAGS[name] for name in set(names))


def evaluate(tx, n_in, spent, flags, branch_id=BRANCH_PQREADY, checker=None):
    """Evaluate input n_in of tx (a Tx or its bytes). `spent` has one (value, scriptPubKey) for each input.
    Returns "OK" or the node's error name without SCRIPT_ERR_."""
    tx = tx if isinstance(tx, Tx) else Tx.parse(tx)
    if len(spent) != len(tx.vin):
        raise ValueError("one spent output for each input")
    flags = flag_bits(flags)
    amount, script_pubkey = spent[n_in]
    script_sig = tx.vin[n_in][1]
    checker = checker or Checker(tx, n_in, amount, branch_id)
    if not script_sig and len(script_pubkey) == 35 and script_pubkey[-1] == OP_CHECKPQSIG and flags & FLAGS["PQ"]:
        raise Unsupported("shared signatures are not in this model")
    try:
        if flags & FLAGS["SIGPUSHONLY"] and not push_only(script_sig):
            raise ScriptError("SIG_PUSHONLY")
        stack = []
        eval_script(stack, script_sig, flags, checker)
        saved = list(stack)
        eval_script(stack, script_pubkey, flags, checker)
        if not stack or not truthy(stack[-1]):
            raise ScriptError("EVAL_FALSE")
        if flags & FLAGS["P2SH"] and is_p2sh(script_pubkey):
            if not push_only(script_sig):
                raise ScriptError("SIG_PUSHONLY")
            stack = saved
            eval_script(stack, stack.pop(), flags, checker)
            if not stack or not truthy(stack[-1]):
                raise ScriptError("EVAL_FALSE")
        if flags & FLAGS["CLEANSTACK"] and len(stack) != 1:
            raise ScriptError("CLEANSTACK")
    except ScriptError as e:
        return str(e)
    return "OK"


def is_p2sh(script):
    return len(script) == 23 and script[:2] == b"\xa9\x14" and script[-1] == 0x87


def standard_input(script_sig):
    """The input rule of spec 3.6 for a coin at a multisig address, apart from the first-use height."""
    if len(script_sig) > MAX_STANDARD_SCRIPTSIG or not push_only(script_sig):
        return False
    pushes = [data for _, data in operations(script_sig)]
    policy = parse_policy(pushes[-1]) if pushes and pushes[-1] is not None else None
    return policy is not None and len(pushes) == 4 * policy[0] + 1


# --- Signing --------------------------------------------------------------------------------------------------

def script_sig(signers, policy):
    """signers: (signature with hash type, public key), in ascending key order."""
    out = b""
    for sig, pk in signers:
        out += push(sig[:520]) + push(sig[520:]) + push(pk[:520]) + push(pk[520:])
    return out + push(policy)


def entropy_for(*parts):
    """88 fixed bytes: vectors only."""
    return hashlib.shake_256(b"ycash-pq-multisig-static-1 entropy " + repr(parts).encode()).digest(88)


def sign_message(key, message, label, hash_type=SIGHASH_ALL):
    sig = falcon().falcon_sign(key["sk"], message, entropy_for(label, key["pk"].hex(), message.hex()))
    if not pq_verify(SCHEME_FALCON, key["pk"], sig, message):
        raise ValueError("the signer made a signature that does not verify")
    return sig + bytes([hash_type])


def sign(tx, n_in, spent, keys, policy, branch_id=BRANCH_PQREADY):
    """The scriptSig that `keys` (dicts with pk and sk) make for input n_in. Any key set may be given: this also
    builds the spends that must be rejected, as long as the caller gives exactly those keys."""
    amount, script_pubkey = spent[n_in]
    message = sighash(tx, n_in, script_pubkey, amount, branch_id)
    ordered = sorted(keys, key=lambda key: key_hash(key["pk"]))
    return script_sig([(sign_message(key, message, "spend"), key["pk"]) for key in ordered], policy)


# --- Container (spec 4.4) -------------------------------------------------------------------------------------

MAGIC = b"YPMT"
MALFORMED = "pqmultisig-container-malformed"
SHAPE = "pqmultisig-container-shape"
MAX_CONTAINER = 2_097_152                          # bytes, decoded
MAX_CONTAINER_TEXT = 2_796_204                     # characters: 4 * ceil(MAX_CONTAINER / 3)


def output_known(script):
    """P2PKH, P2SH, TX_PQPKH or TX_PQMULTISIG."""
    return (len(script) == 25 and script[:3] == b"\x76\xa9\x14" and script[-2:] == b"\x88\xac" or is_p2sh(script)
            or len(script) == 35 and script[0] == 0x20
            and (script[33] - 0x50 in (1, 2, 3) and script[34] == OP_CHECKPQSIG
                 or script[33] == 0x52 and script[34] == OP_CHECKPQMULTISIG))


def money(value):
    return 0 <= value <= MAX_MONEY


class Container:
    def __init__(self, network, branch_id, tx, policy, amounts, signers=()):
        self.network, self.branch_id, self.tx, self.policy = network, branch_id, tx, policy
        self.amounts, self.signers = list(amounts), dict(signers)    # signers: key index -> (pk, [signature])

    def head(self):
        """All bytes from magic to amounts: two containers combine only if these are equal."""
        raw = self.tx.serialize()
        return (MAGIC + b"\1" + bytes([NETWORKS.index(self.network)]) + struct.pack("<I", self.branch_id)
                + compact_size(len(raw)) + raw + compact_size(len(self.policy)) + self.policy
                + b"".join(struct.pack("<q", a) for a in self.amounts))

    def body(self):
        out = self.head() + bytes([len(self.signers)])
        for index, (pk, sigs) in sorted(self.signers.items()):
            out += bytes([index]) + pk + b"".join(sigs)
        return out

    def encode(self):
        return seal(self.body())

    @classmethod
    def decode(cls, text, network):
        """Every refusal of spec 4.4, in the order of its table."""
        if len(text) > MAX_CONTAINER_TEXT:
            raise ContainerError(MALFORMED)
        try:
            raw = base64.b64decode(text, validate=True)
        except (binascii.Error, ValueError) as e:
            raise ContainerError(MALFORMED) from e
        if len(raw) > MAX_CONTAINER:               # that many characters can also hold one byte more
            raise ContainerError(MALFORMED)
        if base64.b64encode(raw).decode() != text or len(raw) < 5 or raw[:4] != MAGIC:
            raise ContainerError(MALFORMED)
        if raw[4] != 1:
            raise ContainerError("pqmultisig-container-version")
        if len(raw) < 38 or sha256(raw[:-32]) != raw[-32:]:
            raise ContainerError(MALFORMED)
        if raw[5] >= len(NETWORKS) or NETWORKS[raw[5]] != network:
            raise ContainerError("pqmultisig-container-network")
        r = Reader(raw[:-32])
        r.take(6)
        try:
            branch_id, raw_tx = r.uint(4), r.var()
        except ValueError as e:
            raise ContainerError(MALFORMED) from e
        try:
            tx = Tx.parse(raw_tx)
        except ValueError as e:
            raise ContainerError(SHAPE) from e
        if not tx.vin or any(i[1] for i in tx.vin) or not all(money(v) and output_known(s) for v, s in tx.vout):
            raise ContainerError(SHAPE)
        try:
            policy = r.var()
            parsed = parse_policy(policy)
            amounts = [r.int64() for _ in tx.vin]
            total, paid = sum(amounts), sum(v for v, _ in tx.vout)
            if parsed is None or not all(money(a) for a in amounts) or not money(total) or paid > total:
                raise ValueError("policy or amounts")
            count, signers, last = r.uint(1), {}, -1
            if count > MAX_KEYS or r.left() != count * (1 + PK_BYTES + SIG_BYTES * len(tx.vin)):
                raise ValueError("signer records")
            for _ in range(count):
                index = r.uint(1)
                if not last < index < parsed[1]:
                    raise ValueError("signer index")
                pk = r.take(PK_BYTES)
                if key_hash(pk) != parsed[2][index]:
                    raise ValueError("signer key")
                signers[index], last = (pk, [r.take(SIG_BYTES) for _ in tx.vin]), index
        except ValueError as e:
            raise ContainerError(MALFORMED) from e
        return cls(network, branch_id, tx, policy, amounts, signers)

    def spent(self):
        script = output_script(policy_hash(self.policy))
        return [(amount, script) for amount in self.amounts]

    def valid(self, index):
        """A record is valid if every one of its signatures is."""
        pk, sigs = self.signers[index]
        return all(sig[-1] == SIGHASH_ALL
                   and pq_verify(SCHEME_FALCON, pk, sig[:-1], sighash(self.tx, i, script, amount, self.branch_id))
                   for i, (sig, (amount, script)) in enumerate(zip(sigs, self.spent())))

    def add(self, key):
        _, _, hashes = parse_policy(self.policy)
        sigs = [sign_message(key, sighash(self.tx, i, script, amount, self.branch_id), "container")
                for i, (amount, script) in enumerate(self.spent())]
        return Container(self.network, self.branch_id, self.tx, self.policy, self.amounts,
                         {**self.signers, hashes.index(key_hash(key["pk"])): (key["pk"], sigs)})

    def good(self):
        return [i for i in sorted(self.signers) if self.valid(i)]

    def finalize(self):
        """The signed transaction, with the k valid signers of the lowest positions."""
        k = parse_policy(self.policy)[0]
        good = self.good()
        if len(good) < k:
            raise ContainerError("pqmultisig-incomplete")
        tx = self.tx.copy()
        for i, vin in enumerate(tx.vin):
            vin[1] = script_sig([(self.signers[j][1][i], self.signers[j][0]) for j in good[:k]], self.policy)
        return tx

    def summary(self):
        """What a reader must find in it, in the terms of pqmultisig_decode."""
        k, n, hashes = parse_policy(self.policy)
        have = len(self.good())
        return {"branchid": "%08x" % self.branch_id, "address": address(self.network, policy_hash(self.policy)),
                "k": k, "n": n,
                "inputs": [{"txid": i[0][:32][::-1].hex(), "vout": int.from_bytes(i[0][32:], "little"), "amount": a}
                           for i, a in zip(self.tx.vin, self.amounts)],
                "outputs": [{"script": s.hex(), "amount": v} for v, s in self.tx.vout],
                "fee": sum(self.amounts) - sum(v for v, _ in self.tx.vout), "expiryheight": self.tx.expiry,
                "signers": [{"address": key_address(self.network, hashes[i]), "valid": self.valid(i)}
                            for i in sorted(self.signers)],
                "have": have, "need": k, "complete": have >= k}


def combine(containers):
    """The union of the signer records. Of several valid records for one key, the one with the smallest bytes is
    kept, so the order of the containers never matters."""
    if len({c.head() for c in containers}) != 1:
        raise ContainerError("pqmultisig-container-mismatch")
    union = {}
    for c in containers:
        for index, record in sorted(c.signers.items()):
            if not c.valid(index):
                raise ContainerError("pqmultisig-signature-invalid")
            # Index and key are the same in both records, so this compares the whole records.
            if index not in union or b"".join(record[1]) < b"".join(union[index][1]):
                union[index] = record
    first = containers[0]
    result = Container(first.network, first.branch_id, first.tx, first.policy, first.amounts, union)
    if len(result.body()) + 32 > MAX_CONTAINER:
        raise ContainerError(MALFORMED)
    return result


def seal(body):
    return base64.b64encode(body + sha256(body)).decode()


# --- Keys and shared fixtures ---------------------------------------------------------------------------------

# The seeds of the three Falcon keys of ycash6 src/test/data/pq_vectors.json (labels "... scheme 2 key 0..2");
# spec 3.8 uses them. The other keys follow the same rule with this file's label.
@functools.lru_cache(maxsize=None)
def test_key(i):
    if i < 3:
        path = os.path.join(os.path.dirname(falcon().__file__), "..", "..", "..", "src", "test", "data",
                            "pq_vectors.json")
        with open(path, encoding="utf-8") as f:
            seed = bytes.fromhex([k for k in json.load(f)["keys"] if k["scheme"] == SCHEME_FALCON][i]["seed"])
    else:
        seed = hashlib.shake_256(b"ycash-pq-multisig-static-1 key %d" % i).digest(48)
    pk, sk = falcon().falcon_keygen(seed)
    return {"seed": seed, "pk": pk, "sk": sk, "hash": key_hash(pk)}


def test_keys(n):
    return [test_key(i) for i in range(n)]


def prevout(label, index=0):
    return sha256(b"ycash-pq-multisig-static-1 coin " + label.encode()) + struct.pack("<I", index)


P2PKH = b"\x76\xa9\x14" + bytes(range(20)) + b"\x88\xac"
P2SH = b"\xa9\x14" + bytes(range(20, 40)) + b"\x87"

# --- Static vectors (spec 3.9) --------------------------------------------------------------------------------

POLICY_SETS = [(1, 1), (1, 2), (2, 2), (1, 3), (2, 3), (3, 3), (3, 5), (5, 5), (4, 7), (3, 8), (5, 9), (5, 16),
               (6, 16)]


def policy_rows():
    rows = []
    for k, n in POLICY_SETS:
        hashes = [key["hash"] for key in test_keys(n)]           # as supplied: creation order, not sorted
        policy = make_policy(k, hashes)
        phash = policy_hash(policy)
        blank = script_sig([(bytes(SIG_BYTES), bytes(PK_BYTES))] * k, policy)
        error = create_error(k, n)
        row = {"name": "%d-of-%d" % (k, n), "k": k, "n": n, "keyhashes": [h.hex() for h in hashes],
               "policy": policy.hex(), "policyhash": phash.hex(), "script": output_script(phash).hex(),
               "addresses": {net: address(net, phash) for net in NETWORKS},
               "scriptsig_size": len(blank), "standard": standard_input(blank), "create_error": error}
        if not error:
            row["record"] = make_record("main", policy)
        rows.append(row)
    return rows


def invalid_policy_rows():
    h = sorted(key["hash"] for key in test_keys(3))
    many = sorted(sha256(b"ycash-pq-multisig-static-1 hash %d" % i) for i in range(17))
    good = raw_policy(2, 3, h)
    cases = [("empty", b""), ("k and n only", raw_policy(1, 1, [])), ("33 bytes", raw_policy(1, 1, h[:1])[:-1]),
             ("k is 0", raw_policy(0, 3, h)), ("n is 0", raw_policy(0, 0, h[:1])), ("k is above n", raw_policy(4, 3, h)),
             ("n is 17, 16 hashes", raw_policy(2, 17, many[:16])), ("n is 17, 17 hashes", raw_policy(2, 17, many)),
             ("n is 255", raw_policy(2, 255, h)), ("hashes not ascending", raw_policy(2, 3, [h[1], h[0], h[2]])),
             ("hashes descending", raw_policy(2, 3, h[::-1])), ("one hash twice", raw_policy(2, 3, [h[0], h[1], h[1]])),
             ("one byte too short", good[:-1]), ("one byte too long", good + b"\0"),
             ("n is one less than the hashes", raw_policy(2, 2, h)),
             ("n is one more than the hashes", raw_policy(2, 4, h))]
    return [{"reason": reason, "policy": policy.hex(), "error": "PQ_MULTISIG_POLICY"} for reason, policy in cases]


def invalid_address_rows():
    phash = policy_hash(make_policy(2, [key["hash"] for key in test_keys(3)]))
    rows = []
    for net in NETWORKS:
        version = PREFIXES[net][1]
        good = address(net, phash)
        yed = prefix.search(YED_FORMS[net], 3, 32, 53)[0]
        other = NETWORKS[(NETWORKS.index(net) + 1) % 3]
        cases = [("yed-form", prefix.b58check(yed.to_bytes(3, "big") + phash)),
                 ("truncated", prefix.b58check(version.to_bytes(3, "big") + phash[:31])),
                 ("extended", prefix.b58check(version.to_bytes(3, "big") + phash + b"\0")),
                 ("bad-checksum", good[:-1] + prefix.B58[(prefix.B58.index(good[-1]) + 1) % 58]),
                 ("unknown-version", prefix.b58check((version + 1).to_bytes(3, "big") + phash)),
                 ("other-network", address(other, phash))]
        rows += [{"network": net, "reason": reason, "address": text} for reason, text in cases]
    return rows


def container_fixture(k=2, n=3, inputs=1, network="regtest", branch_id=BRANCH_PQREADY, label="a"):
    keys = sorted(test_keys(n), key=lambda key: key["hash"])                 # in policy order
    policy = make_policy(k, [key["hash"] for key in keys])
    change = output_script(policy_hash(policy))
    amounts = [100_000_000 + i for i in range(inputs)]
    tx = Tx([(prevout(label, i), b"", 0xFFFFFFFE) for i in range(inputs)],
            [(30_000_000, single_script(keys[0]["hash"])), (sum(amounts) - 30_000_000 - 50_000, change)],
            0, 500)
    return Container(network, branch_id, tx, policy, amounts), keys


def container_rows():
    """(containers, combines). Names link the two lists."""
    base, keys = container_fixture()
    one, two, three = base.add(keys[0]), base.add(keys[1]), base.add(keys[2])
    pair, everyone = combine([one, two]), combine([one, two, three])
    pair13, pair23 = combine([one, three]), combine([two, three])
    two_in, two_keys = container_fixture(inputs=2, label="b")
    two_full = two_in.add(two_keys[0]).add(two_keys[2])
    testnet, test_net_keys = container_fixture(network="test", branch_id=BRANCH_VAULT, label="c")
    testnet = testnet.add(test_net_keys[1])
    mainnet, _ = container_fixture(network="main", label="d")
    largest, large_keys = container_fixture(5, 16, label="e")
    for key in large_keys[11:]:
        largest = largest.add(key)
    every_output, _ = container_fixture(label="f")
    every_output.tx.vout = [(1000, P2PKH), (1000, P2SH), (1000, single_script(keys[1]["hash"], SCHEME_SLH)),
                            (1000, single_script(keys[1]["hash"])),
                            (100_000_000 - 4000 - 50_000, output_script(policy_hash(base.policy)))]

    def with_signature(container, index, n_in, change):
        pk, sigs = container.signers[index]
        sigs = list(sigs)
        sigs[n_in] = change(sigs[n_in])
        return Container(container.network, container.branch_id, container.tx, container.policy, container.amounts,
                         {**container.signers, index: (pk, sigs)})

    flip = lambda sig: sig[:100] + bytes([sig[100] ^ 1]) + sig[101:]
    bad_sig = with_signature(pair, 1, 0, flip)
    bad_second = with_signature(two_full, 2, 1, flip)
    bad_type = with_signature(one, 0, 0, lambda sig: sig[:-1] + b"\2")
    # Key 0 signs again with other randomness: valid, and not the same bytes.
    pk0 = keys[0]
    message = sighash(base.tx, 0, base.spent()[0][1], base.amounts[0], base.branch_id)
    again, third_time = (Container(base.network, base.branch_id, base.tx, base.policy, base.amounts,
                                   {0: (pk0["pk"], [sign_message(pk0, message, label)])})
                         for label in ("signed again", "signed a third time"))

    rows = []

    def ok(name, container):
        row = {"name": name, "network": container.network, "container": container.encode(), "error": ""}
        row["decode"] = container.summary()
        row["combine_error"] = ""
        try:
            if combine([container]).encode() != row["container"]:
                raise ValueError("combining one container changed it: " + name)
        except ContainerError as e:
            row["combine_error"] = str(e)
        try:
            final = container.finalize()
            row["finalize_error"], row["hex"], row["txid"] = "", final.serialize().hex(), final.txid()
        except ContainerError as e:
            row["finalize_error"] = str(e)
        rows.append(row)

    ok("2-of-3, no signer", base)
    ok("2-of-3, signer 1", one)
    ok("2-of-3, signer 2", two)
    ok("2-of-3, signer 3", three)
    ok("2-of-3, signer 1 signed again", again)
    ok("2-of-3, signers 1 and 2", pair)
    ok("2-of-3, signers 1 and 3", pair13)
    ok("2-of-3, signers 2 and 3", pair23)
    ok("2-of-3, all three signers", everyone)
    ok("2-of-3, two inputs, signers 1 and 3", two_full)
    ok("2-of-3, testnet, Vault branch, signer 2", testnet)
    ok("2-of-3, main", mainnet)
    ok("2-of-3, every kind of output", every_output)
    ok("5-of-16, the last five signers", largest)
    ok("2-of-3, signature of signer 2 changed", bad_sig)
    ok("2-of-3, two inputs, one signature of signer 3 changed", bad_second)
    ok("2-of-3, signer 1 with hash type 2", bad_type)

    def refused(name, text, error, network="regtest"):
        rows.append({"name": name, "network": network, "container": text, "error": error})

    body, policy, k3 = one.body(), base.policy, sorted(key["hash"] for key in test_keys(3))
    good = one.encode()
    tx_at, raw_tx = 10, base.tx.serialize()

    def with_tx(raw, signers=b"\0"):
        head = body[:tx_at] + compact_size(len(raw)) + raw
        return seal(head + compact_size(len(policy)) + policy + struct.pack("<q", base.amounts[0]) + signers)

    def with_parts(pol=policy, amounts=(base.amounts[0],), tail=b"\0"):
        head = body[:tx_at] + compact_size(len(raw_tx)) + raw_tx + compact_size(len(pol)) + pol
        return seal(head + b"".join(struct.pack("<q", a) for a in amounts) + tail)

    def changed_tx(change):
        tx = base.tx.copy()
        change(tx)
        return tx.serialize()

    record = lambda c, i: bytes([i]) + c.signers[i][0] + b"".join(c.signers[i][1])
    unsealed = lambda data: base64.b64encode(data).decode()

    refused("empty text", "", MALFORMED)
    refused("not base64", "*" + good[1:], MALFORMED)
    refused("base64 with a line break", good[:76] + "\n" + good[76:], MALFORMED)
    refused("base64 without its padding", base.encode().rstrip("=") if base.encode().endswith("=") else good[:-1],
            MALFORMED)
    refused("wrong magic", seal(b"YPMU" + body[4:]), MALFORMED)
    refused("version 0", seal(body[:4] + b"\0" + body[5:]), "pqmultisig-container-version")
    refused("version 2", seal(body[:4] + b"\2" + body[5:]), "pqmultisig-container-version")
    refused("wrong checksum", unsealed(body + sha256(body)[:-1] + bytes([sha256(body)[-1] ^ 1])), MALFORMED)
    refused("cut off", unsealed((body + sha256(body))[:-1]), MALFORMED)
    refused("a byte after the checksum", unsealed(body + sha256(body) + b"\0"), MALFORMED)
    refused("a byte after the signers", seal(body + b"\0"), MALFORMED)
    refused("network 3", seal(body[:5] + b"\3" + body[6:]), "pqmultisig-container-network")
    refused("a regtest container on main", good, "pqmultisig-container-network", "main")
    refused("a main container on testnet", mainnet.encode(), "pqmultisig-container-network", "test")
    refused("transaction length not minimal",
            seal(body[:tx_at] + b"\xfe" + struct.pack("<I", len(raw_tx)) + body[tx_at + 1:]), MALFORMED)
    refused("transaction length beyond the end", seal(body[:tx_at] + b"\xff" + b"\xff" * 7 + b"\x7f"), MALFORMED)
    refused("nothing after the branch ID", seal(body[:tx_at]), MALFORMED)
    refused("Overwinter transaction", with_tx(struct.pack("<II", 0x80000003, 0x03C48270) + raw_tx[8:-11]), SHAPE)
    refused("Yugen version group", with_tx(raw_tx[:4] + struct.pack("<I", YUGEN_GROUP) + raw_tx[8:]), SHAPE)
    refused("Sapling output", with_tx(raw_tx[:-2] + b"\1" + bytes(948) + b"\0" + bytes(64)), SHAPE)
    refused("Sapling spend", with_tx(raw_tx[:-3] + b"\1" + bytes(384) + b"\0\0" + bytes(64)), SHAPE)
    refused("Sapling value balance", with_tx(raw_tx[:-11] + struct.pack("<q", 1) + raw_tx[-3:]), SHAPE)
    refused("JoinSplit", with_tx(raw_tx[:-1] + b"\1" + bytes(1698 + 96)), SHAPE)
    refused("scriptSig not empty", with_tx(changed_tx(lambda t: t.vin[0].__setitem__(1, b"\0"))), SHAPE)
    refused("no input", seal(body[:tx_at] + compact_size(len(changed_tx(lambda t: t.vin.clear())))
                             + changed_tx(lambda t: t.vin.clear()) + compact_size(len(policy)) + policy + b"\0"), SHAPE)
    refused("transaction cut off", with_tx(raw_tx[:-1]), SHAPE)
    refused("byte after the transaction", with_tx(raw_tx + b"\0"), SHAPE)
    refused("OP_RETURN output", with_tx(changed_tx(lambda t: t.vout.__setitem__(0, (0, b"\x6a\x01\x00")))), SHAPE)
    refused("multisig output with scheme 1",
            with_tx(changed_tx(lambda t: t.vout.__setitem__(0, (1000, b"\x20" + k3[0] + b"\x51\xc3")))), SHAPE)
    refused("output value below 0", with_tx(changed_tx(lambda t: t.vout.__setitem__(0, (-1, P2PKH)))), SHAPE)
    refused("output value above the limit",
            with_tx(changed_tx(lambda t: t.vout.__setitem__(0, (MAX_MONEY + 1, P2PKH)))), SHAPE)
    refused("policy with k 0", with_parts(raw_policy(0, 3, k3)), MALFORMED)
    refused("policy with k above n", with_parts(raw_policy(4, 3, k3)), MALFORMED)
    refused("policy not ascending", with_parts(raw_policy(2, 3, k3[::-1])), MALFORMED)
    refused("policy one byte too long", with_parts(policy + b"\0"), MALFORMED)
    refused("amount below 0", with_parts(amounts=(-1,)), MALFORMED)
    refused("amount above the limit", with_parts(amounts=(MAX_MONEY + 1,)), MALFORMED)
    refused("outputs above the amounts", with_parts(amounts=(sum(v for v, _ in base.tx.vout) - 1,)), MALFORMED)
    refused("signer missing", with_parts(tail=b"\2" + record(one, 0)), MALFORMED)
    refused("17 signers", with_parts(tail=b"\x11" + record(one, 0) * 17), MALFORMED)
    refused("signer twice", with_parts(tail=b"\2" + record(one, 0) * 2), MALFORMED)
    refused("signers in descending order", with_parts(tail=b"\2" + record(two, 1) + record(one, 0)), MALFORMED)
    refused("signer index equal to n", with_parts(tail=b"\1\3" + record(three, 2)[1:]), MALFORMED)
    refused("signer key of another place", with_parts(tail=b"\1\1" + record(one, 0)[1:]), MALFORMED)
    refused("signer key not in the policy",
            with_parts(tail=b"\1\0" + test_key(5)["pk"] + one.signers[0][1][0]), MALFORMED)
    refused("signature one byte short", with_parts(tail=b"\1" + record(one, 0)[:-1]), MALFORMED)

    names = {row["name"]: row["container"] for row in rows}
    other_tx = container_fixture(label="z")[0].add(keys[1])
    other_amount = Container("regtest", BRANCH_PQREADY, base.tx, policy, [base.amounts[0] + 1]).add(keys[1])
    other_branch = Container("regtest", BRANCH_VAULT, base.tx, policy, base.amounts).add(keys[1])
    s1, s2, s3 = ("2-of-3, signer %d" % i for i in (1, 2, 3))
    names.update({"signer 1, third signature": third_time.encode(),
                  "signer 1, changed": with_signature(one, 0, 0, flip).encode(), "other coin": other_tx.encode(), "other amount": other_amount.encode(),
                  "other branch": other_branch.encode()})
    again1, third1 = "2-of-3, signer 1 signed again", "signer 1, third signature"
    combines = []
    for title, parts in [("two signers", [s1, s2]), ("two signers, other order", [s2, s1]),
                         ("three signers", [s3, s1, s2]), ("overlap", ["2-of-3, signers 1 and 2",
                                                                       "2-of-3, signers 2 and 3"]),
                         ("nobody and one", ["2-of-3, no signer", s2]), ("the same file twice", [s1, s1]),
                         ("one key, two valid signatures: the smaller is kept", [s1, again1]),
                         ("one key, two valid signatures, other order", [again1, s1]),
                         ("one key, three valid signatures", [s1, again1, third1]),
                         ("one key, three valid signatures, order 2", [again1, third1, s1]),
                         ("one key, three valid signatures, order 3", [third1, s1, again1]),
                         ("one key, three valid signatures, and signer 2", [third1, s2, again1, s1]),
                         ("one key, a valid and a changed signature", [s1, "signer 1, changed"]),
                         ("one key, a changed and a valid signature", ["signer 1, changed", s1]),
                         ("a coin differs", [s1, "other coin"]), ("an amount differs", [s1, "other amount"]),
                         ("the branch ID differs", [s1, "other branch"]),
                         ("a changed signature", [s1, "2-of-3, signature of signer 2 changed"])]:
        row = {"name": title, "network": "regtest", "containers": [names[p] for p in parts]}
        try:
            row["result"], row["error"] = combine([Container.decode(names[p], "regtest") for p in parts]).encode(), ""
        except ContainerError as e:
            row["error"] = str(e)
        combines.append(row)
    return rows, combines


def static_vectors():
    containers, combines = container_rows()
    return {
        "format": "ycash-pq-multisig-static-1",
        "comment": "Falcon multisig vectors (docs/plans/yellowback-pq-multisig-spec.md 3.9). Generated by "
                   "scripts/pq_multisig.py vectors in the workspace repository; do not edit by hand. Hashes are in "
                   "memory order. Amounts are zatoshi. Keys and signatures use fixed randomness: for tests only.",
        "constants": {"opcode": OP_CHECKPQMULTISIG, "policytag": POLICY_TAG.decode(), "scheme": SCHEME_FALCON,
                      "maxkeys": MAX_KEYS, "maxstandardk": MAX_STANDARD_K, "hashtype": SIGHASH_ALL,
                      "maxstandardscriptsig": MAX_STANDARD_SCRIPTSIG, "maxcontainer": MAX_CONTAINER,
                      "versions": {net: "%06x" % PREFIXES[net][1] for net in NETWORKS}},
        "keys": [{"seed": key["seed"].hex(), "pk": key["pk"].hex(), "hash": key["hash"].hex(),
                  "addresses": {net: key_address(net, key["hash"]) for net in NETWORKS}} for key in test_keys(16)],
        "policies": policy_rows(),
        "invalid_policies": invalid_policy_rows(),
        "invalid_addresses": invalid_address_rows(),
        "containers": containers,
        "combines": combines,
    }


def dump(data):
    return json.dumps(data, indent=1, ensure_ascii=True) + "\n"


# --- Commands -------------------------------------------------------------------------------------------------

class Checks:
    def __init__(self):
        self.count, self.errors = 0, []

    def that(self, ok, what):
        self.count += 1
        if not ok:
            self.errors.append(what)
            print("FAIL:", what)

    def done(self, what):
        print("%s: %s" % (what, "%d checks pass" % self.count if not self.errors
                          else "%d of %d checks FAIL" % (len(self.errors), self.count)))
        return 1 if self.errors else 0


def cmd_prove():
    c = Checks()
    mine = {net: prefix.interval(v.to_bytes(3, "big"), 32) for net, (_, v) in PREFIXES.items()}
    families = []                                                            # (name, (low, high, total bytes))
    for (net, coin, scheme), (text, version) in prefix.D9.items():
        families.append(("%s %s" % (net, text), prefix.interval(version.to_bytes(3, "big"), 32)))
    for net, (text, version) in BONSAI.items():
        families.append(("%s %s (planned)" % (net, text), prefix.interval(version.to_bytes(3, "big"), 32)))
    for net, rows in prefix.OTHER.items():
        # pq_addr_prefix.py may list this family itself, under its own name: that is no overlap.
        families += [("%s %s" % (net, name), prefix.interval(version, rest)) for name, version, rest in rows
                     if "multisig" not in name]
    for forms in (YED_FORMS, BONSAI_YED_FORMS):
        for net, text in forms.items():
            for version in prefix.search(text, 3, 32, 53):
                families.append(("%s %s %06X" % (net, text, version), prefix.interval(version.to_bytes(3, "big"), 32)))
    for net, (text, version) in PREFIXES.items():
        raw = version.to_bytes(3, "big")
        hits = prefix.search(text, 3, 32, 53)
        proved = prefix.proves(raw, 32, text, 53)
        ends = [prefix.b58check(raw + h) for h in (bytes(32), b"\xff" * 32)]
        print("%-7s %s  %s  proved for every hash: %s, hits: %d, lowest: %s" % (
            net, text, prefix.hexv(version), proved, len(hits), hits[0] == version))
        c.that(proved, "%s is not fixed by its version" % text)
        c.that(hits[0] == version, "%s is not the lowest version" % text)
        c.that(all(len(a) == 53 and a.startswith(text) for a in ends), "%s at the ends of its interval" % text)
        low, high, size = mine[net]
        others = families + [("%s %s" % (n, PREFIXES[n][0]), i) for n, i in mine.items() if n != net]
        for name, (olow, ohigh, osize) in others:
            c.that(size != osize or high <= olow or ohigh <= low, "%s overlaps %s" % (text, name))
    print("compared with %d families and versions, the planned sqb and every ybb and ybk form included" % len(families))
    return c.done("prove")


def scriptsig_size(k, n):
    """Length of the scriptSig as built, not as computed by a formula."""
    policy = raw_policy(k, n, [bytes(32)] * n)
    return len(script_sig([(bytes(SIG_BYTES), bytes(PK_BYTES))] * k, policy))


def cmd_sizes():
    c = Checks()
    print("scriptSig bytes; * is above the relay limit of %d, - is impossible" % MAX_STANDARD_SCRIPTSIG)
    print("  n" + "".join("%9s" % ("k=%d" % k) for k in range(1, 8)))
    for n in range(1, MAX_KEYS + 1):
        line = "%3d" % n
        for k in range(1, 8):
            size = scriptsig_size(k, n) if k <= n else 0
            line += "%9s" % ("" if k > n else "-" if size > MAX_SCRIPT
                             else "%d%s" % (size, "*" if size > MAX_STANDARD_SCRIPTSIG else ""))
            prefix_bytes = 1 if n <= 2 else 2 if n <= 7 else 3
            c.that(k > n or size == 1575 * k + 2 + 32 * n + prefix_bytes, "the formula of spec 3.4 at %d-of-%d" % (k, n))
        print(line)
    c.that(scriptsig_size(5, 16) == 8392 and scriptsig_size(6, 16) == 9967, "8,392 and 9,967")
    c.that(scriptsig_size(7, 7) == 11253, "k = 7 needs at least 11,253")
    print("\nset      input  transaction (1 input, 2 PQ outputs)  fee at 5,000 zat/kB  most inputs")
    for k, n, want in ((2, 3, (3293, 3410, 17050, 100)), (3, 5, (4932, 5049, 25245, 66)),
                       (5, 9, (8211, 8328, 41640, 40)), (5, 16, (8435, 8552, 42760, 40))):
        sig = script_sig([(bytes(SIG_BYTES), bytes(PK_BYTES))] * k, raw_policy(k, n, [bytes(32)] * n))
        whole = len(Tx([(bytes(36), sig, 0)], [(0, bytes(35))] * 2).serialize())
        row = (len(sig) + 43, whole, whole * 5000 // 1000, min(4000 // (20 * k), 100))
        print("%-7s %6d %37d %20d %12d" % ("%d-of-%d" % (k, n), *row))
        c.that(row == want, "the table of spec 3.4 at %d-of-%d" % (k, n))
    print("\ncontainer bytes, 2 outputs      k signers   all n signers   (bound: %d)" % MAX_CONTAINER)

    def container_size(k, n, inputs, signers):
        tx = Tx([(bytes(36), b"", 0)] * inputs, [(0, bytes(35))] * 2)
        return len(Container("regtest", 0, tx, raw_policy(k, n, [bytes(32)] * n), [0] * inputs,
                             {i: (bytes(PK_BYTES), [bytes(SIG_BYTES)] * inputs) for i in range(signers)}).body()) + 32

    everyone = []
    for k, n, inputs in [(2, 3, 1)] + [(k, 16, min(4000 // (20 * k), 100)) for k in range(1, 7)]:
        row = container_size(k, n, inputs, k), container_size(k, n, inputs, n)
        everyone.append(row)
        print("%-7s %3d inputs %23d %15d" % ("%d-of-%d" % (k, n), inputs, *row))
    c.that(everyone[0][0] == 3439 and max(r[0] for r in everyone) == 140776, "container sizes with k signers")
    c.that(max(r[1] for r in everyone) == 1087148 < MAX_CONTAINER, "the largest container fits the bound")
    dust = 3 * ((44 + scriptsig_size(5, 16) + 43) * 100 // 1000)
    print("dust at 100 zat/kB: %d zat" % dust)
    c.that(dust == 2541, "dust")
    return c.done("sizes")


def sized_container(size):
    """A readable container of exactly `size` bytes: 99 inputs, 15 or 16 signer records, filled up with outputs."""
    keys = sorted(test_keys(16), key=lambda key: key["hash"])
    policy = make_policy(1, [key["hash"] for key in keys])
    inputs = 99                                                          # odd, so 15 and 16 records differ in parity
    tx = Tx([(prevout("size", i), b"", 0) for i in range(inputs)], [(0, P2PKH)] * 2000)   # over 65,535 bytes from the start
    for count in (15, 16):
        c = Container("regtest", BRANCH_PQREADY, tx, policy, [1000] * inputs,
                      {i: (keys[i]["pk"], [bytes(SIG_BYTES)] * inputs) for i in range(count)})
        room = size - 32 - len(c.body())
        if room >= 0 and room % 2 == 0:
            # 34 bytes for a P2PKH output, 32 for a P2SH one
            small = next(s for s in range(17) if (room - 32 * s) % 34 == 0)
            tx.vout += [(0, P2SH)] * small + [(0, P2PKH)] * ((room - 32 * small) // 34)
            return c.encode()
    raise ValueError("no container of this size")


def check_bound(c):
    """The container bound of spec 4.4. These are too large for the vector file."""
    c.that(4 * -(-MAX_CONTAINER // 3) == MAX_CONTAINER_TEXT, "the bound in characters")
    exact, above = sized_container(MAX_CONTAINER), sized_container(MAX_CONTAINER + 1)
    c.that(len(base64.b64decode(exact)) == MAX_CONTAINER and len(base64.b64decode(above)) == MAX_CONTAINER + 1
           and len(exact) == len(above) == MAX_CONTAINER_TEXT, "the sizes of the two containers")
    for text, want in ((exact, ""), (above, MALFORMED), (exact + "AAAA", MALFORMED)):
        try:
            Container.decode(text, "regtest")
            got = ""
        except ContainerError as e:
            got = str(e)
        c.that(got == want, "a container of %d characters: %s" % (len(text), got or "read"))
    # The refused one has no other fault: without the bound it is read.
    saved = globals()["MAX_CONTAINER"]
    try:
        globals()["MAX_CONTAINER"] = saved + 1
        c.that(Container.decode(above, "regtest").encode() == above, "the larger container has another fault")
    finally:
        globals()["MAX_CONTAINER"] = saved


WORKED = {  # spec 3.8
    1: ("500a9f39ab50ad5677b514c302bfbeda3e0243efcd0f5bf2a579a1cf2ff4abfb",
        "rqk2j3U1KEg5HGXCUtpjrWH9yvw9ztGbVdfisJ395ecTE4dcWRiW6"),
    2: ("d123af0380a8583003619588ebfcfb19201a8ad2b611df3bfaae29ccb8e7ecaa",
        "rqk3hu6h6ZYezJauVy2Qg9GE218oU3hnt7RCjaU8G4toYWbis8r8A"),
    3: ("fec4c25d311bc79c0cdf5ed9d80b3656e685b1e812eb1d96b32dfa72c924c931",
        "rqk43zdpbUGj5B8UGQ2HDQrGMDfKUsC7sTVsePWgdrMTcNEkMomsr")}
WORKED_2_OF_3 = {"main": "sqk3hf4p9rhj63GKpZmJnCX3Xpgx7NPsYK7pKBf5pNLzh2ikthyy1",
                 "test": "tqk3hR2wD9roBmwk9AWCtFms3eF6kh5xCWpRtnr3NfoBqYqgpiZJE"}


def cmd_check(path):
    c = Checks()
    fresh = dump(static_vectors())
    with open(path, encoding="utf-8", newline="") as f:
        text = f.read()
    c.that(text == fresh, "%s is not what `vectors` prints" % path)
    print("%s: SHA-256 %s" % (os.path.basename(path), sha256(text.encode()).hex()))
    data = json.loads(text)

    three = {row["k"]: row for row in data["policies"] if row["n"] == 3}
    for k, (phash, text_address) in WORKED.items():
        c.that((three[k]["policyhash"], three[k]["addresses"]["regtest"]) == (phash, text_address),
               "worked example of spec 3.8, %d-of-3" % k)
    for net, text_address in WORKED_2_OF_3.items():
        c.that(three[2]["addresses"][net] == text_address, "worked example of spec 3.8 on %s" % net)
    # Everything below reads the file's rows, not the objects that made it.
    for row in data["policies"]:
        policy, phash = bytes.fromhex(row["policy"]), bytes.fromhex(row["policyhash"])
        hashes = [bytes.fromhex(h) for h in row["keyhashes"]]
        c.that(parse_policy(policy) == (row["k"], row["n"], sorted(hashes)), "policy " + row["name"])
        c.that(make_policy(row["k"], hashes[::-1]) == policy, "another key order gives another policy: " + row["name"])
        c.that(policy_hash(policy) == phash and output_script(phash).hex() == row["script"], "output " + row["name"])
        for net in NETWORKS:
            c.that(decode_address(net, row["addresses"][net]) == phash, "address %s %s" % (net, row["name"]))
        if "record" in row:
            record = row["record"]
            back = make_policy(record["k"], [decode_key_address("main", a) for a in record["keys"]])
            c.that(back == policy and address("main", policy_hash(back)) == record["address"], "record " + row["name"])
    for row in data["invalid_policies"]:
        policy = bytes.fromhex(row["policy"])
        c.that(parse_policy(policy) is None, "a policy with this fault is read: " + row["reason"])
        if len(policy) <= MAX_ELEMENT:                                       # longer ones cannot be pushed
            spent = [(1000, output_script(policy_hash(policy)))]
            verdict = evaluate(Tx([(bytes(36), push_long(policy), 0)], [(0, P2PKH)]), 0, spent, BLOCK_FLAGS)
            c.that(verdict == row["error"], "%s: %s" % (row["reason"], verdict))
    for row in data["invalid_addresses"]:
        c.that(decode_address(row["network"], row["address"]) is None, "address %(network)s %(reason)s is read" % row)
    c.that(any(row["address"].startswith("ybk") for row in data["invalid_addresses"]), "no ybk string in the file")
    for row in data["containers"]:
        try:
            container, error = Container.decode(row["container"], row["network"]), ""
        except ContainerError as e:
            container, error = None, str(e)
        c.that(error == row["error"], "container %s: %s" % (row["name"], error))
        if container is None:
            continue
        c.that(container.encode() == row["container"] and container.summary() == row["decode"],
               "container " + row["name"])
        if not row["finalize_error"]:
            tx = Tx.parse(bytes.fromhex(row["hex"]))
            for i in range(len(tx.vin)):
                c.that(evaluate(tx, i, container.spent(), RELAY_FLAGS, container.branch_id) == "OK"
                       and standard_input(tx.vin[i][1]), "finalized transaction of %s, input %d" % (row["name"], i))
    check_bound(c)
    for row in data["combines"]:
        try:
            result, error = combine([Container.decode(x, row["network"]) for x in row["containers"]]).encode(), ""
        except ContainerError as e:
            result, error = None, str(e)
        c.that((error, result) == (row["error"], row.get("result")), "combine: %s: %s" % (row["name"], error))
        other = [Container.decode(x, row["network"]) for x in row["containers"][::-1]]
        try:
            result, error = combine(other).encode(), ""
        except ContainerError as e:
            result, error = None, str(e)
        c.that((error, result) == (row["error"], row.get("result")), "combine in reverse order: " + row["name"])
    return c.done("check")


def spend_cases():
    """(name, tx, input, spent, flags, branch ID, expected): every row that spec 3.9 requires."""
    out = (90_000_000, P2PKH)
    value = 100_000_000

    def fixture(policy, inputs=1):
        spent = [(value + i, output_script(policy_hash(policy))) for i in range(inputs)]
        return Tx([(prevout("spend", i), b"", 0xFFFFFFFE) for i in range(inputs)], [out], 0, 500), spent

    def case(name, tx, spent, sig, expected, flags=BLOCK_FLAGS, n_in=0, branch=BRANCH_PQREADY):
        tx = tx.copy()
        tx.vin[n_in][1] = sig
        return name, tx, n_in, spent, flags, branch, expected

    def ordered(n):
        return sorted(test_keys(n), key=lambda key: key["hash"])

    for k, n, picks in ((1, 1, [(0,)]), (1, 2, [(0,), (1,)]), (2, 2, [(0, 1)]), (2, 3, [(0, 1), (0, 2), (1, 2)]),
                        (3, 5, [(0, 2, 4)]), (5, 16, [(0, 3, 7, 11, 15)]), (6, 16, [(0, 1, 2, 3, 4, 15)])):
        keys = ordered(n)
        policy = make_policy(k, [key["hash"] for key in keys])
        tx, spent = fixture(policy)
        for pick in picks:
            sig = sign(tx, 0, spent, [keys[i] for i in pick], policy)
            yield case("%d-of-%d, signers %s" % (k, n, " ".join(str(i + 1) for i in pick)), tx, spent, sig, "OK",
                       RELAY_FLAGS)

    keys = ordered(3)
    hashes = [key["hash"] for key in keys]
    policy = make_policy(2, hashes)
    tx, spent = fixture(policy)
    message = sighash(tx, 0, spent[0][1], value, BRANCH_PQREADY)
    part = [(sign_message(key, message, "spend"), key["pk"]) for key in keys]
    good = script_sig(part[:2], policy)

    yield case("one signer too few", tx, spent, script_sig(part[:1], policy), "INVALID_STACK_OPERATION")
    yield case("empty scriptSig", tx, spent, b"", "INVALID_STACK_OPERATION")
    yield case("policy only", tx, spent, push(policy), "INVALID_STACK_OPERATION")
    yield case("one signer twice", tx, spent, script_sig([part[0]] * 2, policy), "PQ_MULTISIG_KEY")
    yield case("signers in the wrong order", tx, spent, script_sig(part[1::-1], policy), "PQ_MULTISIG_KEY")
    stranger = test_key(5)
    other = (sign_message(stranger, message, "spend"), stranger["pk"])
    yield case("a key outside the policy", tx, spent, script_sig([part[0], other], policy), "PQ_MULTISIG_KEY")
    yield case("a key outside the policy, first", tx, spent, script_sig([other, part[2]], policy), "PQ_MULTISIG_KEY")
    changed = policy[:-1] + bytes([policy[-1] ^ 1])
    yield case("a changed byte in a policy hash", tx, spent, script_sig(part[:2], changed), "PQ_MULTISIG_HASH")
    yield case("k changed from 2 to 1", tx, spent, script_sig(part[:1], raw_policy(1, 3, hashes)), "PQ_MULTISIG_HASH")

    many = sorted(sha256(b"ycash-pq-multisig-static-1 hash %d" % i) for i in range(17))
    for name, bad, expected in (
            ("k is 0", raw_policy(0, 3, hashes), "PQ_MULTISIG_POLICY"),
            ("k is above n", raw_policy(4, 3, hashes), "PQ_MULTISIG_POLICY"),
            ("n is 17, 16 hashes", raw_policy(2, 17, many[:16]), "PQ_MULTISIG_POLICY"),
            ("n is 17, 17 hashes", raw_policy(2, 17, many), "PUSH_SIZE"),
            ("unsorted hashes", raw_policy(2, 3, [hashes[1], hashes[0], hashes[2]]), "PQ_MULTISIG_POLICY"),
            ("duplicate hashes", raw_policy(2, 3, [hashes[0], hashes[1], hashes[1]]), "PQ_MULTISIG_POLICY"),
            ("policy one byte too long", policy + b"\0", "PQ_MULTISIG_POLICY"),
            ("policy one byte too short", policy[:-1], "PQ_MULTISIG_POLICY")):
        # The output commits to the bad policy, so that only the policy check can refuse it.
        bad_spent = [(value, output_script(policy_hash(bad)))]
        yield case(name, tx, bad_spent, sign(tx, 0, bad_spent, keys[:2], bad), expected)

    items = [chunk for sig, pk in part[:2] for chunk in (sig[:520], sig[520:], pk[:520], pk[520:])]
    for i, name in enumerate(("sig a", "sig b", "pk a", "pk b")):
        for signer in (0, 1):
            for what, change in (("short", lambda b: b[1:]), ("long", lambda b: b"\1" + b)):
                if what == "long" and len(items[i]) == MAX_ELEMENT:
                    continue
                wrong = list(items)
                wrong[4 * signer + i] = change(wrong[4 * signer + i])
                yield case("%s of signer %d one byte too %s" % (name, signer + 1, what), tx, spent,
                           b"".join(push(x) for x in wrong) + push(policy), "PQ_CHUNK")
    shifted = list(items)                                # right total length, wrong split
    shifted[0], shifted[1] = (items[0] + items[1])[:519], (items[0] + items[1])[519:]
    yield case("signature split at 519", tx, spent, b"".join(push(x) for x in shifted) + push(policy), "PQ_CHUNK")

    for hash_type in (0x02, 0x03, 0x81, 0x00, 0x11):
        typed = sighash(tx, 0, spent[0][1], value, BRANCH_PQREADY, hash_type)
        both = [part[0], (sign_message(keys[1], typed, "spend", hash_type), keys[1]["pk"])]
        yield case("hash type 0x%02x" % hash_type, tx, spent, script_sig(both, policy), "SIG_HASHTYPE")

    flipped = part[0][0][:100] + bytes([part[0][0][100] ^ 1]) + part[0][0][101:]
    yield case("first signature changed", tx, spent, script_sig([(flipped, part[0][1]), part[1]], policy),
               "PQ_MULTISIG_SIG")
    two_tx, two_spent = fixture(policy, 2)
    for_first = sign(two_tx, 0, two_spent, keys[:2], policy)
    yield case("two inputs, input 1", two_tx, two_spent, for_first, "OK")
    yield case("signatures for another input", two_tx, two_spent, for_first, "PQ_MULTISIG_SIG", n_in=1)
    yield case("another amount", tx, [(value + 1, spent[0][1])], good, "PQ_MULTISIG_SIG")
    moved = tx.copy()
    moved.vout[0] = (out[0], P2SH)
    yield case("another output", moved, spent, good, "PQ_MULTISIG_SIG")
    moved = tx.copy()
    moved.vin[0][2] = 0
    yield case("another sequence", moved, spent, good, "PQ_MULTISIG_SIG")
    moved = tx.copy()
    moved.expiry += 1
    yield case("another expiry height", moved, spent, good, "PQ_MULTISIG_SIG")
    yield case("another branch ID", tx, spent, good, "PQ_MULTISIG_SIG", branch=BRANCH_VAULT)

    single = [(value, single_script(hashes[0]))]
    single_message = sighash(tx, 0, single[0][1], value, BRANCH_PQREADY)
    single_sig = sign_message(keys[0], single_message, "spend")
    one_policy = make_policy(1, hashes[:1])
    one_spent = [(value, output_script(policy_hash(one_policy)))]
    yield case("a single-key signature reused", tx, one_spent, script_sig([(single_sig, keys[0]["pk"])], one_policy),
               "PQ_MULTISIG_SIG")

    def single_input(sig, pk):
        return b"".join(push(x) for x in (sig[:520], sig[520:], b"\2", pk[:520], pk[520:], b"\2"))

    yield case("the single-key spend itself", tx, single, single_input(single_sig, keys[0]["pk"]), "OK", RELAY_FLAGS)
    one_sig = sign_message(keys[0], sighash(tx, 0, one_spent[0][1], value, BRANCH_PQREADY), "spend")
    yield case("a multisig signature on the single-key coin", tx, single, single_input(one_sig, keys[0]["pk"]),
               "EVAL_FALSE")

    out_script = spent[0][1]
    for scheme in (1, 3):
        yield case("scheme %d" % scheme, tx, [(value, out_script[:33] + bytes([0x50 + scheme]) + out_script[34:])], good,
                   "PQ_SCHEME")
    yield case("scheme as two bytes", tx, [(value, out_script[:33] + b"\x02\x02\x00" + out_script[34:])], good,
               "PQ_SCHEME")
    yield case("policy hash of 31 bytes", tx, [(value, b"\x1f" + out_script[2:])], good, "PQ_SIZE")
    yield case("Falcon off", tx, spent, good, "PQ_SCHEME", ("P2SH", "CHECKLOCKTIMEVERIFY", "PQ"))
    yield case("post-quantum rules off", tx, spent, good, "BAD_OPCODE", ("P2SH", "CHECKLOCKTIMEVERIFY"))
    yield case("post-quantum rules off, Falcon on", tx, spent, good, "BAD_OPCODE", ("P2SH", "PQ_FALCON"))

    # Scripts of other shapes: consensus evaluates them, relay does not know them.
    def bare(script, count):
        """A valid spend of `count` signer groups for a script that has the opcode more than once."""
        m = sighash(tx, 0, script, value, BRANCH_PQREADY)
        group = script_sig([(sign_message(key, m, "spend"), key["pk"]) for key in keys[:2]], policy)
        return [(value, script)], group * count

    twice = out_script + b"\x69" + out_script
    s, sig = bare(twice, 2)
    yield case("0xc3 twice", tx, s, sig, "PQ_COUNT")
    mixed = out_script + b"\x69" + single[0][1]
    s, sig = bare(mixed, 1)
    m = sighash(tx, 0, mixed, value, BRANCH_PQREADY)
    alone = single_input(sign_message(keys[0], m, "spend"), keys[0]["pk"])
    yield case("0xc3 and then 0xc2", tx, s, alone + sig, "PQ_COUNT")
    mixed = single[0][1] + b"\x69" + out_script
    s, sig = bare(mixed, 1)
    m = sighash(tx, 0, mixed, value, BRANCH_PQREADY)
    alone = single_input(sign_message(keys[0], m, "spend"), keys[0]["pk"])
    yield case("0xc2 and then 0xc3", tx, s, sig + alone, "PQ_COUNT")
    skipped = b"\x00\x63\xc3\x68\x51"                                        # 0 IF 0xc3 ENDIF 1
    yield case("0xc3 not executed", tx, [(value, skipped)], b"", "OK")
    yield case("0xc3 not executed, post-quantum rules off", tx, [(value, skipped)], b"", "OK", ("P2SH",))

    yield case("extra push below, block", tx, spent, b"\x51" + good, "OK")
    yield case("extra push below, relay", tx, spent, b"\x51" + good, "CLEANSTACK", RELAY_FLAGS)
    # Two faults: the earlier step names the error.
    yield case("bad policy and bad hash", tx, spent, script_sig(part[:2], raw_policy(0, 3, hashes)),
               "PQ_MULTISIG_POLICY")
    yield case("bad hash type and unknown key", tx, spent,
               script_sig([(other[0][:-1] + b"\2", other[1]), part[2]], policy), "SIG_HASHTYPE")


def cmd_selftest():
    c = Checks()
    accepted = rejected = 0
    for name, tx, n_in, spent, flags, branch, expected in spend_cases():
        checker = Checker(tx, n_in, spent[n_in][0], branch)
        got = evaluate(Tx.parse(tx.serialize()), n_in, spent, flags, branch, checker)
        accepted, rejected = accepted + (expected == "OK"), rejected + (expected != "OK")
        print("  %-52s %-26s verifications %d" % (name, got, checker.verifications))
        c.that(got == expected, "%s: %s, not %s" % (name, got, expected))
        if name == "first signature changed":
            c.that(checker.verifications == 1, "a bad first signature must stop at one verification")
        if got in ("PQ_MULTISIG_POLICY", "PQ_MULTISIG_HASH", "PQ_CHUNK", "SIG_HASHTYPE"):
            c.that(checker.verifications == 0, "%s: a verification before the checks were done" % name)
        relayed = standard_input(tx.vin[n_in][1])
        if name.startswith("6-of-16") or name.startswith("extra push"):
            c.that(not relayed, "%s must not be relayed" % name)
        elif expected == "OK" and "-of-" in name:
            c.that(relayed, "%s must be relayed" % name)
    print("%d accepted, %d rejected" % (accepted, rejected))
    return c.done("selftest")


def cmd_evaluate(path):
    """Replay pq_multisig_spends.json (spec 3.9)."""
    c = Checks()
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    c.that(data.get("format") == "ycash-pq-multisig-spends-1", "format")
    rows = data.get("spends") or []
    c.that(bool(rows), "no rows under \"spends\"")
    for row in rows:
        tx, n_in = Tx.parse(bytes.fromhex(row["tx"])), row["nIn"]
        sig, script = bytes.fromhex(row["scriptSig"]), bytes.fromhex(row["scriptPubKey"])
        c.that(tx.vin[n_in][1] in (b"", sig), row["name"] + ": tx and scriptSig disagree")
        tx.vin[n_in][1] = sig
        spent = [(0, b"")] * len(tx.vin)
        spent[n_in] = (row["amount"], script)
        branch = int(row["branchId"], 16)
        got = evaluate(tx, n_in, spent, row["flags"], branch)
        c.that(got == row["result"], "%s: the model says %s, the file %s" % (row["name"], got, row["result"]))
        if "sighash" in row:
            c.that(sighash(tx, n_in, script, row["amount"], branch).hex() == row["sighash"], row["name"] + ": sighash")
    return c.done("evaluate")


def main():
    global _ycash6_dir
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("command", choices=("prove", "sizes", "vectors", "check", "selftest", "evaluate"))
    p.add_argument("file", nargs="?", help="evaluate: the spends file; check: another copy of the static file")
    p.add_argument("--ycash6", default=os.environ.get("YCASH6_DIR"), help="a ycash6 source tree")
    p.add_argument("--write", action="store_true", help="vectors: write the file instead of printing it")
    a = p.parse_args()
    _ycash6_dir = a.ycash6
    if a.command == "prove":
        return cmd_prove()
    if a.command == "sizes":
        return cmd_sizes()
    if a.command == "check":
        return cmd_check(a.file or STATIC_FILE)
    if a.command == "selftest":
        return cmd_selftest()
    if a.command == "evaluate":
        if not a.file:
            p.error("evaluate needs a file")
        return cmd_evaluate(a.file)
    text = dump(static_vectors())
    if a.write:
        os.makedirs(os.path.dirname(STATIC_FILE), exist_ok=True)
        with open(STATIC_FILE, "w", encoding="utf-8", newline="") as f:
            f.write(text)
        print("wrote %s, SHA-256 %s" % (os.path.relpath(STATIC_FILE), sha256(text.encode()).hex()))
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
