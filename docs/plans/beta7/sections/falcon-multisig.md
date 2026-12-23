# Falcon multisig (MS)

A Falcon multisig address is an ordinary Ycash address whose coins move only when `k` of `n` people sign.
Every signature is FN-DSA-512 (Falcon, scheme `0x02`). It covers plain YEC only. It is part of PQREADY, so it
applies from height 510,400 on the fast testnet, and it sets no mainnet height.

Code was read at `origin/upgrade/pqready`: ycash6 `70063b524`, ycash-dd `4f25f8fb5`, kogany `a3fae43dd`,
zakura-common-ycash `55d7c3c4`, yew `82d84bd`. Paths without a repository name are ycash6. "Computed" means
arithmetic from cited constants. "Measured" means a number from a committed measurement. Nothing was built or run
for this section except two small scripts that computed sizes and address versions.

## 1. Result in short

| Question | Answer |
|---|---|
| Mechanism | One new opcode, `OP_CHECKPQMULTISIG` = `0xc3`, in a fixed 35-byte output |
| Output | `20 <policyHash:32> 52 c3` |
| Largest set, relay | `k` from 1 to 5, `n` up to 16 (5-of-16: 8,392-byte scriptSig, limit 9,000) |
| Largest set, consensus | `k` up to 6, `n` up to 16 (6-of-16: 9,967 bytes, limit 10,000) |
| What wallets may create | `2 <= n <= 16`, `1 <= k <= 5`. `k = 6` is refused, because no node would relay the spend |
| Address | `sqk…` (main), `tqk…` (test), `rqk…` (regtest), 53 characters |
| Exchange between signers | Each person gives an ordinary `sqf…` address. That address already is the key hash |
| Not in beta7 | YED at a multisig address, vault owners, coinbase payouts, Yugen bundle deposits, shared signatures on multisig inputs |

## 2. Choice of mechanism

**What exists today.**
- `OP_CHECKPQSIG` (0xc2) may execute once per script evaluation (`src/script/interpreter.cpp:1083-1086`, spec R-B1).
- ECDSA multisig exists: `createmultisig` (`src/rpc/misc.cpp:446`), `addmultisigaddress`
  (`src/wallet/rpcwallet.cpp:2091`), and `signrawtransaction`, which merges partial signatures
  (`src/script/sign.cpp`, `CombineMultisig`). It is P2SH with secp256k1 keys and cannot hold a Falcon key.
- There is no PSBT and no PCZT in the node: a search of `src/` outside `src/rust` and `src/yugen` finds neither.

**Options, cheapest rung first.**

| Rung | Option | Works? |
|---|---|---|
| Template | Today's opcodes only | No. One executed `OP_CHECKPQSIG` per evaluation. Also, a P2SH wrapper with 0xc2 counts 20 sigops against a limit of 15 (`src/policy/policy.cpp:360-363`), and P2SH uses a 20-byte hash (section 3.2) |
| Counted check | Raise the cap to `k`, and write `<h1> 2 CHECKPQSIG … ADD … k NUMEQUAL` | Not enough alone. The output would list all `n` key hashes, about 36 bytes each, so there is no short address. A short address needs a second rule: a 32-byte pay-to-script-hash. That is two consensus rules, and the cap changes for **every** script, which reopens R-B1 |
| Counted check | Zcash's `OP_CHECKPQSIGADD` with a revealed body | Same problem, plus size: a 897-byte Falcon key does not fit in one 520-byte element. Zcash's Bonsai key is 40 bytes, so it does fit there |
| **Opcode** | One opcode that reads the policy, the keys and the signatures | **Chosen.** One rule, one new output shape. No existing script changes meaning. R-B1 stays |
| Existing opcode, new "scheme number" | `0xc2` with a scheme byte that means multisig | Rejected. The coinbase rule, the YED module, vault templates and Yugen deposits all accept `20 <32> OP_n c2` (`src/main.cpp:857`, `src/yellowback/script.cpp:122`, `src/primitives/yugen.h:222`). Multisig would leak into each of them |
| Transaction field | A new input type | Not needed |

**Four-part check** (AGENTS.md rule 4). DigiByte does k-of-n in `ref/digibyte/src/script/interpreter.cpp:1252` with
Tapscript's `OP_CHECKSIGADD`. The Ycash equivalent is `OP_CHECKPQSIG`, which lacks Tapscript, a revealed-script commitment and
more than one check per script. So the adaptation is one opcode that checks a whole k-of-n against a 32-byte
commitment. Rung: opcode; a template cannot do it, for the reasons in the table.

**Given up:** nested policies, time-locked recovery paths, mixing Falcon with other schemes, `k` above 5.

### 2.1 What Zcash does, checked in the released code

Read in `zakura@v1.10.2` (`7df154a`), `zakura@v1.11.0` (`5f14163`), and the crate both lock,
`zakura-zcash-script` 0.0.4 (`src/pq.rs`). Compared with ZIP 273 and ZIP 48.

