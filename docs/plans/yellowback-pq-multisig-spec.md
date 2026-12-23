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

**Given up:** nested policies, time-locked recovery paths, mixing Falcon with other schemes, `k` above 5 in wallets.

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
| Policy sigops | `20 × k` for a well-formed spend, `20 × 16 = 320` for `0xc3` anywhere else |
| Script type name in RPC | `pqmultisig` |
| Script flag | None new. Needs `SCRIPT_VERIFY_PQ` (bit 13) and `SCRIPT_VERIFY_PQ_FALCON` (bit 12) |

### 3.2 Policy and output

```
policy     = k:1 ‖ n:1 ‖ keyHash_1:32 ‖ … ‖ keyHash_n:32          2 + 32n bytes, at most 514
keyHash_i  = SHA256(0x02 ‖ publicKey_i)                            today's pq::KeyHash
policyHash = SHA256("YcashPQMultisig1" ‖ 0x02 ‖ policy)
output     = 20 <policyHash:32> 52 c3                              35 bytes
```

- `1 <= k <= n <= 16`. Key hashes are in **strictly ascending** order, compared as unsigned bytes. So a key set has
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
- **Sigops:** `GetPQSigOpCount(tx, view)` counts `20k` for a `TX_PQMULTISIG` input whose policy parses, else 320.
  `GetPQSigOpCount(script)` counts 320 per `0xc3` opcode. The per-transaction limit stays 4,000.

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
| `keys` | 16 test keys: `seed` (48 bytes), `pk`, `hash` (the key hash), the `sqf`/`tqf`/`rqf` `addresses` |
| `policies` | `name`, `k`, `n`, `keyhashes` in the order supplied (**not sorted**), `policy`, `policyhash`, `script`, `addresses`, `scriptsig_size`, `standard` (relay accepts such a spend), `create_error` (`pqmultisig_create`, empty if none) and, where a wallet may create it, the main-network `record` of 4.2 |
| `invalid_policies` | `reason`, `policy`, `error`: always `PQ_MULTISIG_POLICY`. The 546-byte one cannot be pushed: test it with the parser only |
| `invalid_addresses` | `network`, `reason`, `address`: refused on that network. Reasons: `yed-form` (`ybk`, `ytk`, `yrk`), `truncated`, `extended`, `bad-checksum`, `unknown-version`, `other-network` |
| `containers` | `name`, `network` (of the reader), `container`, `error` (the RPC error of `pqmultisig_decode`, empty if it is read). A container that is read also has `decode`, `combine_error` (combining it alone) and `finalize_error`; a complete one has `hex` and `txid` of the final transaction |
| `combines` | `name`, `network`, `containers` in the order given, `error`, and `result` where there is one. The reverse order gives the same |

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

**Co-signer keys have their own index range**, the same in the node and in YEW: index
`0x80000000 + i`, `i = 0, 1, …`, of today's `DerivePQSeed(seed, 0x02, index)`. Options were the ordinary receive
range or a range of its own. A key used only inside a policy leaves no trace on the chain before the first spend, so
the ordinary restore scan would miss it. In its own range, a restore can simply derive the first keys.

No proof that a person holds the key is needed for safety: keys are not combined, so a false key can only be a seat
that never signs. A wallet should still offer a test spend.

### 4.2 Policy record and backup

```json
{"type":"ycash-pqmultisig","version":1,"network":"main","scheme":2,"k":2,"n":3,
 "keys":["sqf…","sqf…","sqf…"],"address":"sqk…"}
```

The keys are in policy order. A reader rebuilds the address and refuses a record that does not match. The record is
not secret, but it shows who can sign together.

