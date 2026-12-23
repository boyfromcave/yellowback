# Falcon multisig: specification

A Falcon multisig address is an ordinary Ycash address whose coins move only when `k` of `n` people sign. Every
signature is FN-DSA-512 (Falcon, scheme `0x02`). It covers plain YEC only.

**Status: normative.** Sections 3 and 4.4 are the contract for ycash6, ycash-dd, kogany and its common fork, YecWallet
and YEW. `scripts/pq_multisig.py` is the reference model, written from this text and not from a node. Where the model and
this text differ, one of them is wrong: stop and settle it here. The plan that led here is `docs/plans/beta7/sections/falcon-multisig.md`.

Paths without a repository name are ycash6, at `origin/upgrade/pqready` `70063b524`. "Computed" means arithmetic from the
cited constants, which `scripts/pq_multisig.py sizes` repeats on built scripts. "Measured" means a number from a committed measurement.

## 1. Activation

It is part of PQREADY (branch ID `0x50515231`) and has no script flag and no height of its own. It works wherever
PQREADY and Falcon are both active: from height 510,400 on the fast testnet, and by the regtest options. **No mainnet
height is set.** Blocks accept it from there. Relay, templates and wallets wait for the first-use height (3.6).

## 2. Mechanism

One new opcode, `OP_CHECKPQMULTISIG`, in a fixed 35-byte output.

**Four-part check** (AGENTS.md rule 4). DigiByte does k-of-n in `ref/digibyte/src/script/interpreter.cpp:1252` with
Tapscript's `OP_CHECKSIGADD`. The Ycash equivalent is `OP_CHECKPQSIG`, which lacks Tapscript, a revealed-script
commitment and more than one check per script. So the adaptation is one opcode that checks a whole k-of-n against a
32-byte commitment.

**Why not a cheaper rung.** A template cannot do it: one script may execute `OP_CHECKPQSIG` once, P2SH commits to 20
bytes only (3.2), and a P2SH wrapper costs 20 sigops against a limit of 15 (`src/policy/policy.cpp:360-363`). Raising the
one-check cap would change every script and still need a second rule for a short address.

**Given up:** nested policies, time-locked recovery paths, time-locked multisig payments (4.4), mixing Falcon with other schemes, `k` above 5 in wallets.

## 3. Contract

Everything in this section is frozen. A change needs a change here first, then on every node line and in every wallet.

### 3.1 Constants

| Name | Value |
|---|---|
| `OP_CHECKPQMULTISIG` | `0xc3` |
| Policy tag | ASCII `YcashPQMultisig1`, 16 bytes |
| `MAX_PQ_MULTISIG_KEYS` | 16 |
| `MAX_STANDARD_PQ_MULTISIG_K` | 5 (wallets and policy; consensus has no separate cap on `k`) |
| Allowed scheme | `0x02` only |
| Allowed hashtype | `0x01` (`SIGHASH_ALL`) only |
| Policy sigops | `20 × k` for the output of a well-formed spend, `20 × 16 = 320` for `0xc3` anywhere else (3.6) |
| Script type name in RPC | `pqmultisig` |
| Script flag | None new. Needs `SCRIPT_VERIFY_PQ` (bit 13) and `SCRIPT_VERIFY_PQ_FALCON` (bit 12) |

### 3.2 Policy and output

```
policy     = k:1 ‖ n:1 ‖ keyHash_1:32 ‖ … ‖ keyHash_n:32          2 + 32n bytes, at most 514
keyHash_i  = SHA256(0x02 ‖ publicKey_i)                            today's pq::KeyHash
policyHash = SHA256("YcashPQMultisig1" ‖ 0x02 ‖ policy)
output     = 20 <policyHash:32> 52 c3                              35 bytes
```

- `1 <= k <= n <= 16`. Wallets create and import only `n >= 2` and `k <= 5` (4.3); every reader and consensus accept all of it. Key hashes are in **strictly ascending** order, compared as unsigned bytes. So a key set has
  exactly one address, whatever order people supply the keys in, and duplicate keys are impossible.
- `k` and `n` are inside the hash, so nobody can change them later.
- `n` stops at 16 because the policy must fit one 520-byte element: `(520 - 2) / 32 = 16.19`.

**Unused keys are given as hashes.** Only the `k` signers show their 897-byte keys. Showing all 16 keys of a
5-of-16 would cost `5 × 672 + 16 × 903 = 17,808` bytes, above every limit. The signers' own hashes are also in the
policy, although they could be derived. That costs at most `5 × 32 = 160` bytes and changes no limit in section
3.4, so the simpler form is used.

**Why 32 bytes and not P2SH's 20.** In a multisig, the last person to hand over a key can try many keys. They look
for two policies with the same hash: the honest one, and one they control alone. That is a collision search. On a
160-bit hash it takes about 2^80 steps with ordinary computers, and about 2^53 quantum queries by the
Brassard–Høyer–Tapp method, which also needs very large memory. Finding a second policy for an existing address
takes about 2^80 quantum steps (Grover). With 256 bits the figures are about 2^128, 2^85 and 2^128. BIP 141 uses 32 bytes
for P2WSH, and ZIP 273 uses 32 bytes and bans 160-bit hash opcodes.

### 3.3 Spend and evaluation

```
scriptSig =  for each signer j = 1..k, in ascending key order:
                 <sig_j bytes 0..520> <sig_j bytes 520..667> <pk_j bytes 0..520> <pk_j bytes 520..897>
             <policy>
```

`sig_j` is the 666-byte Falcon signature followed by `0x01`. There are exactly `4k + 1` pushes. No chunk counts are
pushed, because the scheme fixes them. The stack before the opcode is
`sig_1a sig_1b pk_1a pk_1b … pk_ka pk_kb policy policyHash 0x02`.

Evaluate in this order. Every failure is a script **error**; the opcode never pushes false.