| Topic | ZIP text | Released code | Same? |
|---|---|---|---|
| `OP_CHECKPQSIGADD` (0xbc) | `(sig n pk -- n')`; empty signature adds 0 | `run_on_stack`, `SigAdd` | Yes |
| A wrong non-empty signature | The spend is invalid, never "false" | `charge_and_check` returns `PqNullFail` | Yes |
| Checks per input | `min(floor(L / 7,812), 20)` | `CheckBudget::new`, `MAX_INPUT_CHECKS = 20` | Yes |
| Input script, consensus | 170 KiB | `MAX_INPUT_SCRIPT_BYTES` | Yes |
| Input script, relay | 163 KiB, recommended | `MAX_STANDARD_PQ_SCRIPTSIG_SIZE`, `crates/zakura-script/src/standard.rs:33-35` | Yes |
| Whole transaction, relay | 320,000 bytes, recommended | A setting, `mempool.max_transaction_bytes` (`crates/zakurad/src/components/mempool/config.rs:28,137`). An operator can change it | Yes, by default only |
| Number of keys | ZIP 48: 2 to 20. ZIP 273: up to 200 by operation count | `threshold.rs`: builds 2 to 20, recognises up to 200. (File read in the Common 8.0.0-alpha.3 checkout. Zakura v1.10.2 locks `zakura-transparent` 7.0.0, which was not opened: UNVERIFIED there) | Yes |
| One signature for several inputs | ZIP 273 lists it as a non-requirement | v1.11.0 adds it behind NU9, **and allows it for k-of-n** (`crates/zakura-consensus/src/transaction/tests/shared_pq.rs`, `threshold_shared_spends_verify_and_count_their_first_script`) | **Differs**: the code is ahead of the ZIP |

One more fact: relay accepted only 15 checks per input until PR #2942 raised it to 20 (v1.10.2 `CHANGELOG.md`).
So "consensus allows it" and "relay carries it" did differ in practice there. This is why wallets here refuse `k = 6`.

**Taken from Zcash:** a wrong signature is an error, keys are sorted, duplicates are refused, verification work is
bounded by bytes, 160-bit hashes are avoided, and the policy must be backed up. **Not taken:** empty slots for keys
that do not sign, and a general revealed script.

## 3. Contract

**`docs/plans/yellowback-pq-multisig-spec.md` (MS-1) is the contract; where this section differs, that file wins.** Everything in this section is frozen when MS-1 merges. The other packages build against it.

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
it also keeps out the marker that the shared-signatures section may add.

New errors go after `SCRIPT_ERR_PQ_SHARED`, before `SCRIPT_ERR_ERROR_COUNT` (`src/script/script_error.h:67`), with these
texts (IN-2a adds them):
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
  00-integration.md §2.2). Below it a spend is refused with `pq-multisig-not-yet`, score 0. Blocks never ask for `H_U`.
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

Computed with the functions of `scripts/pq_addr_prefix.py`. All three are proved for every hash, and none overlaps
an existing family or Bonsai's planned `sqb`/`ybb`. `m` was not used, because D-9 names it as free for ML-DSA.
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

1. `pq_multisig_static.json`, format `ycash-pq-multisig-static-1`, made by MS-1. It has `policies`
   (`k`, `n`, `keyhashes` as supplied, `policy`, `policyhash`, `script`, three addresses, `scriptsig_size`),
   `invalid_policies` (`reason`), `invalid_addresses` (`ybk` form, wrong length, bad checksum, next version up),
   and `containers` (section 4.4: valid and invalid, with the RPC error).
2. `pq_multisig_spends.json`, format `ycash-pq-multisig-spends-1`, made by MS-2 with `pq::SignWithEntropy`. Each row
   has `name`, `tx`, `nIn`, `amount`, `branchId`, `scriptPubKey`, `scriptSig`, `flags`, `result` (`OK` or the error
   name), and for valid rows the `keys`, `entropy` and `sighash`. The node's test writes the transactions, but the verdicts are not its own: MS-1's Python
   model evaluates every row and must give the same result and error name.

Both are byte-identical in every repository that uses them. Required spend rows:
- **Accepted:** 1-of-1, 1-of-2, 2-of-2, 2-of-3 with each signer pair, 3-of-5, 5-of-16, and 6-of-16 (consensus
  accepts, relay refuses).
- **Rejected:** `k - 1` signers; one signer twice; signers in the wrong order; a key outside the policy; a changed
  policy byte; `k = 0`; `k > n`; `n = 17`; unsorted hashes; duplicate hashes; a policy one byte too long or short;
  each wrong chunk size; hashtypes `0x02`, `0x03`, `0x81`, `0x00`; a signature by the right key for another input,
  amount, output, sequence or branch ID; a single-key signature reused here; schemes 1 and 3; Falcon off; PQ off;
  `0xc3` twice; `0xc3` with `0xc2` in one script.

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
any other post-quantum coins, with the hint to use another address for payments. `pqmultisig_list` does not count them. MS-6a tests it.

**Two seats, one person.** Nobody can detect that one person entered two addresses. The joining screen says so.

**Co-signer keys have a derivation label of their own**, the same in the node and in YEW (clients section, C-5): HKDF label
`"Ycash PQ multisig key"`, index `i = 0, 1, …`. An index range of today's derivation was the first choice, but yew already uses
indexes from `0x80000000` for change and imported keys. A key used only inside a policy leaves no trace on the chain before the
first spend, so the ordinary restore scan would miss it; with its own label a restore simply derives the first keys.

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
yewd serves its users through the YEW core.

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
  from its server and check their txids, and **refuse to sign if it cannot**.