**What is lost without it.** The address is a hash. Without `k`, `n` and all `n` key hashes, the coins cannot be
spent, even with all `n` seeds. A seed restores only its own keys, not the other people's. After the first spend, the
policy can be read from the chain. Before that, a co-signer's copy is the only source. A backup needs both: the seed
(or wallet file) and the record.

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
| `pqmultisig_decode container` | `{version, network, branchid, address, k, n, inputs[{txid,vout,amount}], outputs[{address,amount,ismultisigchange}], fee, expiryheight, signers[{key,valid}], have, need, complete, amounts}` |
| `pqmultisig_sign container` W | `{container, added, have, need, complete}` |
| `pqmultisig_combine [container, …]` | `{container, have, need, complete}` |
| `pqmultisig_finalize container ( send )` | `{hex, txid, size, complete, sent}` |

Rules:
- Change always returns to the same `sqk…` address, as the last output. `newtx` locks the chosen coins in the wallet.
- `amounts` is `"checked"` when the node found every input in its own coin set with the same amount and script,
  `"unknown"` when it could not. A mismatch is an error.
- **`pqmultisig_sign` refuses unless `amounts` is `"checked"`.** ZIP-243 covers only the signed input's own amount.
  A dishonest creator could show false amounts in two sessions, collect one good signature from each, and burn the
  difference as a fee. This is the known BIP 143 fee attack. A client without a coin set (YEW) must fetch the coins
  from its server, and show a warning if it cannot.
- `sign` verifies each signature it makes before it returns it. It signs every input or none. It adds one signer
  record for each key of the policy it holds, up to `k` in all.
- `finalize` uses the `k` valid signers with the lowest positions and runs `VerifyScript` with
  `STANDARD_SCRIPT_VERIFY_FLAGS | GetVaultScriptFlags(tip + 1)`. `send` defaults to false.
- **Expiry.** The ordinary 40 blocks are too short for people. `expirydelta` defaults to 1,152 blocks (a day at 75
  seconds). `newtx` keeps the expiry below the next scheduled network upgrade, because signatures bind to a branch
  ID.
- `keysearch` (default 100) is how many co-signer keys, from `i = 0`, `import` derives on an unlocked wallet to find
  this wallet's own seat after a restore from seed. A key found this way is marked used.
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

Error texts (`RPC_INVALID_PARAMETER` unless noted):
`pqmultisig-k-out-of-range`, `pqmultisig-n-out-of-range`, `pqmultisig-k-not-relayable` (k above 5),
`pqmultisig-duplicate-key`, `pqmultisig-key-scheme` (not FN-DSA-512), `pqmultisig-key-invalid`,
`pqmultisig-record-mismatch`, `pqmultisig-unknown-policy`, `pqmultisig-container-malformed`,
`pqmultisig-container-version`, `pqmultisig-container-network`, `pqmultisig-container-shape`,
`pqmultisig-container-mismatch` (combine of different transactions), `pqmultisig-branch-changed`,
`pqmultisig-expired`, `pqmultisig-amount-mismatch`, `pqmultisig-amounts-unknown`, `pqmultisig-no-key`,
`pqmultisig-signature-invalid`, `pqmultisig-incomplete`, `pqmultisig-not-active`.

### 4.4 Partial-transaction container

**Options.** PCZT (ZIP 374): ycash-dd has no parser, and its transparent fields are for ECDSA. PSBT: absent. A raw
transaction with half-filled scriptSigs: carries no amounts, and cannot tell `k` signatures from fewer. **Chosen:** a
small format of our own, simple enough for a C++ and a Rust reader. Given up: hardware wallets that read PCZT.

Text form: standard base64 with padding, no line breaks. Binary form, integers little-endian:

```
magic      4   "YPMT"
version    1   0x01
network    1   0 main, 1 test (both testnets), 2 regtest
branchId   4   the branch ID the signatures use
tx         compactSize ‖ bytes    the v4 transaction, every scriptSig empty
policy     compactSize ‖ bytes    section 3.2; every input spends its output
amounts    8 × (number of inputs)
m          1   number of signer records, 0..16
signer     m times: keyIndex:1 (0-based) ‖ publicKey:897 ‖ one signature of 667 bytes per input
checksum   32  SHA256 of all the bytes above
```