| # | Check | Error |
|---|---|---|
| 0 | `SCRIPT_VERIFY_PQ` is set | `SCRIPT_ERR_BAD_OPCODE` |
| 1 | `++nPQSigCount <= 1`, the **same counter** as `OP_CHECKPQSIG` | `SCRIPT_ERR_PQ_COUNT` |
| 2 | At least 3 stack items | `SCRIPT_ERR_INVALID_STACK_OPERATION` |
| 3 | The scheme is the one byte `0x02`, and `SCRIPT_VERIFY_PQ_FALCON` is set | `SCRIPT_ERR_PQ_SCHEME` |
| 4 | `policyHash` is 32 bytes | `SCRIPT_ERR_PQ_SIZE` |
| 5 | Policy: at least 34 bytes, `1 <= n <= 16`, `1 <= k <= n`, length `2 + 32n`, hashes strictly ascending | `SCRIPT_ERR_PQ_MULTISIG_POLICY` |
| 6 | The policy hashes to `policyHash` | `SCRIPT_ERR_PQ_MULTISIG_HASH` |
| 7 | At least `3 + 4k` stack items | `SCRIPT_ERR_INVALID_STACK_OPERATION` |
| 8 | Every chunk has its exact size: 520, 147, 520, 377 | `SCRIPT_ERR_PQ_CHUNK` |
| 9 | The last byte of every signature is `0x01` | `SCRIPT_ERR_SIG_HASHTYPE` |
| 10 | For `j = 1..k`: `KeyHash(pk_j)` is in the policy, after the position of signer `j - 1`; then `sig_j` verifies | `SCRIPT_ERR_PQ_MULTISIG_KEY`, then `SCRIPT_ERR_PQ_MULTISIG_SIG` |
| 11 | Pop `3 + 4k` items, push `0x01` | |

Step 10 hashes and verifies one signer at a time and stops at the first failure. Step 9 is consensus, not policy:
it also keeps out the shared-signature marker `0x11`.

New errors go after `SCRIPT_ERR_PQ_SHARED`, before `SCRIPT_ERR_ERROR_COUNT` (`src/script/script_error.h:67`), with these
texts:
- `PQ_MULTISIG_POLICY`: `OP_CHECKPQMULTISIG policy malformed`
- `PQ_MULTISIG_HASH`: `OP_CHECKPQMULTISIG policy does not match the output`
- `PQ_MULTISIG_KEY`: `OP_CHECKPQMULTISIG key not in the policy or out of order`
- `PQ_MULTISIG_SIG`: `OP_CHECKPQMULTISIG signature invalid`

**Signed message.** Each signature signs today's per-input ZIP-243 hash with `SIGHASH_ALL`, through the existing
`CheckPQSig` (`src/script/interpreter.h:209`). The scriptCode is the script being evaluated, which for a normal
spend is the 35-byte output. So a multisig signature can never unlock a single-key coin of the same key, or the
reverse. Transactions are v4 only (spec R-A3).

**Why this only allows more.** Today `0xc3` hits `default: SCRIPT_ERR_BAD_OPCODE` when executed. No valid block can
hold a spend that executed it, so the rule cannot invalidate history. An unexecuted `0xc3` behaves as before.

### 3.4 Sizes (computed)

- One signer: signature `(3 + 520) + (2 + 147) = 672`, key `(3 + 520) + (3 + 377) = 903`, together **1,575** bytes.
- scriptSig = `1,575k + (2 + 32n) + o`, where `o` is the push prefix: 1 for `n <= 2`, 2 for `n = 3..7`, 3 for `n >= 8`.
- Whole input = scriptSig + 43 (outpoint 36, sequence 4, length 3).

scriptSig bytes for each `k` (columns) and `n` (rows). **Bold** is over the 9,000-byte relay limit.

| n | 1 | 2 | 3 | 4 | 5 | 6 (not relayed) |
|---|---|---|---|---|---|---|
| 1 | 1,610 | | | | | |
| 2 | 1,642 | 3,217 | | | | |
| 3 | 1,675 | 3,250 | 4,825 | | | |
| 4 | 1,707 | 3,282 | 4,857 | 6,432 | | |
| 5 | 1,739 | 3,314 | 4,889 | 6,464 | 8,039 | |
| 6 | 1,771 | 3,346 | 4,921 | 6,496 | 8,071 | **9,646** |
| 7 | 1,803 | 3,378 | 4,953 | 6,528 | 8,103 | **9,678** |
| 8 | 1,836 | 3,411 | 4,986 | 6,561 | 8,136 | **9,711** |
| 9 | 1,868 | 3,443 | 5,018 | 6,593 | 8,168 | **9,743** |
| 10 | 1,900 | 3,475 | 5,050 | 6,625 | 8,200 | **9,775** |
| 11 | 1,932 | 3,507 | 5,082 | 6,657 | 8,232 | **9,807** |
| 12 | 1,964 | 3,539 | 5,114 | 6,689 | 8,264 | **9,839** |
| 13 | 1,996 | 3,571 | 5,146 | 6,721 | 8,296 | **9,871** |
| 14 | 2,028 | 3,603 | 5,178 | 6,753 | 8,328 | **9,903** |
| 15 | 2,060 | 3,635 | 5,210 | 6,785 | 8,360 | **9,935** |
| 16 | 2,092 | 3,667 | 5,242 | 6,817 | 8,392 | **9,967** |

`k = 7` needs at least 11,253 bytes and is impossible in a scriptSig. Packing everything into one byte stream does
not rescue `k = 6` for relay: the keys and signatures alone are `6 × 1,564 = 9,384` bytes.

| Set | Input | Transaction, 1 input and 2 PQ outputs | Fee at 5,000 zat/kB | Most inputs (4,000 sigops) |
|---|---|---|---|---|
| 2-of-3 | 3,293 | 3,410 | 17,050 zat | 100 (also `MAX_PQ_INPUTS_PER_TX`) |
| 3-of-5 | 4,932 | 5,049 | 25,245 zat | 66 |
| 5-of-9 | 8,211 | 8,328 | 41,640 zat | 40 |
| 5-of-16 | 8,435 | 8,552 | 42,760 zat | 40 |

### 3.5 Verification cost

- **Consensus sigops: 0**, as for `OP_CHECKPQSIG` (spec F-5). Counting `0xc3` would reprice old blocks.
- **Per input:** at most `k` verifications. A scriptSig that carries the signatures reaches `k = 6`. A miner could
  put keys in a bare output of its own and reach a higher `k`, but the next point still binds it.
- **Per block:** at most one verification per 672 bytes. A valid spend has only valid signatures, because a wrong
  one is an error. A signature signs its own outpoint, so it cannot be stored in an earlier output. So the bound is
  `2,000,000 / 672 = 2,976` verifications. At the measured 21 to 27 µs each (ycash-dd `doc/yellowback-pq-dos.md`),
  that is 62 to 80 ms on one thread (computed). The block that spec R-B1 already accepts holds about 48,000
  `OP_CHECKPQSIG` verifications.
- **Key hashing:** one 898-byte SHA-256 per verified signature, plus one policy hash of at most 531 bytes.
- **Signature cache:** unchanged. Each signature goes through `CheckPQSig` and is cached as today.

### 3.6 Standardness

- **Solver:** exact match `size == 35 && s[0] == 0x20 && s[33] == OP_2 && s[34] == 0xc3` gives `TX_PQMULTISIG`,
  solutions `{ {0x02}, policyHash }`. `ScriptSigArgsExpected` returns -1, so a P2SH wrapper stays non-standard.