- `sign` verifies each signature it makes before it returns it. It signs every input or none. It adds one signer
  record for each key of the policy it holds that has no valid record yet, and replaces its own invalid one. More than `k` may sign.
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
  "maxn": 16}` (00-integration.md §2.5). `h` is the first height where PQREADY and Falcon are both active, `u` the first-use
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

A reader refuses: a wrong magic, version or checksum; trailing bytes; a non-minimal compactSize; a transaction that
is not v4 Sapling, or has a JoinSplit, Sapling or Yugen part, or a non-empty scriptSig, or no input; an output other
than P2PKH, P2SH, `TX_PQPKH` or `TX_PQMULTISIG`; a bad policy; signer indexes not strictly ascending or not below
`n`; a key that does not match its slot; an amount out of range. It checks sizes before it allocates memory.

Combining is a union of signer records. All bytes from `magic` to `amounts` must be equal. An invalid signer record
is an error that names its key. If two inputs give different valid records for one key, the first is kept.

Sizes (computed): a full 2-of-3 with one input and two outputs is 3,439 bytes. The largest, 5-of-16 with 40 inputs,
is 140,530 bytes, or 187,376 characters of base64. So a file or a paste always works, and one QR code does not.

### 4.5 Screens

The clients section designs them. They must show, before signing: every output and amount, the fee, which output is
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

**Rules for this work.** (1) No deterministic nonce, and no RPC that accepts entropy. (2) `pqmultisig_sign` verifies
before it returns: YEW does this today, the node's `CPQKey::Sign` does not (`src/pqkey.cpp:37-44`). (3) No replacement
Falcon signer without a review of its floating-point behaviour. (4) Side channels are outside this section.

**Malleability.** A signer can always make a new valid signature, which changes the txid until the transaction
confirms. So can the owner of a single-key coin. Documents must tell people not to build on an unconfirmed multisig
spend.

## 7. Files shared with other sections

**Superseded by 00-integration.md §6.** The foundation packages (IN) make every hook in the shared files, so MS, SS and BZ need no
merge order. MS fills its own new files and sets `PQMultisigBuilt()`. The table stays as the list of places where MS needs a hook;
each "Owns files" line in section 8 is narrowed by 00-integration.md §6.2 to §6.4. The common-fork pin in kogany belongs to IN-7a and IN-10.

"SS" is the shared-signatures section. "BZ" is Bonsai.

| File (ycash6 and ycash-dd) | MS change | SS / BZ change expected | Split |
|---|---|---|---|
| `src/script/interpreter.cpp` | One `case` after `OP_CHECKPQSIG`; the logic is in the new `src/script/pqmultisig.cpp` | SS: `VerifyScript`, sighash. BZ: the scheme check inside `OP_CHECKPQSIG` | SS, BZ, MS |
| `src/script/script_error.{h,cpp}` | Four errors after `PQ_COUNT` | More errors | Append in merge order |
| `src/script/script.{h,cpp}` | Opcode, name, index type | BZ: `OP_3` in the index match | MS-3 orders with BZ |
| `src/script/standard.{h,cpp}` | `TX_PQMULTISIG`, new destination | BZ: scheme 3 match | Different functions |
| `src/policy/policy.{h,cpp}` | Hooks in `IsStandardTx`, `AreInputsStandard`, dust, sigops | SS: empty scriptSig, sigops per group | SS, BZ, MS |
| `src/key_io.{h,cpp}` | `sqk` family beside the scheme map | BZ: a row in the scheme map | Different blocks |
| `src/script/sign.cpp`, `src/main.cpp` | `case` labels only in `sign.cpp`; nothing in `main.cpp` | SS: `main.cpp` | No clash |
| `src/wallet/rpcwallet.cpp` | Pay-to hooks | SS: spending, fees | no MS package edits it |
| `src/Makefile.am`, `src/Makefile.test.include` | New files | New files | Rebase |
| zakura-common-ycash `crates/zcash_script/src/{vault,interpreter}.rs` | Opcode, errors | SS: none. BZ: same files | BZ, MS |
| kogany `crates/zakura-consensus/src/transaction/check/ycash_standard.rs` | Kind, sigops, dust | SS, BZ and a maintenance package: same file | Maintenance, SS, BZ, MS |
| kogany `Cargo.toml`, `Cargo.lock` | Pin of the common fork | BZ: the same pin. SS: no common-fork change | One pin commit for BZ and MS, or each moves it in merge order |

All MS logic is in new files. No feature needs another one to work.

Error codes are matched by **name**, never by number, so their order in the enum does not matter.

`rpcversion` 15 is bumped once, by IN-1, IN-3 and IN-6. The text they must include:
"`pqmultisig_*` RPCs, `getblockchaininfo.pqfeatures.multisig`, `sqk…`/`tqk…`/`rqk…` addresses, script type and pool for multisig".

## 8. Work packages

```
MS-1 ──┬── MS-2 with MS-7a (the opcode, both C++ lines) ──┬── MS-3 ──┬── MS-5 ──┐
       │                                                  │          ├── MS-6a ─┴── MS-6b ─────────┐
       │                                                  └── MS-7b ─┴── MS-8a, MS-8b ── MS-8c ──┤
       └── MS-4 (common fork) ── MS-9 (kogany) ──────────────────────────────────────────────────┴── MS-10