A reader checks in this order and stops at the first failure. It checks sizes before it allocates memory.

| # | It refuses | Error |
|---|---|---|
| 0 | More than 1,398,104 characters, before anything is decoded; then more than **1,048,576 bytes** decoded | `pqmultisig-container-malformed` |
| 1 | Text that is not canonical base64 (encoding the bytes again must give the same text); a wrong magic | `pqmultisig-container-malformed` |
| 2 | A version other than 1 | `pqmultisig-container-version` |
| 3 | A wrong checksum, or fewer bytes than the fixed parts need | `pqmultisig-container-malformed` |
| 4 | A network other than the reader's | `pqmultisig-container-network` |
| 5 | A `tx` length that is not minimal or goes past the end | `pqmultisig-container-malformed` |
| 6 | **Any fault inside the `tx` bytes**: not a v4 transaction of the Sapling version group; a JoinSplit, Sapling or Yugen part, or a value balance other than 0; a non-empty scriptSig; no input; an output other than P2PKH, P2SH, `TX_PQPKH` or `TX_PQMULTISIG`; an output value out of range; bytes missing or left over | `pqmultisig-container-shape` |
| 7 | A bad policy; an amount out of range, or a sum of amounts out of range or below the sum of the outputs; more than 16 signer records; signer indexes not strictly ascending or not below `n`; a key that does not match its slot; bytes missing or left over | `pqmultisig-container-malformed` |

"Out of range" is below 0 or above 21,000,000 YEC. `TX_PQPKH` means every scheme of `pq::IsPlainScheme`. A signature is **not**
a reason to refuse: a record is valid if every one of its signatures ends in `0x01` and verifies, and `decode` reports
`valid` for each. Whether the branch ID is the next block's (`pqmultisig-branch-changed`), whether the transaction has
expired (`pqmultisig-expired`) and whether the coins exist need a node's state, so the vectors do not cover them. The size
bound has no row either, because of its size: `scripts/pq_multisig.py check` builds a container at the bound and one byte above.

Combining is a union of signer records. All bytes from `magic` to `amounts` must be equal in all of them, which is
checked first (`pqmultisig-container-mismatch`). An invalid signer record is an error that names its key
(`pqmultisig-signature-invalid`). If several inputs hold different valid records for
one key, the record with the smallest bytes is kept (compared as unsigned bytes over the whole record). So the order of
the inputs never changes the result. A union above the size bound is refused with `pqmultisig-container-malformed`.

**Sizes** (computed, two outputs). A full 2-of-3 with one input is 3,439 bytes. With `k` signers, the largest is 2-of-16 with
100 inputs: 140,776 bytes, or 187,704 characters of base64. So a file or a paste always works, and one QR code does not.
More than `k` people may sign, and each adds `898 + 667 × inputs` bytes:

| Set, with the most inputs of 3.4 | `k` signers | All 16 signers |
|---|---|---|
| 5-of-16, 40 inputs | 140,530 | 443,888 |
| 3-of-16, 66 inputs | 138,674 | 722,634 |
| 2-of-16, 96 inputs | 135,244 | 1,044,264 |
| 2-of-16, 100 inputs (the wallet limit) | 140,776 | **1,087,148**, above the bound |

**Why the bound is 1,048,576 bytes.** A container is hostile input: a reader must know the most memory it can need before
it decodes. 1 MiB holds every payment a wallet can make with its `k` signers seven times over, and all 16 signers up to 96
inputs. With 97 to 100 inputs it holds 15 signer records, where 1 or 2 are needed. The text limit alone is not
enough: 1,398,104 characters can also hold 1,048,577 or 1,048,578 bytes.

### 4.5 Screens

They must show, before signing: every output and amount, the fee, which output is
change, who has signed, and `amounts` when it is not `"checked"`.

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