- **First-use height.** Relay, templates and wallets wait for the common height `H_U` (`IsPQFeatureUsable(MULTISIG, next)`,
  `docs/plans/beta7/sections/00-integration.md` §2.2). Below it a spend is refused with `pq-multisig-not-yet`, score 0. Blocks never ask for `H_U`.
- **Output:** standard only where multisig is usable at the next block, otherwise `scriptpubkey`.
- **Input:** scriptSig at most 9,000 bytes; exactly `4k + 1` pushes; the last push is a well-formed policy. Otherwise
  `bad-txns-nonstandard-inputs`. This keeps extra pushes out, as for `TX_PQPKH`.
- **Dust:** the output shows a hash, not `k` and `n`. So price every one as the largest standard spend, 5-of-16:
  `3 × fee(44 + 8,435)`, which is **2,541 zat** at 100 zat/kB (computed). A smaller guess would let people create
  coins that cost more to spend than they hold. Given up: a 1-of-2 user cannot receive 600 zat.
- **Sigops** (policy only; `src/policy/policy.cpp:439` and `:451`). `GetPQSigOpCount(script)` gains 320 for each `0xc3` opcode, executed
  or not, beside today's 20 for each `0xc2`. `GetPQSigOpCount(tx, view)` adds, for each input, the count of the scriptSig, of the spent
  output and, for P2SH, of the redeem script. One change there: if the spent output is `TX_PQMULTISIG`, the scriptSig has only
  pushes and its last push is a well-formed policy, then `20k` **replaces** the flat 320 of the output. It is not added to it, or a
  2-of-3 input would count 360 and only 11 would fit. The scriptSig's own count stays. The per-transaction limit stays 4,000.

### 3.7 Address

`Base58Check(3-byte version ‖ policyHash)`, 53 characters. The third character is `k`, as in "k-of-n".

| Network | Prefix | Version | Hits |
|---|---|---|---|
| main | `sqk` | `4D DD 99` | 29, lowest taken |
| test, fast testnet | `tqk` | `4F 65 AE` | 29, lowest taken |
| regtest | `rqk` | `4C 55 84` | 29, lowest taken |

`scripts/pq_multisig.py prove` proves all three for every hash, and that none overlaps an existing family, Bonsai's
`sqb`/`tqb`/`rqb`, or any version that would print `ybb` or `ybk`. `m` was not used, because D-9 names it as free for ML-DSA.
**There is no `ybk`/`ytk`/`yrk` address.** A decoder must refuse one.

A `CTxDestination` gains a new type, `CPQMultisigID { uint8_t scheme; uint256 hash; }`. It must **not** reuse
`CPQKeyID`: a new type makes the compiler list every place that must decide, and nothing can treat a policy hash as a
key hash.

### 3.8 Worked example

The three Falcon keys of `src/test/data/pq_vectors.json`, sorted key hashes:

```
359e1ae8aeb603b0ae2d66de65b06fc510e4a769cee10857f3390af6721a6b76
67056357138d36936ab1ccde9e6af42fa307efee37c2144c0ab80fcf5b346b6e
df27443df3603171ceb540345d9ecc01ec9ab194031a7bc9fdf3012fb4140450
policy(2-of-3) = 0203 ‖ the three hashes (98 bytes)
```

| k | policyHash | regtest address |
|---|---|---|
| 1 | `500a9f39ab50ad5677b514c302bfbeda3e0243efcd0f5bf2a579a1cf2ff4abfb` | `rqk2j3U1KEg5HGXCUtpjrWH9yvw9ztGbVdfisJ395ecTE4dcWRiW6` |
| 2 | `d123af0380a8583003619588ebfcfb19201a8ad2b611df3bfaae29ccb8e7ecaa` | `rqk3hu6h6ZYezJauVy2Qg9GE218oU3hnt7RCjaU8G4toYWbis8r8A` |
| 3 | `fec4c25d311bc79c0cdf5ed9d80b3656e685b1e812eb1d96b32dfa72c924c931` | `rqk43zdpbUGj5B8UGQ2HDQrGMDfKUsC7sTVsePWgdrMTcNEkMomsr` |

2-of-3 on main: `sqk3hf4p9rhj63GKpZmJnCX3Xpgx7NPsYK7pKBf5pNLzh2ikthyy1`. On test:
`tqk3hR2wD9roBmwk9AWCtFms3eF6kh5xCWpRtnr3NfoBqYqgpiZJE`.

### 3.9 Vector files

Every file is byte-identical in every repository that uses it. Hashes, keys and scripts are hex in memory order, not
reversed. Amounts are whole zatoshi. Error names are the node's without `SCRIPT_ERR_`. Unknown fields may be ignored.

**1. `pq_multisig_static.json`**, format `ycash-pq-multisig-static-1`. Master: `scripts/data/` of the workspace
repository, written by `scripts/pq_multisig.py vectors --write` and proved by `scripts/pq_multisig.py check`.

| Key | Rows |
|---|---|
| `constants` | The values of 3.1, the container bound of 4.4 and the three address versions |
| `derivations` | Co-signer keys of 4.1: `ikm` (the wallet seed), `scheme`, `index`, `seed` (48 bytes), the `addresses` of the key. The two seeds are those of `pq_wallet_vectors.json` |
| `keys` | 16 test keys: `seed` (48 bytes), `pk`, `hash` (the key hash), the `sqf`/`tqf`/`rqf` `addresses` |
| `policies` | `name`, `k`, `n`, `keyhashes` in the order supplied (**not sorted**), `policy`, `policyhash`, `script`, `addresses`, `scriptsig_size`, `sigops`, `standard` (relay accepts such a spend), `create_error` (`pqmultisig_create`, empty if none) and, where a wallet may create it, the main-network `record` of 4.2 |
| `invalid_policies` | `reason`, `policy`, `error`: always `PQ_MULTISIG_POLICY`. The 546-byte one cannot be pushed: test it with the parser only |
| `invalid_addresses` | `network`, `reason`, `address`: refused on that network. Reasons: `yed-form` (`ybk`, `ytk`, `yrk`), `truncated`, `extended`, `bad-checksum`, `unknown-version`, `other-network` |
| `creates` | `name`, `network`, `k`, `entries` (what `pqmultisig_create` gets), `error`, and the `address` where there is none |
| `records` | `name`, `network` (of the wallet), `record`, `error` of `pqmultisig_import` |
| `sigops` | `name`, `scriptSig`, `scriptPubKey`, `sigops`: one input by the rule of 3.6 |
| `dust` | `rate` in zatoshi per 1,000 bytes, `zatoshi`: the dust limit of every multisig output |
| `containers` | `name`, `network` (of the reader), `container`, `error` (the RPC error of `pqmultisig_decode`, empty if it is read). A container that is read also has `decode`, `combine_error` (combining it alone) and `finalize_error`; a complete one has `hex` and `txid` of the final transaction |
| `large_containers` | Recipes, because the bytes are too long for a file: `network`, `branchid`, `policy`, `expiryheight`, `inputs` (`count`; input `i` spends output `i` of the transaction `hash`; each has `amount`), `outputs` (`count`, `amount`, `script`), no signer. Build it, compare `size` and `sha256` (of the binary form), and read it: `error` as above. Two have sums that wrap in 64 bits, two are at the size bound |
| `combines` | `name`, `network`, `containers` in the order given, `error`, `result` where there is one, and for an invalid record the `signer` that is named. The reverse order gives the same error and the same result, but can name another signer |
| `signs` | `pqmultisig_sign`: `name`, `network`, `container`, `wallet` (the addresses of its keys, from `keys`), `error`, `added`, `have` and the `signers` afterwards. Signatures are random, so the bytes are not in the file |