```

### MS-1: Specification, reference model and static vectors
- Repo / base branch / worktree and branch name: workspace / `upgrade/pqready` / `wt/b7-ms-spec`, `b7/ms-spec`
- Goal: freeze section 3 and section 4.4 as normative text, with a Python model that every line is checked against.
- Depends on: none / Can run beside: all.
- Owns files: `docs/plans/yellowback-pq-multisig-spec.md` (new), `scripts/pq_multisig.py` (new),
  `scripts/data/pq_multisig_static.json` (new). The rows of `docs/mapping.md` and the amendment of the quantum spec are SS-14's.
  It does **not** edit `scripts/pq_addr_prefix.py`, which Bonsai edits; it imports it.
- Contract used or provided: provides sections 3 and 4.4, and `pq_multisig_static.json`.
- Steps:
  1. Copy sections 3, 4 and 5 into the spec file.
  2. Write `pq_multisig.py`, standard library only, with `prove` (prefixes, overlap with every family, `sqb`/`ybb`
     included; take Bonsai's three versions from 00-integration.md §2.6, so that neither package waits for the other),
     `sizes` (the table of 3.4), `vectors`, `check`, **`evaluate(tx, nIn, spent, flags)`**, which follows the table of 3.3 step by step
     and returns the error name, and **`sign`**. For Falcon it uses ycash6's `qa/rpc-tests/test_framework/pq.py`, given by path.
  3. Generate the static vectors, containers with valid and invalid signatures included.
- Acceptance criteria:
  - `scripts/pq_multisig.py prove` exits 0 and prints the three versions of 3.7.
  - `scripts/pq_multisig.py check` reproduces the file byte for byte, and the worked example of 3.8.
  - `sizes` prints 8,392 for 5-of-16 and 9,967 for 6-of-16.
  - `evaluate` accepts a 2-of-3 that `sign` made, and gives the named error for each "Rejected" row of 3.9 that needs no node.
  - Rejected by the model: every `invalid_*` row, including a `ybk…` string.
- Reviews: two, because the text is consensus.
- Risks / traps: once an address is public the letter cannot change (MS-OD-1, ruled: `k`).

### MS-2: ycash6, the opcode
- Repo / base branch / worktree and branch name: ycash6 / `upgrade/pqready` / `wt/b7-ms-op-y6`, `b7/ms-op`
- Goal: evaluate `OP_CHECKPQMULTISIG` exactly as section 3.3, and produce the spend vectors.
- Depends on: MS-1, IN-2a. **Full twin: MS-7a** (it adds the manifest rows of the two vector files on both lines) / Can run beside: MS-4, MS-5, SS-1, BZ-2, IN-2b.
- Owns files: `src/script/pqmultisig.{h,cpp}` and `src/test/pq_multisig_tests.cpp` (stubs from IN-2a),
  `src/test/data/pq_multisig_spends.json` and `pq_multisig_static.json` (new), `src/fuzzing/PQMultisig/` (new).
  The hooks of steps 2 and 3 are made by IN-2a (IN-4a on ycash-dd): check them, do not edit those files.
- Contract used or provided: provides `pq_multisig_spends.json` (with one two-fault row for each neighbouring pair of evaluation steps) and
  `ParsePQMultisigPolicy`, `PQMultisigPolicyHash`, `EvalPQMultisig(stack, script, flags, checker, branchId, serror)`.
- Steps:
  1. Write the parser, the hash and `EvalPQMultisig` in the new file.
  2. Add `case OP_CHECKPQMULTISIG` after the `OP_CHECKPQSIG` case (`interpreter.cpp:1076-1163`). It does steps 0 and 1 (`nPQSigCount`, line 289),
     then calls `EvalPQMultisig`.
  3. Add the new file beside `interpreter.cpp` in `libbitcoin_script_a_SOURCES` (`src/Makefile.am:629`), which
     `libzcash_script` includes. On ycash-dd there are two lists (`src/Makefile.am:518` and `:698`).
  4. Write the tests with a vector writer switched on by an environment variable, as `PQ_VECTORS_WRITE` does today.
  5. Write the four-part check in the PR.
- Acceptance criteria:
  - `src/test/test_bitcoin --run_test=pq_multisig_tests` passes, replays every row, and regenerates the file exactly.
  - Every "Rejected" row of 3.9 fails with its named error. `scripts/pq_multisig.py evaluate` gives the same result and error for every row.
  - With `SCRIPT_VERIFY_PQ` off, `0xc3` is `SCRIPT_ERR_BAD_OPCODE`. An unexecuted `0xc3` passes as before.
  - A counting checker proves that a bad first signature causes one verification, and that a policy error causes none.
  - `script_tests`, `pq_script_tests` and `pq_sigcache_tests` pass with no edit.
- Reviews: consensus. Two independent, plus the four-part check.
- Risks / traps: `GetSigOpCount` must not see `0xc3`. `EvalPQMultisig` must pass the script being evaluated as
  scriptCode, not a rebuilt one. Copy stack items before popping them.

### MS-3: ycash6, standardness, address and display
- Repo / base branch / worktree and branch name: ycash6 / `upgrade/pqready` / `wt/b7-ms-pol-y6`, `b7/ms-policy`
- Goal: relay, address, index and RPC display of section 3.6 and 3.7.
- Depends on: MS-2, IN-2b / Can run beside: SS-2, SS-3, BZ-3.
- Owns files: `src/policy/pqmultisigpolicy.{h,cpp}`, `src/test/pq_multisig_policy_tests.cpp`, `qa/rpc-tests/pq_multisig_policy.py` (stubs from IN-2a). **All other files are
  edited by IN-2a, IN-2b and IN-8**, which make the types, visitors, index, pool and record of the steps below; MS-3 fills the policy,
  switches the feature on and proves the criteria.
- The full list of places: `src/script/standard.{h,cpp}`, `src/script/script.{h,cpp}` (index part, `CPQMultisigID` beside
  `CPQKeyID` at `script.h:670`), `src/policy/policy.{h,cpp}`, `src/key_io.{h,cpp}`, `src/keystore.cpp`,
  `src/script/{ismine,sign}.cpp` (`case` labels), `src/valuepools.cpp`, `src/init.cpp`, `src/rpc/misc.cpp`,
  `src/rpc/{rawtransaction,mining,blockchain}.cpp`, `src/wallet/{wallet,rpcwallet}.cpp` (visitor arms only).
- Contract used or provided: provides `TX_PQMULTISIG`, `CPQMultisigID`, `PQMultisigSpendInputSize(k, n)`,
  `GetScriptForPQMultisig(id)`, index type `P2PQMULTISIG` (value **5** here, **4** on ycash-dd).
- Steps:
  1. Add the Solver match after `TX_PQPKH` (`standard.cpp:151`), the name, the -1, the destination and the visitor.
  2. Policy: the output gate (`policy.cpp:168`), `PQScriptScheme` returns 2 (`:412`), the input branch (`:281-291`),
     dust (`:187`, `:393`), sigops (`:439`, `:451`).
  3. Encode and decode the three versions. Compiler errors list the visitors (`key_io.cpp:617,660`,
     `keystore.cpp:26`, `wallet.cpp:8916`, `rpcwallet.cpp:889`, `misc.cpp:167`).
  4. Address index: `GetType` and `AddressHash` (`script.cpp:277-315`, key `Hash160(0x02 ‖ policyHash)`),
     `getIndexKey` and `getAddressFromIndex` (`misc.cpp:611-655`), `SpentInfoDestination` (`rawtransaction.cpp:232`).
  5. Add the pool class `PQ_MULTISIG` (`valuepools.h:40`, `valuepools.cpp:205-235`) and the id `pq_multisig`. 
     Check the `pqfeatures.multisig` entry of `getblockchaininfo` (made by IN-1).
  6. Refuse `sqk…` in `-mineraddress` and `getcoinbasetemplatefor` with
     "a multisig address cannot receive a coinbase".
- Acceptance criteria:
  - A regtest test mines, relays and spends 2-of-3 and 5-of-16, and finds both through `getaddressutxos`.
  - Rejected by relay, accepted in a mined block: 6-of-16, and 2-of-3 with one extra push.
  - Rejected by relay: an output of 2,540 zat (2,541 is accepted); an output before Falcon is active; a P2SH wrapper;
    41 inputs of 5-of-16.
  - Rejected by consensus: a coinbase output to `sqk…` from step 2; a YED transfer to the script, after the Falcon
    height, with `bad-yed-holder`; a Yugen bundle deposit from it.
  - `getblocktemplate` reports `20k` sigops for the spend. After a reorganisation the template at `H_U - 1` holds no multisig spend.
  - The pool totals still add up, and a wallet or index made by 6.25.0-beta6 opens without a reindex.
- Reviews: two independent (the files are on the consensus path list).
- Risks / traps: this package touches many files for small hooks, so merge it quickly. Every `std::get<CPQKeyID>`
  without a check would throw on the new type; the four in `src/` are `init.cpp:2017`, `policy.cpp:408,417`,
  `wallet.cpp:7545` (plus RPC uses). An index built before beta7 is completed by IN-12 at the first start. The pool totals are stored per block in a versioned record,
  and today's reader accepts version 1 only (`valuepools.h:80-83`). IN-2b writes version 1 while the new amounts are 0 and
  version 2 otherwise, and reads both. After the first multisig output an older binary cannot read the file: say so in the release notes. `AreInputsStandard` returns early for some P2SH inputs
  (`policy.cpp:363`), so a multisig input after one is not shape-checked there (the clean-stack flag of the mempool script check still refuses
  extra pushes); the sigop count must therefore not assume a well-formed scriptSig.

### MS-4: Common fork, the opcode in Rust
- Repo / base branch / worktree and branch name: zakura-common-ycash / `upgrade/pqready` / `wt/b7-ms-common`,
  `b7/ms-op`
- Goal: the same evaluation in the Rust interpreter.
- Depends on: MS-1 and IN-5 (itself on ZS-2, Common 5.4.0) to start, MS-2's vectors to finish / Can run beside: MS-2, MS-3, MS-5.
- Owns files: `crates/zcash_script/src/pq_multisig.rs` (stub from IN-5) and its tests. IN-5 makes the hooks in `vault.rs`
  (enum `VaultOp`, `decode`, `flag`, `name`, `pq_sig_op_count`), `interpreter.rs` (errors) and `lib.rs`.
- Contract used or provided: provides `pq_multisig::{parse_policy, policy_hash}` and four errors.
- Steps: 1. Port section 3.3 step by step. 2. Use the shared `pq_sig_count` (`vault.rs:295-299`). 3. Reuse
  `check_pq_sig` for each signer. 4. Replay both vector files.
- Acceptance criteria:
  - `cargo test -p zakura-zcash-script --features ycash` replays every row with the same error as ycash6.
  - Refused without the flags, with the same error as today: `0xc3` with `Pq` off (bad opcode), and with Falcon off (`PqScheme`).
  - With the `ycash` feature off, the crate's behaviour and tests are unchanged.
- Reviews: consensus. Two independent, plus the four-part check.
- Risks / traps: `Bad::Unknown(0xc3)` must keep failing without the flag. Upstream's own `0xba` to `0xbc` opcodes mean
  something else; never map them.

### MS-5: ycash6, container and stateless RPCs
- Repo / base branch / worktree and branch name: ycash6 / `upgrade/pqready` / `wt/b7-ms-tx-y6`, `b7/ms-container`
- Goal: section 4.2 and 4.4, and the RPCs `create`, `decode`, `combine`, `finalize`.
- Depends on: MS-1 and IN-2a to start; MS-2 and MS-3 to finish / Can run beside: MS-2, MS-3, MS-4, MS-6a.
- Owns files: `src/pqmultisig_tx.{h,cpp}`, `src/rpc/pqmultisig.cpp`,
  `src/test/pq_multisig_container_tests.cpp` (stubs from IN-2a), `src/fuzzing/PQMultisigContainer/` (new),
  `doc/pq-multisig.md` (new). The rows in `src/rpc/register.h`, `src/rpc/common.h` and the Makefiles come from IN-2a.
- Contract used or provided: provides the codec to MS-6b and the reference bytes to YecWallet and YEW.
- Steps: 1. Codec with size checks before allocation. 2. The four RPCs. 3. Amount check against the coin set and the
  mempool. 4. `finalize` runs `VerifyScript` before it answers. 5. User document with a full 2-of-3 example. It says that large containers go through `ycash-cli -stdin`, because a system may limit one argument.
- Acceptance criteria:
  - All `containers` rows of the static file decode or fail with the named error, in the specification's order.
  - Own tests for the text bound (2,796,204 characters, 2 MiB decoded), the limit of 16 records and the sums that would overflow 64 bits.
  - `finalize` uses the k valid records with the lowest key index and ignores invalid ones. Policy sigops of a spend: 20k.
  - Refused as `-shape`: nLockTime other than 0, a sequence other than 0xffffffff, a duplicate outpoint, no outputs, an expiry of 500,000,000 or more.
  - Combine gives the same bytes for every order of the inputs.
  - Rejected: another transaction, another branch ID, a tampered amount, a tampered signature, a transaction with a
    Sapling output, a file with trailing bytes, an expired transaction.
  - The fuzz target runs clean on its starting corpus.
- Reviews: one code review and one security review (it parses files from other people).
- Risks / traps: never trust an amount from a container without saying so in the result.

### MS-6a: ycash6, wallet: policies and keys
- Repo / base branch / worktree and branch name: ycash6 / `upgrade/pqready` / `wt/b7-ms-wal-y6`, `b7/ms-wallet`
- Goal: save policies, watch their coins, make co-signer keys, export and restore, and pay to `sqk…` from every send RPC.
- Depends on: MS-3, IN-8 / Can run beside: MS-5, MS-7b, MS-9, SS-4, BZ-4.
- Owns files: `src/wallet/pqmultisig.{h,cpp}`, `src/wallet/rpcpqmultisig.cpp`, `qa/rpc-tests/pq_multisig_wallet.py` (stubs from IN-2a).
- Contract used or provided: section 4.1 to 4.3. Wallet record `("pqmultisig", policyHash)` with the policy, label and birth
  height. **Co-signer keys are stored as `pqkey2` / `cpqkey2` with role 1** (00-integration.md §2.6), never as `pqkey`. Provides
  `ExportPQMultisig` and `ImportPQMultisig`, which IN-8's hooks in `z_exportwallet` and `z_importwallet` call.
- Steps:
  1. The record, load, and `pqmultisig_import`: `AddWatchOnly(script)`, move the co-signer counter past each held co-signer key,
     `keysearch`, rescan.
  2. `pqmultisig_newkey`, `pqmultisig_getkey`, `pqmultisig_list`. Co-signer keys are derived with the label of their own (specification 4.1, six vectors) and have a counter of their own from 0.
  3. Check what IN-8 made: `EnsurePQRecipientPayable` (`rpcwallet.cpp:186`), `EnsurePQAmountNotDust` and the `z_sendmany` recipient
     path (`:7679`) know the new destination. The atomic-swap RPC uses the same helper (`src/rpc/atomicswap.cpp:661`).
  4. The export and import text of the policies and co-signer keys.
  5. Coins paid to the `sqf…` address of a co-signer key: shown and spendable, as section 4.1 says.
- Acceptance criteria:
  - Regtest: three wallets make the same `sqk…` address and fund it from `z_sendmany`, `sendtoaddress` and `z_mergetoaddress`; each lists the balance.
  - Restore from seed plus record finds the balance and the wallet's seat. Seed alone shows no balance, and the document says so. Export, import into an empty wallet: same policies, same keys.
  - 6.25.0-beta6 opens the wallet file without losing the records, and its next receive address is unchanged.
  - Spendable balance RPCs do not change when a policy is imported. A coin sent to a co-signer key's `sqf…` address appears in the spendable balance and can be spent.
  - Rejected: a record whose address does not match; a second import with another `k`; paying `sqk…` before `H_U`; YED or a vault RPC naming `sqk…`.
- Reviews: two (one on the wallet file and key handling).
- Risks / traps: **co-signer indexes must not reach the ordinary counter.** `NotePQIndex` (`wallet.cpp:1093`),
  `SeedPQIssued` and `PQIssued` take "one past the highest index held". A co-signer key counted there would skip receive
  keys, and beta6 would do the same after a downgrade. The record role of IN-8 prevents both; test it here. An encrypted locked
  wallet cannot run `keysearch`; say so in the result, do not fail silently.

### MS-6b: ycash6, wallet: build and sign
- Repo / base branch / worktree and branch name: ycash6 / `upgrade/pqready` / `wt/b7-ms-sign-y6`, `b7/ms-sign`
- Goal: `pqmultisig_newtx` and `pqmultisig_sign`, and the whole way from funding to a mined spend.
- Depends on: MS-5, MS-6a / Can run beside: MS-7b, MS-8a, MS-8b, MS-9, SS-4, BZ-4.
- Owns files: `src/wallet/rpcpqmultisig.cpp` (after MS-6a), `src/wallet/pqmultisigspend.{h,cpp}` (stub from IN-2a), `qa/rpc-tests/pq_multisig_sign.py` (stub from IN-2a).
- Contract used or provided: section 4.3 and 4.4.
- Steps: 1. `newtx`: coin choice, fee with the real `k` and `n`, change, expiry (`expirydelta` 4 to 34,560), nLockTime 0, final sequences, at most 100 inputs (`too-many-inputs`), locks and their end as specification 4.3 says. 2. `sign`: the amount check first, then each key of the policy the wallet holds, verified before it is returned. 3. The three-wallet test.
- Acceptance criteria:
  - The three-node test of MS-6a goes on: each pair of wallets can spend. Built with `k = 5`, `n = 16`, the size equals the table of 3.4.
  - Rejected: one signer alone (`pqmultisig-incomplete`); `k = 6` at `create`; signing with a false amount; signing after a branch change; an expired container; a locked wallet.
- Reviews: two (one on key handling).
- Risks / traps: never sign what was not shown: the outputs come from the transaction, not from text beside it. **Never sign unless `amounts` is "checked"**: a signature commits to the amount of its own input only, so false amounts across two sessions could hide a fee.

### MS-7a and MS-7b: ycash-dd, opcode and policy
- Repo / base branch / worktree and branch name: ycash-dd / `upgrade/pqready` / `wt/b7-ms-op-dd`, `b7/ms-op`; then
  `wt/b7-ms-pol-dd`, `b7/ms-policy`
- Goal: port MS-2, then MS-3.
- Depends on: 7a on MS-1 and IN-4a, with MS-2's branch as the source: **full twin of MS-2**; 7b on 7a, MS-3 and IN-4b / Can run beside: MS-6a, MS-6b, MS-9, SS-6, SS-7.
- Owns files: the ycash-dd copies of the MS-2 and MS-3 files; 7a also the manifest rows of the two vector files, with MS-2. The new files must be byte-identical to ycash6's, except
  where the checker's constructor differs.
- Contract used or provided: the same. Differences to keep: index type value 4 (`P2PQPKH` is 3,
  `src/script/script.h:615`); `CPQKeyID` is in `src/script/standard.h`; dust uses `::minRelayTxFee`
  (`src/policy/policy.cpp:156`); no Yugen; no librustzcash destination visitors.
- Steps: hook at `src/script/interpreter.cpp:1073-1083`; policy at `src/policy/policy.cpp:156,232,362,379,406,418`;
  copy the vectors and check their SHA-256.
- Acceptance criteria: the same tests and the same rejected cases as MS-2 and MS-3 (no Yugen case), and equal vector
  files.
- Reviews: consensus. Two independent each.
- Risks / traps: AGENTS.md makes a shared rule one change on both lines, so 7a and MS-2 merge back to back.

### MS-8a, MS-8b and MS-8c: ycash-dd, container and wallet; parity check
- Repo / base branch / worktree and branch name: ycash-dd / `upgrade/pqready` / `wt/b7-ms-wal-dd`, `b7/ms-container`,
  then `b7/ms-wallet`, then `b7/ms-sign`
- Goal: port MS-5 (8a), MS-6a (8b) and MS-6b (8c).
- Depends on: 8a on MS-5 and MS-7b; 8b on MS-6a, MS-7b and IN-9; 8c on 8a, 8b and MS-6b / Can run beside: MS-9, SS-8.
- Owns files: the ycash-dd copies. The argument table in `src/rpc/client.cpp` comes from IN-4b.
- Contract used or provided: the same RPC shapes and error texts.
- Steps: port, then (8c) run one script against both daemons and compare every result field.
- Acceptance criteria: containers made on one line are signed on the other and accepted; result shapes are equal.
  Rejected cases as MS-5, MS-6a and MS-6b.
- Reviews: as MS-5, MS-6a and MS-6b.
- Risks / traps: ycash-dd has another HD seed (`HDSeed`, not a phrase). `keysearch` uses the same derivation.

### MS-9: kogany
- Repo / base branch / worktree and branch name: kogany / `upgrade/pqready` / `wt/b7-ms-kg`, `b7/ms`
- Goal: verify, relay, index and show multisig as the C++ lines do.
- Depends on: IN-10 (the pin to MS-4), IN-7a and IN-7b (on the synced tree), **IN-11** (before the feature is switched on); MS-3 for exact texts / Can run beside: MS-6a, MS-6b, MS-7b, SS-10, BZ-5.
- Owns files: `crates/zakura-chain/src/transparent/pq_multisig.rs`,
  `crates/zakura-consensus/src/transaction/check/pq_multisig_standard.rs` (stubs from IN-7a and IN-7b), their tests, and
  `testdata/yellowback/pq_multisig_{static,spends}.json`.
- **Places to check, edited by IN-7a, IN-7b and IN-10**: `Cargo.toml` and `Cargo.lock` (IN-10), `crates/zakura-consensus/src/transaction/check/ycash_standard.rs`,
  `crates/zakura-chain/src/transparent/{address,destination}.rs`,
  `crates/zakura-state/src/transparent_pools.rs`,
  `crates/zakura-state/src/service/finalized_state/disk_format/transparent.rs`,
  `crates/zakura-rpc/src/methods/types/{ycash_script,validate_address,z_validate_address,ycash_inputs}.rs`,
  `crates/zakura-rpc/src/methods/types/get_block_template/{ycash,miner_address,coinbase_for}.rs`,
  `crates/zakura-script/src/script_error_text.rs`, `crates/kogany-yellowback/src/codecs/address.rs` (versions only).
- Contract used or provided: same addresses, reject texts and RPC fields. No `pqmultisig_*` RPC here.
- Steps: 1. Fill kind, dust, input shape and sigops. 2. Set the switch. 3. Check what IN-7b made: `Address::PayToPqMultisig`,
  `Destination::PqMultisig`, disk variants 8 (main) and 9 (test, regtest), RPC display and refusals.
- Acceptance criteria:
  - The replay of both vector files passes.
  - The mixed test: ycashd and koganyd on one regtest chain, each mines multisig spends the other accepts, with equal
    relay verdicts for every rejected case of MS-3.
  - `getaddressutxos` for `rqk…` gives the same result as ycashd.
  - **Rejected in a mined block, with ycashd's reason:** a coinbase output to `rqk…` from step 2 (`bad-cb-pq-only-output-not-pq`); a YED output at the script after the Falcon height (`bad-yed-holder`); a bundled Yugen deposit from it (`bad-yugen-bundle-deposit-coin`).
    A vault-shaped output with an `0xc3` owner slot is an ordinary output, and `vault_getinfo.statehash` equals ycashd's.
- Reviews: consensus. Two independent.
- Risks / traps: no step changes with the Zakura sync: both files work on a `&Transaction` and its spent outputs, not on a block. A test that
  feeds a whole block builds a `BlockHandle` (`Arc<Block>` converts with `.into()`). **`address_variant` ends in catch-all arms `(Mainnet, _) => 6` and `(Testnet | Regtest, _) => 7`**
  (`disk_format/transparent.rs:624-629`). A new address type would be stored as a single-key one, with no compiler
  error. Put the new arms first. The block template counts sigops through a second path
  (`get_block_template/ycash.rs:651`), which sees one script at a time; it must learn `k`.

### MS-10: Cross-line proof, chain scan and replay
- Repo / base branch / worktree and branch name: ycash6 (`qa/`) and workspace / `upgrade/pqready` / `wt/b7-ms-qa`,
  `b7/ms-qa`
- Goal: prove the three lines agree, and that the rule is safe to start at 510,400 on the fast testnet.
- Depends on: MS-3, MS-6b, MS-7b, MS-8c, MS-9, IN-12, IN-13 / Can run beside: the clients section.
- Owns files: `qa/rpc-tests/pq_multisig_mixed.py`, `qa/rpc-tests/pq_multisig_update.py` (stubs from IN-2a). The scan script is TR-8a's `scripts/scan_pq_forms.py`.
- Contract used or provided: the scan result for the release gate.
- Steps (1 and 2 are done once for all features, by TR-8b):
  1. Scan the fast testnet to the tip for outputs of the exact form `20 <32> 52 c3`, and for any script whose opcodes
     include `0xc3`. Do the same on the slow testnet and mainnet, for the record.
  2. Replay the fast testnet from before 510,400, together with the other two consensus features: ycash6 and kogany to the
     tip, **ycash-dd to 513,487 only** (no Yugen).
  3. Run the mixed test across a regtest PQREADY height, with a reorganisation below it.
  3a. `pq_multisig_update.py`: a 6.25.0-beta6 ycashd and a beta6 koganyd mine a block with an output `20 <32> 52 c3`; both are updated in place on the same directories; the output is spent; both restart; balances and pools equal those of a node synced from genesis.
  4. Measure, do not estimate: size, fee, signing time and verification time for 2-of-3, 3-of-5 and 5-of-16.
- Acceptance criteria:
  - The scan lists every match, or states that there are none, with the tip height and hash.
  - After the replay, the values of test-and-release.md T.1.5 equal those of 6.25.0-beta6, over the heights each line can
    follow. kogany has no `gettxoutsetinfo`; T.1.5 names what is compared instead.
  - Rejected on every line, below the PQREADY height: a multisig spend. In step 3a no node stops and none needs `-reindex`.
  - Measured sizes equal the table of 3.4 exactly.
- Reviews: two.
- Risks / traps: a beta6 node leaves the chain at the first block with a multisig spend. The release section must
  update every node and raise the peer minimum before anyone makes one. Relay alone does no harm: a beta6 node finds
  the output and the spend non-standard and refuses both without a penalty (`policy.cpp:161-164`, `:277-278`;
  `main.cpp`, `bad-txns-nonstandard-inputs`, DoS 0). The common first-use height `H_U` holds back relay and wallets all the same.

## 9. Work for other sections

- **Clients** (clients.md). YEW core, YecWallet and YEW screens, yewd. They need MS-1 to start and MS-5 for reference
  bytes. Answers to that section's requests: N-1 is `pqfeatures.multisig`; N-2 is MS-3 step 4, and no reindex is needed (IN-11, IN-12);
  N-3, N-4 and N-6 are section 4.3; its `pq_multisig_vectors.json` is the two files of 3.9; its "account file" is the
  policy record, which holds `sqf…` addresses instead of public keys; its "`m`" is `k`. The largest `k` is 5. Only the
  signers' keys are revealed. The expiry can be set. lightwalletd's address table (`frontend/yellowback_addr.go:56`), yolo, x402-ycash, chain-viz and
  Inzyght must decode or politely refuse `sqk…`. A pool must refuse it as a payout address in beta7.
- **Shared signatures:** section 7. A multisig input may sit in the same transaction as a shared group and is always
  checked alone. The container allows multisig inputs only, so our wallets never build that mix.
- **Bonsai:** scheme 3 multisig is refused at step 3. One Bonsai signature is about 7.9 KB, so only 1-of-n would fit.

## 10. Open decisions

| ID | Question | Recommendation | Blocked until answered |
|---|---|---|---|
| MS-OD-1 | The address letter: `sqk…` | **Ruled 2026-12-23: `k`**, as in "k-of-n". `m` is reserved in D-9 for ML-DSA. The `sqm` versions also exist (`4D DD B7`, `4F 65 CC`, `4C 55 A2`) if the lead architect prefers `m` for "multisig" | nothing any more |

Settled here, listed so the lead architect can object: consensus accepts `k = 6`, but no wallet creates it; dust is
2,541 zat for every multisig output; multisig coins get a pool of their own; co-signer keys use a derivation label of their own;
the partial-transaction format is our own, not PCZT.

## 11. Sources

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