In `decode`, amounts are zatoshi and `outputs` has the `script`, so that no reader depends on another's address code.
`signers` names each key by its `address`, the `key` of the RPC. The RPC of 4.3 shows YEC amounts and addresses. (A field named `key`
or `keyhash` with a hash in it is reported by secret scanners in every repository that has a copy, so the file has none.)

**2. `pq_multisig_spends.json`**, format `ycash-pq-multisig-spends-1`. Master: ycash6 `src/test/data/`. It has `format`,
`comment` and `spends`. Each row has `name`, `tx`, `nIn`, `amount`, `branchId` (8 hex digits, such as `"50515231"`),
`scriptPubKey`, `scriptSig`, `flags` (a list of names without `SCRIPT_VERIFY_`), `result` (`OK` or the error name), and
for valid rows the `keys`, `entropy` and `sighash`. The scriptSig in `tx` is empty or equal to `scriptSig`. The node's
test writes the transactions, but the verdicts are not its own: `scripts/pq_multisig.py evaluate FILE` evaluates every
row and must give the same result and error name. Required rows:

- **Accepted:** 1-of-1, 1-of-2, 2-of-2, 2-of-3 with each signer pair, 3-of-5, 5-of-16, and 6-of-16 (consensus
  accepts, relay refuses).
- **Rejected:** as in this table. `scripts/pq_multisig.py selftest` makes each of these spends and evaluates it.

| Rejected spend | Error |
|---|---|
| `k - 1` signers | `INVALID_STACK_OPERATION` |
| One signer twice; signers in the wrong order; a key outside the policy | `PQ_MULTISIG_KEY` |
| A changed byte in a policy hash; `k` changed to another legal value | `PQ_MULTISIG_HASH` |
| `k = 0`; `k > n`; `n = 17` with 16 hashes; unsorted hashes; duplicate hashes; a policy one byte too long or short. The output commits to the bad policy | `PQ_MULTISIG_POLICY` |
| `n = 17` with 17 hashes: 546 bytes | `PUSH_SIZE` |
| Each wrong chunk size, in the first and in a later signer | `PQ_CHUNK` |
| Hash types `0x02`, `0x03`, `0x81`, `0x00`, `0x11` | `SIG_HASHTYPE` |
| A signature by the right key for another input, amount, output, sequence, expiry height or branch ID; a single-key signature reused here | `PQ_MULTISIG_SIG` |
| A multisig signature reused on the single-key coin of the same key | `EVAL_FALSE` |
| Schemes 1 and 3; Falcon off | `PQ_SCHEME` |
| PQ off | `BAD_OPCODE` |
| `0xc3` twice; `0xc3` with `0xc2` in one script, in either order | `PQ_COUNT` |

- **Rejected, with two faults.** The earlier step names the error. One row for each pair of neighbouring steps:

| Steps | Rejected spend | Error |
|---|---|---|
| 0, 1 | `0xc3` twice, PQ off | `BAD_OPCODE` |
| 1, 2 | `0xc3` a second time, on an empty stack | `PQ_COUNT` |
| 2, 3 | Empty scriptSig, scheme 1 | `INVALID_STACK_OPERATION` |
| 3, 4 | Scheme 1, policy hash of 31 bytes | `PQ_SCHEME` |
| 4, 5 | Policy hash of 31 bytes, `k = 0` | `PQ_SIZE` |
| 5, 6 | `k = 0` in a policy that is not the output's | `PQ_MULTISIG_POLICY` |
| 6, 7 | A changed policy hash, one signer too few | `PQ_MULTISIG_HASH` |
| 7, 8 | One signer too few, and a short key | `INVALID_STACK_OPERATION` |
| 8, 9 | A short key, and a wrong hash type | `PQ_CHUNK` |
| 9, 10 | A wrong hash type, and an unknown key | `SIG_HASHTYPE` |
| 10 | An unknown key with an invalid signature; an unknown key first, then an invalid signature | `PQ_MULTISIG_KEY` |
| 10 | An invalid signature first, then an unknown key | `PQ_MULTISIG_SIG` |

**Do the vectors notice a fault?** `scripts/pq_multisig.py mutants` changes one rule of the model at a time and replays the static
file and the spends. It fails if any change passes unnoticed. Two rules have no error text of their own and are tested by counting work:
the text bound comes before decoding, and the limit of 16 records comes before any key is hashed. A node or a wallet needs its own test for these.

**What the model covers.** v4 transactions with transparent parts only, and the opcodes these spends need. For anything
else (shared signatures, scheme 3, vault opcodes, shielded parts) it stops with an exception. It never guesses a verdict.

## 4. Co-signing contract (node, YecWallet, YEW)

### 4.1 Joining a policy

An `sqf…` address is `Base58Check(version ‖ keyHash)`, so it already is the public half a policy needs. People
exchange 53-character addresses with a checksum, not 1,794 hex characters.

1. Each person runs `pqmultisig_newkey` and sends the `sqf…` address over a channel the others trust. A swapped
   address gives the attacker a seat, so wallets must ask people to compare the final `sqk…` address in a second way.
2. Everyone enters the same `k` and addresses. All must get the same `sqk…` address.
3. Everyone saves the policy record (4.2) **before** the address is used.
4. Use a fresh key for each policy. Reuse is safe for the signatures, but it links the coins in public.

**Someone pays the `sqf…` address of a co-signer key.** People send that address around, so it will happen. The coins are safe: the wallet holds the key. It shows them as a plain post-quantum balance of that address, marked "co-signer key", and spends them like
any other post-quantum coins, with the hint to use another address for payments. `pqmultisig_list` does not count them.

**Two seats, one person.** Nobody can detect that one person entered two addresses. The joining screen says so.

**Co-signer keys have their own derivation.** It is the HKDF of quantum spec A-12 with another label:

```
seed = HKDF-SHA256(IKM = the wallet seed, salt = "", L = 48,
                   info = "Ycash PQ multisig key" ‖ 0x02 ‖ index:4 big-endian)          21 + 1 + 4 bytes
```

The wallet seed is the same as for the other post-quantum keys of that client, and `index` is `i = 0, 1, …`, never `0xffffffff`. A range of
`DerivePQSeed` indexes was considered and is not free. What each client uses today (at `origin/upgrade/pqready`: ycash6 `7f93321cc`,
yew `9a09eb5`):

| Keys | Derivation | Where |
|---|---|---|
| ycash6, ycash-dd: every post-quantum key of schemes 1 and 2 (receive, vault owner, YED holder) | `"Ycash PQ key"`, scheme, index from 0; only `0xfffffffe` and up are refused | ycash6 `src/pqkey.cpp:71-82`, `src/wallet/wallet.cpp:1097-1124`; ycash-dd `src/pqkey.cpp:71` |
| YecWallet | none of its own: the node's | |
| YEW, scheme 1: vault owners | the same label, index from 0 | yew `core/src/pq.rs:453-469`, `core/src/wallet.rs:463` |
| YEW, scheme 2: receive | the same label, index `i` | yew `core/src/wallet.rs:141-151` |
| YEW, scheme 2: **change** | the same label, index **`0x80000000 + i`** | the same function |
| yewd | the same label below `0x80000000`; **from there up an index means an imported key**, not a derivation | yew `yewd/proto/src/lib.rs:101`, `yewd/signer/src/walletio.rs:167-183` |
| Paper wallet | the same label, scheme and index | ycash-pq-paperwallet `lib/src/wallet.rs:11-12` |
| Yugen account | BLAKE2b-256, personalisation `Ycash_YugenSeed_` | ycash6 `src/wallet/yugenaccount.cpp:188-189`, yew `yewd/yugen/wallet/src/lib.rs:65-68` |
| Bonsai (planned) | `"Ycash PQ key"`, scheme `0x03`, 60 bytes | `docs/plans/beta7/sections/bonsai.md` §4.3 |

With the index range, change key `i` of a YEW wallet and its co-signer key `i` would be the same key, and yewd would take the index for an
imported key. A label of its own cannot meet any of these: HKDF's inputs have different lengths, so they are different messages of the same HMAC
key. It also leaves the whole index range free. The cost is one more function call with a constant; the HKDF code exists on every client.
A stored co-signer key is marked by its role, never by its index, and never moves the receive counter. `derivations` in the vector file fixes the bytes.

**Restore from seed.** Let `next` be the number of co-signer keys handed out, 0 after a restore. A key leaves no trace on the chain before the first spend, so:
- An unlocked wallet always holds the keys `0 … next + 19` and watches their `sqf…` addresses. So a scan finds coins that somebody paid to one.
- Importing a record searches `0 … next + keysearch - 1` for this wallet's seats.
- A key found either way counts as handed out: `next` becomes its index plus 1.
- After a restore, import the records **before** making new co-signer keys. Otherwise `pqmultisig_newkey` starts at 0 and gives out an old key again.
  That is safe for the coins, but it links the policies.

No proof that a person holds the key is needed for safety: keys are not combined, so a false key can only be a seat
that never signs. A wallet should still offer a test spend.

### 4.2 Policy record and backup

```json
{"type":"ycash-pqmultisig","version":1,"network":"main","scheme":2,"k":2,"n":3,
 "keys":["sqf…","sqf…","sqf…"],"address":"sqk…"}
```

The keys are in policy order. The record has exactly these fields. A reader checks in this order: the form (fields and their types, `type`, `version`,
the wallet's own `network`, `scheme`, `n` = the number of `keys`), then `n`, `k` and the keys as `pqmultisig_create` does, with its errors, then it rebuilds the record.
A wrong form, keys in another order or another address give `pqmultisig-record-mismatch`. The record is
not secret, but it shows who can sign together.

**What is lost without it.** The address is a hash. Without `k`, `n` and all `n` key hashes, the coins cannot be
spent, even with all `n` seeds. A seed restores only its own keys, not the other people's. After the first spend, the
policy can be read from the chain. Before that, a co-signer's copy is the only source. A backup needs both: the seed
(or wallet file) and the record.

**Warning that wallets and documents must show: losing more than `n - k` keys is final.** Then nobody can move the coins, ever: there is no recovery
path. In a 2-of-3, one lost key is safe and two are not. In an `n`-of-`n`, the first lost key is final. So replace a lost key at once: move the coins to a new address while `k` keys are left.

### 4.3 RPCs

All are in the category `pqmultisig`, identical on ycash6 and ycash-dd. `W` needs a wallet. kogany has no wallet:
yewd serves its users through the YEW core. `spendsize` is the size of a whole input (3.4, table "Input"), and `need` is `k`.

| RPC | Result |
|---|---|
| `pqmultisig_create k ["sqf…" or 1,794-hex key, …]` | `{address, policyhash, scriptPubKey, scheme, k, n, keys, record, spendsize}`. Saves nothing |
| `pqmultisig_newkey` W | `{address, scheme, pubkey, keyhash, index}`, a new co-signer key |
| `pqmultisig_getkey "sqf…"` W | `{address, scheme, pubkey, keyhash}`, exports a public key this wallet holds |
| `pqmultisig_import record ( label rescan startheight keysearch )` W | `{address, k, n, mykeys}`. Watches the script and saves the policy |
| `pqmultisig_list` W | For each policy: `{address, label, k, n, keys, mykeys, balance, unconfirmed, utxocount, record}` |
| `pqmultisig_newtx "sqk…" [{"address","amount"}] ( {fee, minconf, expirydelta, subtractfee, inputs} )` W | `{container, fee, inputs, change, expiryheight, need, have}` |
| `pqmultisig_decode container` | `{version, network, branchid, address, k, n, inputs[{txid,vout,amount}], outputs[{address,amount,ismultisigchange}], fee, expiryheight, signers[{key,valid}], have, need, complete, amounts}`. `expiryheight` 0 means the transaction **never expires**; screens say so in words |
| `pqmultisig_sign container` W | `{container, added, have, need, complete}` |
| `pqmultisig_combine [container, …]` | `{container, have, need, complete}` |
| `pqmultisig_finalize container ( send )` | `{hex, txid, size, complete, sent}` |

Rules:
- Change always returns to the same `sqk…` address, as the last output. `newtx` locks the chosen coins in the wallet.
- `amounts` is `"checked"` when the node found every input in its own coin set with the same amount and script,
  `"unknown"` when it could not. A mismatch is an error.
- **`pqmultisig_sign` refuses unless `amounts` is `"checked"`** (`pqmultisig-amounts-unknown`). See "Unchecked amounts" below.
- `have` counts **valid** records only. `complete` is `have >= k`.
- **More than `k` people may sign.** `sign` makes a record for each key of the policy that this wallet holds and that has no valid record yet,
  also when `k` people have signed. An invalid record of such a key is replaced. A valid record is never changed: if there is nothing to
  do, `added` is 0 and the container comes back unchanged. Without a key of the policy the error is `pqmultisig-no-key`. `sign` leaves the records of
  others alone, valid or not. It signs every input or none, and verifies each signature before it returns it.
- `finalize` uses the `k` **valid** records with the lowest key indexes and ignores invalid ones: one bad record must not block a payment that enough
  people signed. With fewer valid ones the error is `pqmultisig-incomplete`. It runs `VerifyScript` with
  `STANDARD_SCRIPT_VERIFY_FLAGS | GetVaultScriptFlags(tip + 1)`. `send` defaults to false.
- `combine` refuses an invalid record (4.4).
- **Expiry.** The ordinary 40 blocks are too short for people. `expirydelta` is from 4 to 34,560 blocks (30 days at 75 seconds) and defaults to
  1,152 (a day); another value is `pqmultisig-expirydelta-out-of-range`. 4 is the minimum of the wallet's own `-txexpirydelta`
  (`TX_EXPIRING_SOON_THRESHOLD + 1`, `src/wallet/wallet.cpp:9511`). Relay takes 3 as well (`src/main.cpp:811`), but then the next block would already make the transaction unsendable. The expiry
  height is `tip + 1 + expirydelta`, but at most one below the next scheduled network upgrade, because signatures bind to a branch ID. If the
  upgrade leaves less than `tip + 1 + 4`, `newtx` refuses with `pqmultisig-branch-changed`. It never makes a transaction without an expiry.
- **Form.** `newtx` sets nLockTime 0 and every sequence to `0xffffffff`, as every reader demands (4.4). The node's other wallet code sets a lock time (ycash6 `src/wallet/wallet.cpp:7813`): do not reuse that part.
- **Inputs.** At most `min(100, floor(4000 / 20k))`, the last column of 3.4. `newtx` takes the largest coins first. If these cannot pay the amount and
  the fee, or if `inputs` names more, the error is `pqmultisig-too-many-inputs`; its text gives the limit and the most that one payment can send. Way out: first
  pay a part of the coins to the same `sqk…` address, then pay from the result.
- **Coin locks.** `newtx` locks its coins in this wallet, in memory, so that a second payment does not take them. A lock ends at the first of these:
  the coin is spent on the chain or in the mempool; the tip reaches `expiryheight`, so that no later block can hold the transaction; the user frees the coin with
  `lockunspent true`; the node stops. So if a member never signs, the coins are free again after `expirydelta` blocks, a day by default. The other
  members' wallets lock nothing. Freeing a coin early does not cancel a container: while it is not expired, whoever has `k` signatures can still send it.
- `keysearch` (default 100, at most 10,000) is how far past `next` `import` searches for this wallet's own seats (4.1). It needs an unlocked wallet; a locked one
  imports the policy and says that it did not search.
- Fee: the higher of `PlainPQFeeRate()` × size and the ZIP-317 amount, with the real `k` and `n`.
- `signrawtransaction` does **not** sign multisig inputs. It leaves them unsigned and reports the script error.
- A wallet's spendable balance never includes multisig coins. They are watch-only, as `importaddress` coins are.
- Paying to `sqk…` works in `sendtoaddress`, `sendmany`, `z_sendmany`, `z_mergetoaddress` and `createrawtransaction`.
- `validateaddress` and `z_validateaddress`: `isvalid` true, `isscript` false, `pqscheme: 2`, and
  `pqmultisig: {policyhash, k, n}`. `k` and `n` are null when the node knows only the hash. No `pqkeyhash`.
- `getblockchaininfo.pqfeatures.multisig`, on all three lines: `{"height": h, "useheight": u, "nextblock": bool, "maxk": 5,
  "maxn": 16}` (`docs/plans/beta7/sections/00-integration.md` §2.5). `h` is the first height where PQREADY and Falcon are both active, `u` the first-use
  height. The entry is absent where there is no such height, and the object on every node before beta7. Clients offer
  multisig only when `nextblock` is true.
- `transparentPools` gains the id `pq_multisig`. Without it, these coins would be counted as `transparent_ecc`, which
  is "everything else" (`src/valuepools.h:42-47`).

**Unchecked amounts.** Each ZIP-243 signature commits to the amount of its own input and to nothing about the amounts of the others (the message is in
`sighash` of the model; ycash6 `src/script/interpreter.cpp`, `SignatureHash`). So a false amount makes the signature of **that input** worthless. For the whole transaction
this protects only within one session. A dishonest creator sends the same transaction twice: once with a false amount for input 1, once with a false amount for
input 2. Both times the fee looks small. The good signature of each session together spend both coins, and the difference is lost as a fee. `scripts/pq_multisig.py
selftest` builds this case: both sessions show a fee of 0.4 YEC, the valid transaction pays 1 YEC. It is the fee attack known from BIP 143. A warning cannot
help, because each session looks right on its own. So **no wallet signs unchecked amounts, YEW included**, and there is no switch for it.

A client without a coin set does not have to trust its server for this. It fetches each spent transaction in full, computes its txid, compares that with the outpoint and reads the
amount and the script from it. The txid commits to both, so a false answer is noticed. Then `amounts` is `"checked"`. If a transaction cannot be fetched, the client refuses to sign and says why.
(It cannot see in this way that a coin is already spent; then the transaction is only invalid.)

**Order of the errors.** The first that applies is given.

| RPC | Order |
|---|---|
| `create` | `n-out-of-range` (2 to 16 keys); `k-out-of-range` (1 to `n`); `k-not-relayable` (`k > 5`); each key in the order given: `key-invalid` or `key-scheme`; `duplicate-key` |
| `import` | `record-mismatch` for the form; the errors of `create`; `record-mismatch` for order and address |
| `newtx` | `not-active`; `unknown-policy`; `expirydelta-out-of-range`; `branch-changed`; `too-many-inputs` |
| `decode` | The reader's (4.4); `amount-mismatch` |
| `sign` | The reader's; `not-active`; `branch-changed`; `expired`; `amount-mismatch`; `amounts-unknown`; `no-key` |
| `combine` | The reader's, container by container; `container-mismatch`; `signature-invalid`; `container-malformed` for a union above the size bound |
| `finalize` | The reader's; `not-active`, only with `send`; `branch-changed`; `expired`; `amount-mismatch`; `incomplete` |

- `key-scheme` is an address of this network for scheme 1 or 3. Everything else that is not an `sqf…` address of this network or a public key is `key-invalid`: another
  network, a wrong checksum, a YED or multisig address, hex of another length, or hex whose first byte is not `0x09`, the header of a Falcon-512 key.
- `branch-changed`: the container's branch ID is not the one of the next block. `expired`: the expiry height is not 0 and is below the height of the next block.
  Only `sign` and `finalize` raise both. `decode` and `combine` never do, so an old file can still be read; `newtx` raises `branch-changed` as said above.

Error texts (`RPC_INVALID_PARAMETER` unless noted):
`pqmultisig-k-out-of-range`, `pqmultisig-n-out-of-range`, `pqmultisig-k-not-relayable` (k above 5),
`pqmultisig-duplicate-key`, `pqmultisig-key-scheme` (not FN-DSA-512), `pqmultisig-key-invalid`,
`pqmultisig-record-mismatch`, `pqmultisig-unknown-policy`, `pqmultisig-container-malformed`,
`pqmultisig-container-version`, `pqmultisig-container-network`, `pqmultisig-container-shape`,
`pqmultisig-container-mismatch` (combine of different transactions), `pqmultisig-branch-changed`,
`pqmultisig-expired`, `pqmultisig-amount-mismatch`, `pqmultisig-amounts-unknown`, `pqmultisig-no-key`,
`pqmultisig-signature-invalid`, `pqmultisig-incomplete`, `pqmultisig-not-active`, `pqmultisig-too-many-inputs`,
`pqmultisig-expirydelta-out-of-range`. A text may go on after `: ` with details; programs compare the part before it.

### 4.4 Partial-transaction container

**Options.** PCZT (ZIP 374): ycash-dd has no parser, and its transparent fields are for ECDSA. PSBT: absent. A raw
transaction with half-filled scriptSigs: carries no amounts, and cannot tell `k` signatures from fewer. **Chosen:** a
small format of our own, simple enough for a C++ and a Rust reader. Given up: hardware wallets that read PCZT.

Text form: standard base64 with padding, no line breaks. Binary form, integers little-endian:

```
magic      4   "YPMT"
version    1   0x01
network    1   0 main, 1 test (both testnets), 2 regtest
branchId   4   the branch ID the signatures use: PQREADY, Vault or Yugen
tx         compactSize ‖ bytes    the v4 transaction, every scriptSig empty, nLockTime 0, every sequence 0xffffffff
policy     compactSize ‖ bytes    section 3.2; every input spends its output
amounts    8 × (number of inputs)
m          1   number of signer records, 0..16
signer     m times: keyIndex:1 (0-based) ‖ publicKey:897 ‖ one signature of 667 bytes per input
checksum   32  SHA256 of all the bytes above
```

A reader checks in this order and stops at the first failure. It checks sizes before it allocates memory.

| # | It refuses | Error |
|---|---|---|
| 0 | More than 2,796,204 characters, before anything is decoded; then more than **2,097,152 bytes** decoded | `pqmultisig-container-malformed` |
| 1 | Text that is not canonical base64 (encoding the bytes again must give the same text); fewer than 5 bytes; a wrong magic | `pqmultisig-container-malformed` |
| 2 | A version other than 1 | `pqmultisig-container-version` |
| 3 | Fewer than **45 bytes**; a wrong checksum | `pqmultisig-container-malformed` |
| 4 | A network other than the reader's | `pqmultisig-container-network` |
| 5 | A `branchId` other than `0x50515231` (PQREADY), `0x6d5b7a31` (Vault) or `0x59474e30` (Yugen), on every network | `pqmultisig-container-malformed` |
| 6 | A `tx` length that is not minimal or goes past the end | `pqmultisig-container-malformed` |
| 7 | **Any fault inside the `tx` bytes**: see the list below | `pqmultisig-container-shape` |
| 8 | A bad policy; an amount out of range, or a sum of amounts out of range or below the sum of the outputs; more than 16 signer records; signer indexes not strictly ascending or not below `n`; a key that does not match its slot; bytes missing or left over | `pqmultisig-container-malformed` |

45 is the size with every variable part empty: `4 + 1 + 1 + 4`, one byte for each of the two lengths, `m`, and the checksum of 32. A reader of row 3 can then take the
fields of rows 4 and 5 without another check. (43 would leave out the two length bytes, so such a file is short in any case.)

Row 7 refuses each of these:
- not a v4 transaction of the Sapling version group; a JoinSplit, Sapling or Yugen part, or a value balance other than 0; bytes missing or left over;
- no input; a non-empty scriptSig; the same outpoint twice; **a sequence other than `0xffffffff`**;
- **nLockTime other than 0**; an expiry height of 500,000,000 or more, which no block accepts (`src/consensus/consensus.h:39`);
- no output; an output other than P2PKH, P2SH, `TX_PQPKH` or `TX_PQMULTISIG`; an output value, or the sum of the outputs, out of range.

**Why no lock time and no sequence.** A co-signer who approves a payment must know when it can happen. Both fields can delay it, and few people would notice or
understand them on a screen. So a container cannot hold one, and nobody approves a delay unseen. Given up: time-locked multisig payments. They would need a new container
version that every screen shows. An expiry height is different: it can only end a payment, and it is shown. 0, "never expires", is allowed, because the file is still what
the signer sees; `newtx` never makes one.

"Out of range" is below 0 or above 21,000,000 YEC. **A sum is checked after every addition**, never only at the end: 8,785 amounts of 21,000,000 YEC wrap a 64-bit
sum to 17,559,262.90448384 YEC, which looks valid. `TX_PQPKH` means schemes 1, 2 and 3 on every line and at every height: a reader judges
the script, not whether Bonsai is active. Another scheme number is refused. A policy with `k = 6` or more is read too; only wallets do not make one. A signature is **not**
a reason to refuse: a record is valid if every one of its signatures ends in `0x01` and verifies, and `decode` reports
`valid` for each. Whether the branch ID is the next block's, whether the transaction has
expired and whether the coins exist need a node's state, so the vectors do not cover them.
The file has a row with two faults for each pair of neighbouring rows whose errors differ. Rows 5 and 6 give the same error, so that pair is 5 and 7.

Combining is a union of signer records. In this order:
1. Every container is read. An empty list is refused with `pqmultisig-container-malformed`. A list of one container is allowed.
2. All bytes from `magic` to `amounts` must be equal in all of them, otherwise `pqmultisig-container-mismatch`.
3. An invalid signer record is refused with `pqmultisig-signature-invalid`. The text names the `sqf…` address of its key: of the first container in input order that has one, the
   one with the lowest key index. The signer signs again, or that file is left out.
4. If several inputs hold different valid records for one key, the record with the smallest bytes is kept (compared as unsigned bytes over the whole record).
   So the order of the inputs never changes the result.
5. A union above the size bound is refused with `pqmultisig-container-malformed`.

**Sizes** (computed, two outputs). A full 2-of-3 with one input is 3,439 bytes. With `k` signers, the largest is 2-of-16 with
100 inputs: 140,776 bytes, or 187,704 characters of base64. So a file or a paste always works, and one QR code does not.
More than `k` people may sign, and each adds `898 + 667 × inputs` bytes. With all 16 signers and the most inputs of 3.4,
the largest over all `k` is 1,087,148 bytes, for `k = 1` or 2 with 100 inputs. `scripts/pq_multisig.py sizes` prints every `k`.

**Why the bound is 2,097,152 bytes (2 MiB).** A container is hostile input: a reader must know the most memory it can need
before it decodes. 2 MiB holds every container of a payment with up to 100 inputs, which is the wallets' limit, and all 16
signers, with about 1,000,000 bytes left for more than two outputs. A reader checks the length of the text first and then
the decoded size: 2,796,204 characters can also hold 2,097,153 bytes.

### 4.5 Screens

They must show, before signing: every output and amount, the fee, which output is
change, who has signed, when the transaction expires ("never expires" for 0), and `amounts` when it is not `"checked"`. The sign button is off then.

## 5. In or out for beta7

| Item | Ruling | Reason | What refuses it |
|---|---|---|---|
| Plain YEC | In | | |
| YED at `sqk…` | **Out** | It would change the YED module's holder rule on three lines, and every YED client | Consensus: `HolderAllowed` needs a Falcon `TX_PQPKH` or channel (`src/yellowback/script.cpp:130-136`), verdict `bad-yed-holder`. YED address decoders know no `ybk` |
| Vault owners, claim intents | **Out** | The V and I templates fix the owner slot to `<hash> <scheme> OP_CHECKPQSIG` | Template match; the `vault_*` address checks take only `CPQKeyID` |
| Coinbase payouts | **Out** | It would widen a second consensus list and every pool. A pool can pay `sqk…` by an ordinary transaction | `IsPQCoinbaseScript` matches `0xc2` only (`src/main.cpp:853-860`). From step 2: `bad-cb-pq-only-output-not-pq`. `-mineraddress` and `getcoinbasetemplatefor` refuse it by name |
| Coinbase price tags, fee payees | **Out** | Same list | `src/yellowback/tag.cpp:56-57`, exact match |
| Yugen bundle deposits from `sqk…` | **Out** | Another signed message | `DepositScriptOk` (`src/primitives/yugen.h:222-227`): `bad-yugen-bundle-deposit-coin` |
| Shared signature on multisig inputs | **Out** (already ruled) | | Step 9 of section 3.3; the shared rule covers `TX_PQPKH` only |

A YED module test and a coinbase test must prove these refusals. They need no new code, except the clear texts.

## 6. Falcon signing safety

**Question.** A co-signer may sign the same message twice, for example after a lost file. Is that safe?

**Background.** Falcon hashes `nonce ‖ message` to a point, then samples a short vector for it. Two **different**
short vectors for the **same** point can reveal the key. The scheme relies on a fresh random nonce each time
(Gentry, Peikert, Vaikuntanathan, STOC 2008). Lin, Tibouchi, Yu and Zhang (EUROCRYPT 2025, ePrint 2024/1709) show
that even tiny floating-point differences on the same input can expose the key, and that the random salt is what
prevents it in ordinary signing.

**Our code: safe.**
- `pq::Sign` draws 88 fresh bytes from the operating system for every signature: 40 for the nonce and 48 for the
  sampler (`src/crypto/pq/sign.cpp:101-106`). The nonce enters the hash (`falcon/ycash_falcon_sign.c:167-174`). So
  signing twice gives two different points, except with probability about 2^-320.
- YEW does the same from the system generator, with the same C code (yew `core/src/pq.rs:560-575`).
- Neither uses hardware floating point: `fpr` is a 64-bit integer (`falcon/fpr.h:106`). With the same 88 bytes, every
  machine should compute the same signature. The shared vectors check this for the recorded cases.
- `SignWithEntropy`, which takes fixed randomness, is called from tests only (a search of `src/`).

**Rules.** (1) No deterministic nonce, and no RPC that accepts entropy. (2) `pqmultisig_sign` verifies each
signature before it returns it. (3) No replacement
Falcon signer without a review of its floating-point behaviour. (4) Side channels are outside this section.

**Malleability.** A signer can always make a new valid signature, which changes the txid until the transaction
confirms. So can the owner of a single-key coin. Documents must tell people not to build on an unconfirmed multisig
spend.

## 7. Sources

- C. Gentry, C. Peikert, V. Vaikuntanathan, "Trapdoors for Hard Lattices and New Cryptographic Constructions", STOC 2008.
- X. Lin, M. Tibouchi, Y. Yu, S. Zhang, "Do Not Disturb a Sleeping Falcon: Floating-Point Error Sensitivity of the
  Falcon Sampler and Its Consequences", EUROCRYPT 2025, <https://eprint.iacr.org/2024/1709>. Read through its
  abstract and artifact page, not in full.
- G. Brassard, P. Høyer, A. Tapp, "Quantum Algorithm for the Collision Problem", 1997, arXiv quant-ph/9705002; and
  L. Grover, "A fast quantum mechanical algorithm for database search", STOC 1996. Cited from general knowledge; the
  papers were not re-read (UNVERIFIED).
- BIP 141 (32-byte P2WSH), BIP 143 (signed amounts), BIP 67 (sorted keys), BIP 342 (`OP_CHECKSIGADD`).
- ZIP 48, ZIP 273, ZIP 274, ZIP 374; Zakura v1.10.2 and v1.11.0.
- `docs/plans/yellowback-quantum-spec.md` (R-B1, R-B2, F-5, D-9) and
  `docs/plans/yellowback-quantum-attestors-design.md` (a separate design for signer sets; nothing here depends on it).
