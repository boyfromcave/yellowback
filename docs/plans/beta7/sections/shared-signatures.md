# Shared signatures (SS)

One post-quantum signature for all coins of the same address in a transaction. Nodes: ycash6, ycash-dd, kogany.

Citations are at `origin/upgrade/pqready`: ycash6 `70063b524`, ycash-dd `4f25f8fb5`, kogany `a3fae43dd`,
zakura-common-ycash `55d7c3c4`. Upstream Zakura is cited as `zakura@v1.11.0` (`5f141638`) and its library as
`common@987e5ca7` (version 8.0.0-alpha.3, the version v1.11.0 locks at `Cargo.lock:3635`). Sizes and fees below are
**computed**, not measured, unless marked. No build or test was run for this section.

## 1. Summary

- Today every post-quantum input signs its own message. Ten coins of one SLH-DSA address cost 79,883 bytes.
- New rule: the coins of one address in one transaction form a **group**. The first input of the group (the
  **leader**) carries the key and one signature. Every other input of the group (a **member**) has an empty
  scriptSig. Ten SLH-DSA coins then cost 8,423 bytes.
- The leader signs a new **shared message** that covers all inputs, all spent coins and all outputs. Its last
  signature byte is `0x11`.
- The rule is part of PQREADY: 510,400 on the fast testnet, no height on mainnet, no new branch ID, no new script flag.
- A block that is valid today stays valid, by construction (§2.9).
- Changing the rule needs no edit to `CScriptCheck`. The group facts travel in `PrecomputedTransactionData`, which
  every script check already receives.

| Coins | SLH-DSA today | SLH-DSA shared | Falcon today | Falcon shared |
|---|---|---|---|---|
| 1 | 8,054 B / 27,000 zat | same | 1,693 B / 5,500 zat | same |
| 2 | 16,035 / 53,500 | 8,095 / 27,000 | 3,313 / 11,000 | 1,734 / 6,000 |
| 10 | 79,883 / 266,500 | 8,423 / 28,000 | 16,273 / 54,000 | 2,062 / 7,000 |
| 50 | 399,123 / 1,330,500 | 10,063 / 33,500 | 81,073 / 270,000 | 3,702 / 12,500 |
| 100 | 798,173 / 2,660,500 | 12,113 / 40,500 | 162,073 / 540,000 | 5,752 / 19,000 |

The sums. Leader input = outpoint 36 + length 3 + scriptSig 7,938 (SLH-DSA) or 1,577 (Falcon) + sequence 4 = 7,981 or
1,620 bytes. Member input = 36 + 1 + 0 + 4 = **41 bytes**. The rest of a v4 transaction with one post-quantum output
is 73 bytes. The fee shown is the ZIP-317 conventional fee on ycash6: `ceil(input bytes / 150) × 500`, at least 1,000
(`ycash6/src/zip317.h:16-18`, `zip317.cpp` `CalculateLogicalActionCount`). With an attested price the size-based fee
may be higher; it falls with the size in the same way.

## 2. Contract

Everything in this chapter is frozen by package SS-0. Other packages and the clients section build against it.

### 2.1 Terms

- **PQ coin**: an unspent output whose scriptPubKey is exactly the 35 bytes `0x20 <keyHash:32> OP_n 0xc2`, where `n`
  is 1, 2 or 3 (`pq::IsPlainScheme`, 00-integration.md §2.1; `OP_n` = `0x50 + n`). This is `TX_PQPKH`. The test does not ask
  whether the scheme is active: a group of an inactive scheme fails at its leader with `SCRIPT_ERR_PQ_SCHEME`. **Not** `pq::IsKnownScheme`, which stays `{1, 2}`.
- **Spent coin i**: the output that `vin[i]` spends: its value and its scriptPubKey.
- **Empty scriptSig**: length 0, encoded as the single byte `00`. A script that holds `OP_0` (`01 00`) is not empty.

### 2.2 Which inputs form a group

Computed once per transaction, from the transaction and all its spent coins.

1. If the transaction is a coinbase, or is not v4 with version group `SAPLING_VERSION_GROUP_ID` or (6.x and kogany)
   `YUGEN_VERSION_GROUP_ID`, or not all spent coins are known: there is no group.
2. `E` = the inputs with an empty scriptSig whose spent coin is a PQ coin. If `E` is empty there is no group, and
   nothing in this chapter applies.
3. For each distinct scriptPubKey `S` among the spent coins of `E`: `M(S)` = **all** inputs whose spent coin has
   exactly the bytes `S`.
4. `M(S)` is a **valid group** if its lowest-index input has a non-empty scriptSig and every other input of `M(S)`
   has an empty one. Then the lowest-index input is the LEADER and the others are MEMBERs.
5. Otherwise `M(S)` is malformed and its inputs have no role. Its empty inputs fail (§2.4), so the transaction is invalid.

Consequences:

- A group has at least two inputs. A signature marked `0x11` with no member beside it is not shared.
- A transaction may hold **several groups**, one per address, each with its own leader.
- **Other inputs may be mixed in**: P2PKH, P2SH, vault templates, post-quantum multisig coins (always checked alone), PQ coins that are signed one by one because no input of
  their address is empty.
- Sharing is all or nothing per address. If one coin of `S` is shared, all inputs that spend `S` are in the group.
- Values, heights and sequence numbers may differ inside a group.
- Same address means same scheme and same key, because `keyHash = SHA256(scheme ‖ pk)`.

### 2.3 Marker and message

Marker: the leader's signature is followed by the byte **`SIGHASH_PQ_SHARED = 0x11`** where an ordinary signature
carries its hash type. The scriptSig layout is otherwise today's (`<sig chunks> <s> <pk chunks> <p>`), so its size does
not change.

```
sharedDigest = BLAKE2b-256(personalization = "YcashPQShare" ‖ LE32(consensusBranchId), preimage)
```

`"YcashPQShare"` is 12 ASCII bytes. The branch ID is the one in force at the spending height. All integers are little-endian.

| # | Field | Bytes | Value |
|---|---|---|---|
| 1 | header | 4 | version with the overwintered bit, as ZIP-243 |
| 2 | nVersionGroupId | 4 | as ZIP-243 |
| 3 | hashPrevouts | 32 | ZIP-243: every outpoint, in input order |
| 4 | **hashSpentCoins** | 32 | BLAKE2b-256, personalization `"YcashPQSpentCoin"` (16 bytes), over every spent coin in input order as `LE64(value) ‖ CompactSize(len) ‖ scriptPubKey` |
| 5 | hashSequence | 32 | ZIP-243: every sequence number |
| 6 | hashOutputs | 32 | ZIP-243: every output |
| 7 | hashJoinSplits | 32 | ZIP-243, or 32 zero bytes when there is none |
| 8 | hashShieldedSpends | 32 | ZIP-243, or zero bytes when there is none |
| 9 | hashShieldedOutputs | 32 | ZIP-243, or zero bytes when there is none |
| 10 | nLockTime | 4 | |
| 11 | nExpiryHeight | 4 | |
| 12 | valueBalance | 8 | signed, Sapling |
| 13 | hashYugen | 32 | **only** when the version group is Yugen's: as in the ordinary message (`ycash6/src/script/interpreter.cpp`, `SignatureHash`) |
| 14 | hash type | 4 | `11 00 00 00` |
| 15 | group script | 36 | `0x23 ‖ S`: CompactSize 35, then the 35 bytes of `S` |

Total 288 bytes, or 320 with `hashYugen`. (8 + 7 × 32 + 16 + 4 + 36 = 288.)

The 32-byte digest is given to the scheme's verify function exactly as the ordinary sighash is, in memory order
(`scheme.h:31`). `hashSpentCoins` covers **all** inputs, not only the group. There is no SINGLE, NONE or ANYONECANPAY form.

The leader's index and the member count are not in the message: fields 3, 4 and 15 already determine them.

### 2.4 Verdict per input

With `SCRIPT_VERIFY_PQ` set (PQREADY active at the spending height):

| Input | Check | On failure |
|---|---|---|
| MEMBER | none: valid because its group is valid and its leader is checked in the same transaction | |
| empty scriptSig on a PQ coin, no role | always invalid | `SCRIPT_ERR_PQ_SHARED` |
| LEADER | (a) scriptSig is push-only; (b) the script runs as today, `OP_CHECKPQSIG` with all its size, chunk and scheme rules; (c) the last signature byte is `0x11`; (d) the signature verifies over `sharedDigest` | (a) `SCRIPT_ERR_SIG_PUSHONLY`; (b) today's errors; (c), (d) the opcode pushes false: `SCRIPT_ERR_EVAL_FALSE` |
| every other input | exactly as today | as today |

A MEMBER verdict means nothing on its own. A caller must check **every** input of the transaction before it accepts it.

Without `SCRIPT_VERIFY_PQ` nothing here applies: the spend fails with `SCRIPT_ERR_BAD_OPCODE`, as today.

`STRICTENC` (relay policy) accepts the byte `0x11` only from a LEADER. For any other input `0x11` stays an undefined
hash type: refused by policy, and by consensus treated as today, as a raw byte in the ZIP-243 message.

The LEADER's byte is compared as a whole byte with `0x11`, never masked: `0x31` and `0x91` fail. For a LEADER the `STRICTENC` hash-type test
is skipped, because (c) is stricter: a leader with any other last byte gives `SCRIPT_ERR_EVAL_FALSE` with and without `STRICTENC`, on every node
line. "Push-only" is `CScript::IsPushOnly`, which counts `OP_RESERVED` as a push; such a scriptSig then fails with `SCRIPT_ERR_BAD_OPCODE`.

### 2.5 Error strings

| Where | String | Code, score |
|---|---|---|
| new `SCRIPT_ERR_PQ_SHARED`, `ScriptErrorString` on all three lines | `OP_CHECKPQSIG shared signature group not valid` | |
| mempool, script failure | `mandatory-script-verify-flag-failed (<script error>)` | existing: REJECT_INVALID, 100 |
| mempool, signed for the previous branch ID | `old-consensus-branch-id (Expected …, found …)` | existing: 10 |
| mempool, malformed group on a network with standardness checks | `bad-txns-nonstandard-inputs` | existing: REJECT_NONSTANDARD, 0 |
| mempool, before the first-use height `H_U` (§2.7) | `pq-shared-signature-not-yet` | new: REJECT_NONSTANDARD, 0 |
| block | as any script failure today | existing |

### 2.6 Policy

- **Standard inputs.** A MEMBER is standard. A LEADER must have the exact push count that every PQ spend has today.
- **Signature operations.** `GetPQSigOpCount(tx, view)` counts 20 for the LEADER and 0 for each MEMBER. The consensus sigop
  count does not change: it does not count `OP_CHECKPQSIG` at all (`ycash6/src/rpc/mining.cpp:1222`).
- **Fee.** No new fee rule. The size-based fee and ZIP-317 both read real bytes, so they fall by themselves.
- **Limits.** None raised. `MAX_STANDARD_PQ_SCRIPTSIG` stays 9,000, `MAX_STANDARD_TX_SIGOPS` stays 4,000, and the wallets keep
  `MAX_PQ_INPUTS_PER_TX` = 100.
- **Dust.** Unchanged. An output is priced as if it is spent alone.

### 2.7 Relay height: consensus first, use later

Consensus accepts shared spends from PQREADY. A 6.25.0-beta6 node does not, and it leaves the chain at the first block that holds one
(§2.10). So relay and wallets wait for a second height, which is **policy only**:

- That height is **`H_U`**, common to shared signatures, multisig, Bonsai and the raised peer minimum. In code: `nPQFeaturesUseHeight` (C++), `pq_features_use_height` (kogany). Default 0, meaning "from PQREADY". IN-1, IN-3 and IN-6 add it (00-integration.md §2.2).
- For the next block's height `h`: `sharedUsable(h) = IsPQFeatureUsable(params, SHARED, h)` = PQREADY active at `h` and `h >= nPQFeaturesUseHeight`.
- While it is false, the mempool refuses a transaction with a group (`pq-shared-signature-not-yet`), and wallets sign one by one.
- It never affects a block. Regtest option: `-pqfeaturesuseheight=<h>`.
- The fast-testnet value is set at release (open decision IN-O1).

RPC: `getblockchaininfo` on all three lines has the object `pqfeatures` (00-integration.md §2.5). This feature's entry is
`sharedsignatures`, present where PQREADY has a height:

```json
"pqfeatures": { "peerminimum": 270400, "sharedsignatures": { "height": 510400, "useheight": 540000, "nextblock": false } }
```

`height` is the consensus height, `useheight` the first-use height (540000 is only an example), `nextblock` is `sharedUsable(tip + 1)`.
A client shares **only** if the entry is present and `nextblock` is true. It ships with
rpcversion 15, which the foundation packages bump once.

### 2.8 Signing contract for wallets and clients

1. Fix all inputs, outputs, shielded parts, lock time and expiry first. Every spent value and scriptPubKey must be
   known, also for inputs that are not post-quantum.
2. Group the inputs by exact scriptPubKey. Share each address with two or more inputs, if `nextblock` is true. An address with
   one input is signed as today.
3. Sign `sharedDigest` once per group. Put `<sig ‖ 0x11 chunks> <s> <pk chunks> <p>` in the lowest-index input. Leave the others empty.
4. Compute the fee with one full input and 41 bytes for each further coin.
5. ZIP-243 messages do not cover scriptSigs, so Sapling signatures, ordinary signatures and shared signatures can be made in any order.
6. If any input or output changes afterwards, every shared signature must be made again.
7. A signing device that is asked for a shared signature must show the total of all coins of the address, not one coin.
8. Never sign the shared message for an address when only one input spends it. It is not valid.

A coin that carries YED has the same scriptPubKey as plain YEC at the same key (quantum spec §3.5). So a group may hold both. The
rules that keep YED coins out of plain YEC sends stay where they are (`DropYellowbackCoins`, coin locks). They are now
more important, not less: one signature authorizes every coin in the group.

`signrawtransaction` shares only when asked, because the x402 payer signs through it and the x402 checker wants a signature on each input (clients section, N-5).

Not covered: a **deposit inside a Yugen bundle** has its own signature message with an input index and allows only hash type
`0x01` (`ycash6/src/yugen/state.cpp:687`, `:2150-2182`; kogany `zakura-script/src/ycash.rs`, `DepositSignatureChecker`). Sharing is
refused there and each coin is signed by itself. The deposit check runs `VerifyScript` with the post-quantum flag in consensus (`state.cpp:1222-1233`), so it passes through the new first lines of
`VerifyScript`: SS-1 and SS-10 test it. The fallback **leaf** transaction can share.

### 2.9 Old blocks stay valid

Claim: a transaction that was valid before the change gets the same verdict after it, at every height.

- The change acts only if some PQ coin is spent with an empty scriptSig (§2.2 step 2).
- Today such an input is always invalid. Before PQREADY the opcode is `SCRIPT_ERR_BAD_OPCODE`
  (`ycash6/src/script/interpreter.cpp:1080`). From PQREADY the stack holds only the key hash and the scheme when the opcode
  runs, and the read of the third element fails with `SCRIPT_ERR_INVALID_STACK_OPERATION` (`:1108-1111`). Kogany: the same
  through `stack.check_len(i)` (common fork `zcash_script/src/vault.rs`, `eval_check_pq_sig`).
- So no block that was accepted holds one, and for all blocks of the past the code path is today's.

An old signature may already carry the byte `0x11`: consensus accepts any hash type byte, only policy checks it (`:1147-1150`).
That is why `0x11` alone selects nothing. It is read as shared only from a LEADER. No scan of the chain is needed for safety. The
replay (TR-8b) is still a release gate, as a test of the code.

### 2.10 What a node without the rule does

- It refuses the transaction with `bad-txns-nonstandard-inputs`, score 0: mainnet and the testnets enforce standardness
  (`ycash6/src/chainparams.cpp:260`, `:597`; `ycash-dd/src/chainparams.cpp:241`, `:530`) and the empty scriptSig has too few pushes
  (`policy.cpp:291-305`). On regtest, where standardness is off by default, it gives
  `mandatory-script-verify-flag-failed (Operation not valid with the current stack size)` and score 100.
- It rejects the first block that holds a shared spend, and all blocks above it. It stays on its own chain tip.
- Nothing separates it by branch ID. So every node, miner, pool, seed and light-wallet backend must be updated and the peer
  minimum raised before `H_U` is reached.
- A miner that runs its own software could mine a shared spend earlier than `H_U`. Such a block is valid for beta7 and not for beta6. This is the reason to
  update every node **before** the release is published, and the pool and its node **last** (test-and-release.md T.4.2).

### 2.11 Vector file

`ycash6/src/test/data/pq_shared_vectors.json` (master; the clients section's working name `shared_sig_vectors.json` is replaced by this one), byte-identical copies in `ycash-dd/src/test/data/`,
`kogany/testdata/yellowback/` (with its `PIN` and `CHECKLIST.md`), and later YEW.

```json
{ "format": "ycash-pq-shared-vectors-1",
  "comment": "...",
  "digests": [ { "name": "", "branchId": "6d5b7a31", "tx": "<hex>",
      "spent": [ { "value": 100000, "script": "<hex>" } ],
      "groupScript": "<hex 35>", "hashSpentCoins": "<hex 32>", "preimage": "<hex>", "digest": "<hex 32>" } ],
  "cases": [ { "name": "", "branchId": "...", "flags": ["P2SH","CHECKLOCKTIMEVERIFY","PQ","PQ_FALCON"],
      "tx": "<hex>", "spent": [ ... ], "roles": ["LEADER","MEMBER","NONE"],
      "inputs": ["", "<ScriptErrorString>"], "valid": true,
      "standardInputs": true, "pqSigOps": 20 } ] }
```

`value` is an integer in zatoshi. Hashes are in memory order, not reversed. `inputs[i]` is `""` for success. A runner checks
`roles`, `inputs`, `valid`, `standardInputs` and `pqSigOps`.

Digest vectors: no shielded part; Sapling spend and output; Yugen version group; two groups in one transaction; 253 inputs; a spent
script of at least 253 bytes (the CompactSize of a script length; the number of inputs is not hashed); a P2SH coin among the spent coins; the same transaction under the PQREADY, Vault and Yugen branch IDs. On the fast testnet PQREADY and Vault start at one height and the epoch carries
**Vault's** branch ID, so the cases with that ID have the flag `VAULT` beside `PQ` and `PQ_FALCON`.

Required cases. Valid, for both schemes: 2, 3 and 10 coins; different values; different sequences; two groups; group with P2PKH before, between and after;
one group plus a singly signed coin of another address; a one-by-one spend of two coins of one address; one coin signed the ordinary way with byte `0x11` (valid by
consensus, `standardInputs` true, refused by relay through `STRICTENC`: `SIG_HASHTYPE`). `standardInputs` is the result of `AreInputsStandard` alone.
Invalid:

| Case | Verdict |
|---|---|
| changed value, script or order of a spent coin; changed output, sequence, outpoint, lock time, expiry, value balance | leader: false |
| input added or removed after signing, of the group or another | leader: false |
| wrong branch ID | leader: false |
| ordinary signature `0x01` on the leader | leader: false |
| ordinary signature with byte `0x11` on the leader | leader: false |
| shared signature, last byte changed to `0x01` | leader: false |
| shared signature alone, members removed | false |
| shared signature reused as an ordinary signature on both inputs | false |
| member with another key; member with another scheme | that input: PQ_SHARED |
| first input empty, second signed | first: PQ_SHARED |
| all inputs empty | all: PQ_SHARED |
| leader, member, then a signed input of the same address | member: PQ_SHARED |
| member scriptSig `01 00` (`OP_0`) | today's error, not a member |
| leader scriptSig with a non-push opcode | SIG_PUSHONLY |
| P2SH-wrapped PQPKH coin, empty scriptSig | today's error |
| vault and channel coins, empty scriptSig | today's error |
| flags without `PQ` | BAD_OPCODE |
| Falcon group without `PQ_FALCON` | leader: PQ_SCHEME |
| scheme 3 group without `PQ_BONSAI` | leader: PQ_SCHEME. (With the flag it is valid: a case of TR-5a) |

## 3. Design choices

**D1. Several groups, mixed with other inputs.** Options: (a) one group and nothing else, as Zakura; (b) several groups, mixed.
Chosen: (b). A YED transfer spends token coins of one address and YEC coins of another for the fee, and a vault spend always has a template input
beside its fee coins. With (a) none of these could share. The usual danger of mixing is a signer who does not see the other coins. Field 4 commits to
every spent coin, so that danger is gone. Cost: a map from script to input list instead of one comparison loop.

**D2. The marker is a byte and a new message.** Options: a new hash type only; a new message only; both. Chosen: both. The new personalization makes it
impossible that a signature for one message is valid for the other. The byte makes the signer's choice visible. The byte alone is not safe: old signatures may
carry it (§2.9). Why `0x11`: `0x11 & 0x1f` is neither SINGLE nor NONE and has no ANYONECANPAY bit, so old code that hashes it treats it as ALL. `0x41` was
avoided because other chains use it.

**D3. Members are checked by structure only.** Options: (a) every member verifies the leader's signature again; (b) members pass if the group is valid. Chosen: (b).
(a) makes 48,000 verifications possible in one 2 MB transaction (2,000,000 / 41). (b) needs the leader's check to be part of the same transaction or block. It is: each caller requires
all inputs to pass.

**D4. The role comes from the checker, not from a new parameter.** Options: edit each of the call sites of `VerifyScript`; add a virtual method on the signature
checker. Chosen: the method. The default answer is "no role", so a caller that does not supply the spent coins refuses a shared spend. It never accepts one by mistake.

**D5. Members must be all or nothing.** A signed input of the same address beside members makes the group malformed. This gives one encoding per choice, and the
set of coins a signature covers is simply "all coins of this address in this transaction".

**D6. No new script flag.** The rule only allows more, and only together with PQREADY. One flag fewer to keep equal on three lines. `H_U` handles the rollout.

**D7. The Zakura design, and each difference.** Zakura merged encoding (#3058) and verification (#3059) and both are in v1.11.0
(`zakura@v1.11.0:CHANGELOG.md:128-136`); they first appear in the pre-release v1.10.3. v1.10.2 has neither. It is active from NU9, which has no public height. No code is copied.

| Point | Zakura v1.11.0 | Ours | Why |
|---|---|---|---|
| Marker | a sighash variant byte in each input's record (`crates/zakura-chain/src/transaction/v7/codec.rs:283-315`) | hash type `0x11` in the leader | v4 has no such field; adding one is a new transaction format |
| Where | whole transparent bundle: no legacy inputs (`common@987e5ca7:crates/zcash_primitives/src/transaction/v7/pq.rs:227-239`) | groups, mixed inputs | D1. Their digest leaves the legacy coins out (`sighash_v7.rs:165-173`); ours covers all coins |
| Groups | exactly one | one per address | D1; so our message names the group script |
| Sequences | all equal (`v7/pq.rs:252-255`) | may differ | their coins commit to a free script that may test the sequence, run once for the first input. `TX_PQPKH` has no lock-time opcode. BIP68 locks are checked per input outside the script (`ycash6/src/main.cpp:919-975`) and the message covers all sequences |
| Minimum two inputs, later scripts empty, first not empty | yes (`v7/pq.rs:244-265`) | same | |
| Same lock, values may differ | yes (`v7/pq.rs:271-285`) | same | |
| "At least one signature check ran" | explicit rule, because the script is free | not needed | the fixed template always runs exactly one |
| Digest | variant byte, txid, digest of spent coins | field hashes of ZIP-243 plus spent coins | our v4 transaction ID covers scriptSigs, so it cannot be signed |
| Work | first script only (`crates/zakura-consensus/src/transaction.rs:1559-1580`) | same | |
| Sigops | first input only (`crates/zakura-script/src/lib.rs`, `pq_sigop_count`) | same | |
| Fee | later inputs count at the legacy weight; extra discount for combining coins | real bytes, no new rule | our ZIP-317 has no PQ weight to undo; a discount would be a new policy |
| RPC | `sighashVariant` per input (#3060) | none | an empty scriptSig already says it; see SS-O2 |

**Four-part check (AGENTS.md rule 4).** Reference behaviour: Zakura lets one script authorize all PQ inputs, using a per-input variant field of its v7 format. Ycash's equivalent is
`TX_PQPKH` on v4 with ZIP-243, which lacks both that field and any message that covers the other inputs' coins. DigiByte has no counterpart (Taproot's message covers all amounts and
scripts, but each input still signs). So the adaptation is a marker byte, a second message and an empty scriptSig. **Tier:** PQREADY, as ruled. **Rung:** no new template, opcode or
transaction field. Nothing lower works: a new template would not help coins that already exist, and wallet policy cannot make an unsigned input valid.

## 4. Where it plugs in

### 4.1 ycash6

- `PrecomputedTransactionData` (`src/script/interpreter.h:121-146`) already gets all spent coins in `AcceptToMemoryPool` (`src/main.cpp:2351-2359`) and `ConnectBlock`
  (`:4070`, `:4165`). It gains one optional member, `PQSharedData` (roles, `hashSpentCoins`). It is computed in the constructor, **only** if some input is empty. It is
  read-only afterwards, so the parallel workers can share it.
- `CScriptCheck` (`src/main.h:617`, `src/main.cpp:3095-3105`) passes `txdata` to its checker. No change. `ConnectBlock` queues one check per input
  (`:4209-4213`) and the block fails if any fails. Order does not matter.
- `VerifyScript` (`interpreter.cpp:1764`): at the top, the MEMBER and no-role rows of §2.4 and the leader's push-only test. The `OP_CHECKPQSIG` branch: the STRICTENC exception
  (`:1147-1150`). `TransactionSignatureChecker::CheckPQSig` (`:1683`): the leader's marker and message.
- `SetSigChecker` and `CachingTransactionSignatureChecker` inherit this.

**TRAP: roles while signing.** The wallet code builds `txdata` from a transaction whose scriptSigs are still empty, and then verifies each new scriptSig (`src/script/sign.cpp:190-212`,
`src/wallet/asyncrpcoperation_common.cpp:349-361`). With two coins of one address the group is then malformed or half filled. Therefore: `VerifyScript` applies the MEMBER and
no-role rules only if the scriptSig **passed to it** is empty, and an input that has role MEMBER but is given a non-empty scriptSig is checked the ordinary way. An input with role LEADER is always
checked as shared. So one-by-one signing must build `txdata` from a transaction without half-filled groups: clear the group's scriptSigs first. SS-1 has a test for each.

### 4.2 Caches and repeated checks

- **Signature cache.** The entry covers scheme, digest, key and signature under its own nonce (`src/script/sigcache.cpp`, `ComputePQEntry`). The shared digest differs from every ordinary one, so no entry can
  serve the wrong form. No change. A block that holds a mempool transaction verifies the leader from the cache.
- **Script cache.** ycash6 has no cache of whole-transaction script results (none found in `main.cpp`). Kogany: any reuse of a mempool result is keyed by the transaction ID, and a v4 ID covers scriptSigs.
  UNVERIFIED line by line; SS-10 confirms it.
- **Previous branch ID.** On a failure without worker threads, the failing input is tried again with the previous branch ID (`src/main.cpp:3267-3284`). The leader has the lowest index, so it fails before its members.
  The retry computes the other digest from the same `txdata`. `PQSharedData` therefore must not store a digest for one branch: it stores the field hash, and the digest is computed on use. Kogany builds a new
  `CachedFfiTransaction` for the previous upgrade (`vault_mempool.rs`, `non_mandatory_script_failure`), so there it may store digests.
- **Second mempool pass** with mandatory flags (`src/main.cpp:2418`): same result, from the cache.
- **Template-input check** (`:2378-2401`): only vault coins. Not affected.
- **`RecheckPQScripts`** (`src/vault/node.cpp:181-219`) puts an empty placeholder for an unknown coin and says that is harmless, because ZIP-243 does not read it. That is no longer true: `hashSpentCoins` reads it. The leader then
  fails and the transaction is dropped. That is the safe direction. The comment must change, and a test must show that a template never loses a good transaction this way.

### 4.3 Miners and templates

ycash6 trusts the mempool and takes the sigop count from the entry (`main.cpp:2255-2257`). ycash-dd checks again and builds `txdata(tx)` without spent coins (`ycash-dd/src/miner.cpp:663-665`): without the fix it would silently
leave every shared spend out of its blocks. Kogany has the PQ sigop count **twice**: `ycash_standard.rs:233` and `zakura-rpc/src/methods/types/get_block_template/ycash.rs:646`. Both must change.

### 4.4 Coinbase, vault, YED

- **Coinbase coins.** Maturity and the shielding rule are checked per input from the spent coin (`src/main.cpp:3137-3185`). No signature is involved. A group of coinbase coins is a normal use: miners' rewards. The step 1 and
  step 2 rules do not change.
- **YED.** The module finds tokens by outpoint and holders by the spent script. It reads scriptSigs only for vault selectors, carriers and the coinbase tag (`src/yellowback/state.cpp:726`, `:947`, `script.cpp`). A shared YED transfer needs
  no module change. The module's own `VerifyScript` loop (`src/yellowback/policy.cpp:139-147`) already passes all spent coins on ycash6. On ycash-dd it does not (`policy.cpp:128`).
- **Vault set signatures** use ANYONECANPAY, so fee inputs may be replaced later (`src/rpc/vault.cpp:1011`). A shared signature on the fee inputs covers all inputs, so it must be made last, as an ordinary signature is today.

### 4.5 RPC readers

- `getrawtransaction`, `getblock`: a member shows `scriptSig: {asm: "", hex: ""}`. The address of a PQ input is read from the spent output, not from the key (`src/rpc/rawtransaction.cpp:226-262`; kogany `ycash_inputs.rs:159-180`). No change; a test.
- `signrawtransaction` used as a verifier (x402): must report `complete: true` for a valid shared transaction. Today it passes no spent coins for v4 (`rawtransaction.cpp:1246-1257`). SS-3 fixes it.
- The `zcash_script` library functions without spent coins refuse a shared spend (`src/script/zcash_script.cpp`). `zcash_script_verify_v5`, which gets them, accepts it. Documented, not changed.
- chain-viz counts bytes of scriptSigs with a PQ signature (`src/pq.rs`, `block_pq_bytes`): still right, members add 0. Inzyght skips scriptSigs (`src/models/RpcResponses.h:282`). lightwalletd reads the field as bytes
  (`parser/transaction.go:60`). ycash-infra: no use found. None needs a change.

### 4.6 kogany

`CachedFfiTransaction` (`crates/zakura-script/src/lib.rs`) holds the transaction, all spent coins and the message hasher. Its constructors get the network upgrade. Groups are computed there, only if an input is
empty; the digest is computed at first use. `verify_input` is the one place all callers go through (`is_valid_in`). One script request per input stays as it is (`zakura-consensus/src/transaction.rs:1465-1478`).

**No change in the common fork.** Its interpreter refuses `0x11` under `StrictEnc` (`signature.rs:153-157`). Kogany clears `StrictEnc` for a LEADER only. This is exact: a leader's scriptSig is push-only and its script is the fixed template, so
`StrictEnc` can only reach the hash type of this one signature, and the checker requires `0x11` there. The alternative, a new method on the common fork's checker, costs a second repository and a re-pin for the same result.

## 5. Later extensions, and shared files

**Multisig** is out of scope here. To share a multisig later, one would need: (1) the shape added to "PQ coin" (§2.1), with "same scriptPubKey" still the group test; (2) the leader to reveal the script and all k signatures, each with
`0x11`, all over the same `sharedDigest`: the message already names the group by scriptPubKey, so it needs no new field; (3) a rule that a leader ran at least one signature check, which this template gives for free; (4) 20 × k policy sigops for the leader; (5) its own activation, because it accepts more than this
rule. Until then an empty scriptSig on a multisig coin stays invalid and `0x11` in a multisig signature stays undefined.

**Superseded by 00-integration.md §6:** the foundation packages IN-1 to IN-10 put all hooks in the shared files, so SS, MS and BZ need no order.
The table below stays as the list of places where this feature needs a hook. Each "Owns files" line in §6 is narrowed by 00-integration.md §6.2 to §6.4.

| File | Here | Order before the foundation was introduced |
|---|---|---|
| ycash6, ycash-dd `src/script/interpreter.{h,cpp}`, `script_error.{h,cpp}` | SS-1, SS-6: small hooks, logic in new `pqshared.*` | MS-2 / MS-7a first if ready |
| `src/policy/policy.cpp` (`AreInputsStandard`, `GetPQSigOpCount`) | SS-2, SS-7 | MS-3 / MS-7b first if ready |
| `src/rpc/rawtransaction.cpp` | SS-3, SS-8 | no order: multisig is not signed there |
| `src/main.cpp`, `src/wallet/rpcwallet.cpp` | SS-1, SS-2, SS-4, SS-6 to SS-8 | SS only |
| kogany `zakura-script/src/{lib,ycash,script_error_text}.rs`, `ycash_standard.rs`, `get_block_template/ycash.rs` | SS-10, SS-11 | MS-9 rebases on SS, or the reverse |
| `src/script/sign.cpp`, zakura-common-ycash | not touched by SS | free |

No package waits for another feature.

## 6. Work packages

```
SS-0 ─┬─ SS-1 ─┬─ SS-2 ──┬─ SS-4 ─┐
      │        └─ SS-3 ──┴─ SS-5 ─┤
      ├─ SS-6 ─┬─ SS-7 ──┬─ SS-8 ── SS-9 ─┤── SS-12 ── SS-13
      └─ SS-10 ── SS-11 ──────────────────┤
SS-14 (documents, any time after SS-0) ───┘
```

All code packages are cut from the tips **after the foundation** (the IN packages each one names), which itself follows the rename and, on kogany, KG-2 and the Zakura sync (ZS-8b). Where a step below says "add" a constant, flag exception, error,
parameter, RPC entry, hook or build-file row, the foundation has done it: the package fills the stub and sets `PQSharedBuilt()` to true in its last commit.
SS-1, SS-6 and SS-10 run at the same time against the frozen contract. SS-1 and SS-6 are a full twin and merge back to back. SS-5 and SS-9 each need a pin twin (00-integration.md §6.1). SS-10 follows when the Zakura sync has merged.

### SS-0: Python reference and the vector file
- Repo / base branch / worktree and branch name: ycash6 / `upgrade/pqready` / `wt/b7-ss-vectors`, `b7/ss-vectors`
- Goal: an independent implementation of §2 in Python, and `pq_shared_vectors.json`.
- Depends on: none / Can run beside: all
- Owns files: `qa/rpc-tests/test_framework/pqshared.py` (new), `gen_pq_shared_vectors.py` (new, same directory), `test_pq_shared.py` (new, same directory), `src/test/data/pq_shared_vectors.json` (new)
- Contract used or provided: provides §2.2, §2.3 and §2.11.
- Steps:
  1. `pqshared.py`: `groups(tx, spent)`, `shared_preimage`, `shared_digest`, `sign_group`. Write it from §2, not from C++ code.
  2. Use the signers in `test_framework/pq.py` (`slh_sign` `:384`, `falcon_sign` `:619`) with fixed seeds and entropy, so the file can be generated again byte for byte.
  3. The generator writes all vectors of §2.11 and checks each with the Python verifiers (`pq.py:642`).
  4. Leave the cross-line manifest alone: ycash-dd does not have the file yet. SS-6 and SS-1 add the row together. (`src/crypto/pq/README.md` is in a tree both lines keep equal; its paragraph is SS-1's and SS-6's.)
- Acceptance criteria: running the generator twice gives the same bytes. `python3 -m unittest test_framework.test_pq_shared` passes. Every row of the invalid table is present for both schemes where it applies. A test changes each preimage field in turn and sees another digest.
- Reviews: two independent. One rebuilds the digests from §2.3 alone, without reading `pqshared.py`.
- Risks / traps: SLH-DSA signing in pure Python is slow; keep the number of signatures small and reuse keys. Do not derive expected errors by running a node: they come from §2.4.

### SS-1: ycash6, the consensus rule
- Repo / base branch / worktree and branch name: ycash6 / `upgrade/pqready` / `wt/b7-ss-y6-rule`, `b7/ss-rule`
- Goal: verify shared spends exactly as §2.2 to §2.4.
- Depends on: SS-0 (vector format; the file itself before merge), IN-2a. **Full twin: SS-6** / Can run beside: MS-2, BZ-2, IN-2b
- Owns files: `src/script/pqshared.{h,cpp}` (stub from IN-2a), `src/vault/node.cpp`, `src/test/pq_shared_tests.cpp` (stub), `src/fuzzing/PQScript/fuzz.cpp`, `qa/rpc-tests/pq_shared_blocks.py` (stub), `src/crypto/pq/README.md` (one paragraph), with SS-6 the manifest row of the vector file and the shim hashes
- Contract used or provided: fills the declarations of 00-integration.md §2.3. Provides `enum class PQShareRole { NONE, LEADER, MEMBER }`; `struct PQSharedData { std::vector<PQShareRole> roles; uint256 hashSpentCoins; }`; `std::optional<PQSharedData> ComputePQShared(const CTransaction&, const std::vector<CTxOut>& spent)`; `uint256 PQSharedDigest(const CTransaction&, const PrecomputedTransactionData&, const CScript& groupScript, uint32_t branchId)`; `SIGHASH_PQ_SHARED`; `SCRIPT_ERR_PQ_SHARED`.
- Steps (**2, 3, 4, 5, 7 and 9 were made by IN-2a: check them, do not edit those files**):
  1. Write `pqshared.*`. `ComputePQShared` returns nothing at once if no scriptSig is empty, if the version group is wrong, or if `spent.size() != vin.size()`. Use a map keyed by script: linear work, no pair loop.
  2. `PrecomputedTransactionData`: add `std::optional<PQSharedData> pqShared`, set by both constructors (the byte form decodes the spent coins when there are any).
  3. `BaseSignatureChecker`: `virtual PQShareRole PQShare() const { return PQShareRole::NONE; }`. `TransactionSignatureChecker` answers from `txdata`.
  4. `VerifyScript`, first lines, only with `SCRIPT_VERIFY_PQ`: empty scriptSig on a PQ coin: MEMBER succeeds, else `SCRIPT_ERR_PQ_SHARED`. Role LEADER with a scriptSig that is not push-only: `SCRIPT_ERR_SIG_PUSHONLY`.
  5. `interpreter.cpp:1147-1150`: under STRICTENC skip the hash-type test if `checker.PQShare()` is LEADER (the checker then requires `0x11`, §2.4).
  6. `CheckPQSig` (`:1683`): LEADER requires the byte `0x11` and uses `PQSharedDigest`; every other role is today's code. Then `VerifyPQSignature`, so the cache works.
  7. `script_error.*`: add the new error after `SCRIPT_ERR_PQ_COUNT` and its text.
  8. `vault/node.cpp:190-196` and `:237-247`: correct the "inert placeholder" comments (§4.2). If the transaction has a group and a coin is missing, return an error that says so.
  9. Add `pqshared.cpp` to the script library's sources as well as the node's.
  10. Fuzz target: build a transaction with random empty inputs and check that `VerifyScript` agrees with the roles.
- Acceptance criteria:
  - `pq_shared_tests` runs every vector: roles, per-input result, total result.
  - `pq_script_tests`, `pq_sigcache_tests`, `pq_channel_tests`, `vault_script_tests` and `script_tests` pass with no change to their expected values.
  - Property test: for random transactions with no empty PQ input, the result and error are the same as with `pqShared` forced to nothing.
  - Rejected: every row of the invalid table. Also refused: a shared spend checked with a checker that has no spent coins.
  - One signature verification for a group of 50 (count calls through `GetPQSigCacheHits` and a counting checker).
  - `pq_shared_blocks.py`, hand-made blocks: one bad leader with good members is refused at `-par=1` and at `-par=4`; a shared spend below PQREADY is refused; one coin twice is refused.
  - A bundled Yugen deposit with two Falcon coins of one address is refused in a block (`bad-yugen-bundle-deposit-script`) when the second scriptSig is empty, when both are empty, and when the first signature ends in `0x11`.
  - The signing traps of §4.1: signing two coins of one address one after the other still works.
- Reviews: consensus = two independent, plus the four-part check (§3) in the pull request.
- Risks / traps: do not store a digest for one branch ID. Do not give a role to a P2SH coin. Do not tidy the interpreter (AGENTS.md rule 7).

### SS-2: ycash6, policy
- Repo / base branch / worktree and branch name: ycash6 / `upgrade/pqready` / `wt/b7-ss-y6-policy`, `b7/ss-policy`
- Goal: relay shared spends from `H_U` and count them correctly.
- Depends on: SS-1, IN-2b / Can run beside: SS-3
- Owns files: `src/policy/pqsharedpolicy.{h,cpp}` (stub from IN-2a), `src/test/pq_shared_policy_tests.cpp` (stub), `qa/rpc-tests/pq_shared_relay.py` (stub), its heading in `doc/pqready.md`
- Contract used or provided: fills the policy hooks and `HasPQSharedGroup`, the group test of `PQFeatureRelayRefusal` (§2.5 to §2.7).
- Steps:
  1. `AreInputsStandard` (`policy.cpp:263`): compute the roles once; MEMBER: `continue`. LEADER: today's push count check (`:291-305`).
  2. `GetPQSigOpCount(tx, view)` (`:451`): skip MEMBERs. The one-script form stays.
  3. (Done by IN-1: the height, its option and its start-up refusals.)
  4. `AcceptToMemoryPool`: after the inputs are cached (`main.cpp:2230`) and before the script checks, refuse a transaction with a group while `IsPQFeatureUsable(SHARED, nextBlockHeight)` is false. Do this also where standardness checks are off.
  5. After a reorganisation to below `H_U` the mempool keeps its transactions: it is policy. **The block template skips every transaction for which `PQFeatureRelayRefusal` answers at the template's height** (hook of IN-2a in `TestForBlock`). Older peers can still be connected then, and would refuse the block.
  6. Check the `getblockchaininfo` entry of §2.7: it appears by itself when `PQSharedBuilt()` is true.
- Acceptance criteria: `standardInputs` and `pqSigOps` of all vectors match. A regtest node with `H_U` set refuses a shared spend with the exact string and score 0, still accepts it in a block, and accepts it for relay one block later. 100 coins of one address count 20 policy sigops. `pq_shared_relay.py`: relay below and at `H_U`; after a reorganisation the template at `H_U - 1` holds no shared spend, and the one at `H_U` does. Rejected: a leader with an extra push (`bad-txns-nonstandard-inputs`). No limit constant changed (`git diff` on `policy.h` shows none).
- Reviews: two independent.
- Risks / traps: `AreInputsStandard` returns early for some P2SH inputs (`policy.cpp:357-363`), so inputs after it are not checked there. Leave it.

### SS-3: ycash6, signing helper and signrawtransaction
- Repo / base branch / worktree and branch name: ycash6 / `upgrade/pqready` / `wt/b7-ss-y6-sign`, `b7/ss-sign`
- Goal: one function that signs all groups of a transaction, and raw-transaction support.
- Depends on: SS-1, IN-2b (`rawtransaction.cpp`) / Can run beside: SS-2
- Owns files: `src/script/pqsharedsign.{h,cpp}` (stub from IN-2a), `src/rpc/rawtransaction.cpp`, `src/test/pq_shared_sign_tests.cpp` (stub), `qa/rpc-tests/signrawtransaction_pq_shared.py` (stub)
- Contract used or provided: provides
  `bool SignPQSharedGroups(const CKeyStore&, CMutableTransaction&, const std::vector<CTxOut>& spent, uint32_t branchId, unsigned int flags, std::vector<bool>& done, std::string& error)`: signs each address with two or more inputs, marks the inputs in `done`, verifies the result; and
  `size_t PQGroupInputBytes(const std::vector<CScript>& spentScripts)`: full size for the first coin of each address, 41 for each further one.
- Steps:
  1. Compute the digest from the transaction (scriptSigs do not matter), sign, fill the leader, clear the members, then verify all inputs of the group with new `txdata`.
  2. `signrawtransaction`: gather the spent coins for v4 too, if all are known (`:1246-1257`).
  3. New value of the existing fourth parameter: `"ALL|PQSHARED"`. Groups are shared, everything else is signed ALL. The default stays `"ALL"`, one by one: a raw transaction may have several signers and must not change form unasked. With `"ALL|PQSHARED"`, fail with `RPC_INVALID_PARAMETER` if any spent coin or its amount is unknown (a missing `"amount"` is read as 0 today, `:1187-1190`).
  4. If the given transaction already has a valid group, keep it: do not sign those inputs again and do not combine them.
  5. Report `complete` from a check of the finished transaction with all spent coins, not of the first copy `txConst`.
- Acceptance criteria: two PQ coins plus one P2PKH coin sign in one call and enter the mempool. A shared transaction given back with the default type returns the same hex and `complete: true`. Rejected: a group with one unknown amount; after changing an output, `complete: false` with an error on the leader. All old raw-transaction tests pass.
- Reviews: two independent (a signing path).
- Risks / traps: §4.1 trap. `CombineSignatures` takes the bigger side and would turn a member into a signed input if another copy has one.

### SS-4: ycash6, node wallet
- Repo / base branch / worktree and branch name: ycash6 / `upgrade/pqready` / `wt/b7-ss-y6-wallet`, `b7/ss-wallet`
- Goal: every plain wallet send shares by itself when it can, and pays the lower fee.
- Depends on: SS-2, SS-3, IN-8 (which follows CL-20) / Can run beside: SS-5, MS-6a, MS-6b, BZ-4
- Owns files: `src/wallet/asyncrpcoperation_common.{h,cpp}`, `src/wallet/wallet_tx_builder.{h,cpp}`, `src/wallet/wallet.cpp`, `src/wallet/rpcwallet.cpp`, `qa/rpc-tests/wallet_pq_shared.py` (stub), `src/test/pq_wallet_tests.cpp`
- Contract used or provided: uses SS-3's functions and `IsPQFeatureUsable`.
- Steps:
  1. Option `-pqsharesigs` (default 1, added by IN-1): 0 signs one by one. For the before/after measurement and as an off switch.
  2. `SignPQBuilderInputs` (`asyncrpcoperation_common.cpp:333-361`): groups first, then the rest. Keep the rule that no lock is held while signing, and the checks before and after.
  3. `PQFeeShape` (`:258`), `PolicySigOps` (`:286`) and `EnsurePQShapeStandard` (`:301`): price a group as one full input plus empty ones.
  4. `PQInputMarginalFee` (`:549`): a second form for a further coin of the same address (41 bytes). In coin selection (`wallet_tx_builder.cpp:672-676`) and in the merge (`rpcwallet.cpp:8664-8690`) the largest coin must beat the full price, each further one only the small price.
  5. `z_shieldcoinbase` from a PQ address (`rpcwallet.cpp:8069-8095`): the same sigop and size counting.
  6. `CWallet::CreateTransaction` (`wallet.cpp:8060-8090`), real and dummy signing.
  7. The Yugen leaf (`rpcwallet.cpp:6724-6737`). The bundle deposit stays one by one (§2.8).
  8. If the next block's rules change while signing, today's check already stops the send. Add `IsPQFeatureUsable` to it.
- Acceptance criteria: on regtest, sends of 1, 2, 10 and 50 coins of one address for both schemes use one signature and match the size table in §1. The fee equals the price of the final size: never lower, and at most one ZIP-317 action higher. `z_mergetoaddress` and `z_shieldcoinbase` of 100 coins work. Below `H_U`, and with `-pqsharesigs=0`, results equal today's. A YED coin at the same address is never pulled into a plain send. Rejected: a locked wallet; a coin spent during signing.
- Reviews: two independent.
- Risks / traps: coins worth less than a full input become spendable only as further coins. Do not select them alone.

### SS-5: ycash6, vault and Yellowback builders
- Repo / base branch / worktree and branch name: ycash6 / `upgrade/pqready` / `wt/b7-ss-y6-builders`, `b7/ss-builders` (and its pin twin of the same name on ycash-dd)
- Goal: YED transfers, vault spends and `vault_lock` share their holder and fee inputs.
- Depends on: SS-2, SS-3 / Can run beside: SS-4
- Owns files: `src/yellowback/txbuilder.{h,cpp}`, `src/yellowback/policy.cpp` (comment only, if needed), `src/rpc/vault.cpp`, `qa/rpc-tests/yellowback_pq_shared.py` (stub), the shim hashes of `txbuilder.*`
- Contract used or provided: uses SS-3.
- Steps:
  1. The builder signs input by input and passes no spent coins (`V4TxData`, `txbuilder.cpp:322-328`). Give the signer the full list, vault and carrier coins included.
  2. Replace the loops at `:350-360`, `:838-848` and `:1870-1877` with: groups first, then the remaining inputs. Sign the owner path and the carrier as today.
  3. `YedEstimatedSize` (`:47-61`), `PQFeeFollower` and `PickYecCoins` (`:96-130`): use `PQGroupInputBytes`.
  4. `vault_lock` from an address: `SignLockFromInputs` (`rpc/vault.cpp:2022-2041`), `DummySignedLockFrom` (`:2007-2015`) and the sigop count (`:1983`).
  5. Re-funding a set-signed spend (`:1011`): make the groups again after the inputs are final.
- Acceptance criteria: a YED transfer of 10 Falcon tokens with a fee coin at the same address uses one signature; with a fee coin at another PQ address, two. The module accepts both and the token balances are right. A vault claim with two PQ fee coins shares them beside the template input. The fee estimate covers the final size. Rejected: one changed token value.
- Reviews: two independent.
- Risks / traps: the index of the leader changes when a template or carrier input is inserted before it. Compute groups only when all inputs are in place.

### SS-6: ycash-dd, the consensus rule
- Repo / base branch / worktree and branch name: ycash-dd / `upgrade/pqready` / `wt/b7-ss-dd-rule`, `b7/ss-rule`
- Goal: the same rule as SS-1 on the v4.5.0 line.
- Depends on: SS-0, IN-4a. **Full twin: SS-1** / Can run beside: MS-7a, SS-10, IN-4b
- Owns files: `src/script/pqshared.{h,cpp}` (stub from IN-4a), `src/main.cpp`, `src/miner.cpp`, `src/vault/node.cpp`, `src/yellowback/policy.cpp`, `src/test/pq_shared_tests.cpp` (stub), `src/test/data/pq_shared_vectors.json` (copy), `qa/rpc-tests/pq_shared_blocks.py` (stub), `src/crypto/pq/README.md`, with SS-1 the manifest row and the shim hashes
- Contract used or provided: the same names as SS-1.
- Steps:
  1. As SS-1, steps 1 to 7. No Yugen version group: only `SAPLING_VERSION_GROUP_ID` has groups.
  2. `PrecomputedTransactionData` has only the form without spent coins (`interpreter.h:116-121`). Add a second constructor with them.
  3. Supply the spent coins at every verifying caller: `main.cpp:2038` (mempool), `:3382-3468` (`ConnectBlock`; build the list only if an input is empty), `miner.cpp:663`, `vault/node.cpp:181-193` and `:209`, `yellowback/policy.cpp:128`.
  4. Checkers with a null `txdata` have no role.
- Acceptance criteria: as SS-1, all vectors without the Yugen version group. A shared spend from the mempool is in the next block that this node makes. `git grep -n 'PrecomputedTransactionData txdata(tx)'` lists only signing code that the pull request names.
- Reviews: consensus = two independent, plus the four-part check.
- Risks / traps: a missed caller does not split the chain, it refuses a good transaction. `ConnectBlock` is the exception: a miss there **is** a split. `txdata` must not move after pointers to it are queued (`:3383`).

### SS-7: ycash-dd, policy
- Repo / base branch / worktree and branch name: ycash-dd / `upgrade/pqready` / `wt/b7-ss-dd-policy`, `b7/ss-policy`
- Goal: SS-2 on this line.
- Depends on: SS-6, IN-4b / Can run beside: MS-7b
- Owns files: `src/policy/pqsharedpolicy.{h,cpp}`, `src/test/pq_shared_policy_tests.cpp`, `qa/rpc-tests/pq_shared_relay.py` (stubs from IN-4a), its heading in `doc/pqready.md`
- Contract used or provided: §2.5 to §2.7.
- Steps: as SS-2 (`AreInputsStandard` `policy.cpp:232`, `GetPQSigOpCount` `:418`, mempool `main.cpp:1939-1949`). The miner's count (`miner.cpp:655`) follows by itself.
- Acceptance criteria: as SS-2. The parameter comparison of the lines is green.
- Reviews: two independent.
- Risks / traps: as SS-2.

### SS-8: ycash-dd, signing helper, signrawtransaction, node wallet
- Repo / base branch / worktree and branch name: ycash-dd / `upgrade/pqready` / `wt/b7-ss-dd-wallet`, `b7/ss-wallet`
- Goal: SS-3 and SS-4 on this line.
- Depends on: SS-7, IN-9; SS-3 and SS-4 as the source / Can run beside: SS-11, MS-8a
- Owns files: `src/script/pqsharedsign.{h,cpp}` (stub from IN-4a), `src/rpc/rawtransaction.cpp`, `src/wallet/asyncrpcoperation_common.{h,cpp}`, `src/wallet/asyncrpcoperation_{sendmany,mergetoaddress}.cpp`, `src/wallet/wallet.cpp`, `src/wallet/rpcwallet.cpp`, `src/test/pq_wallet_tests.cpp`, `qa/rpc-tests/{signrawtransaction_pq_shared,wallet_pq_shared}.py`
- Contract used or provided: as SS-3 and SS-4. `SignPQBuilderInputs` (`asyncrpcoperation_common.cpp:329`) gains the list of spent coins that ycash6's has.
- Steps: port SS-3, then SS-4. Two commits. Sites: `rawtransaction.cpp:1088-1135`, `asyncrpcoperation_sendmany.cpp:472`, `:1041`, `asyncrpcoperation_mergetoaddress.cpp:372`, `wallet.cpp:6151`, `rpcwallet.cpp:4952-4960`, `:5537-5544`. Its creators take no `txdata`: pass it only to the checker.
- Acceptance criteria: as SS-3 and SS-4, without the Yugen leaf.
- Reviews: two independent.
- Risks / traps: if one context is too small, split at the two commits.

### SS-9: ycash-dd, vault and Yellowback builders
- Repo / base branch / worktree and branch name: ycash-dd / `upgrade/pqready` / `wt/b7-ss-dd-builders`, `b7/ss-dd-builders` (and its pin twin of the same name on ycash6; SS-5's name is used up by then)
- Goal: SS-5 on this line.
- Depends on: SS-5, SS-8 / Can run beside: SS-11
- Owns files: `src/yellowback/txbuilder.{h,cpp}`, `src/rpc/vault.cpp`, `qa/rpc-tests/yellowback_pq_shared.py` (copy), the shim hashes of `txbuilder.*`
- Contract used or provided: uses SS-8.
- Steps: port SS-5. Sites: `txbuilder.cpp:360`, `:366`, `:744`, `:1719`; `vault.cpp:1068`, `:1960`, `:2010`.
- Acceptance criteria: as SS-5.
- Reviews: two independent.
- Risks / traps: as SS-5.

### SS-10: kogany, the consensus rule
- Repo / base branch / worktree and branch name: kogany / `upgrade/pqready` / `wt/b7-ss-kg-rule`, `b7/ss-rule`
- Goal: the same rule in kogany's verifier.
- Depends on: SS-0, IN-7a / Can run beside: MS-9, BZ-5, IN-11. The two new files can be written before IN-7a and the Zakura sync are merged
- Owns files: `crates/zakura-chain/src/transaction/sighash/pq_shared.rs`, `crates/zakura-script/src/pq_shared.rs` (stubs from IN-7a), `crates/zakura-script/src/pq_shared_tests.rs` (new), `testdata/yellowback/pq_shared_vectors.json` (its hash in the row IN-7a made), `qa/fuzz/vault/` (verdicts)
- Contract used or provided: `Error::PqShared` with the text of §2.5; `pub fn pq_share_roles(tx, spent) -> Option<Vec<PqShareRole>>`, used by SS-11.
- Steps:
  0. **After the Zakura sync** the cache is generic, `CachedFfiTransaction<T>`: a block's transaction arrives as a `TransactionHandle`, a mempool one as `Arc<Transaction>`. Write both files over `&Transaction`, so they compile before and after. Where a step or test starts from a block, use `BlockHandle` (`block.view().transactions()`), not `Arc<Block>`.
  1. `sighash/pq_shared.rs`: the digest, from the transaction, the branch ID and the spent coins. Reuse the private hash functions of `v4.rs:69-145` as `pub(super)`. `V4Sighash` is not available for a Yugen transaction (`v4.rs:172-177`), so do not build on it. `hashYugen` = BLAKE2b-256 with `ZcashYugenTxHash` over the transfer bytes (`tests/yugen_vectors.rs:128-131`).
  2. `zakura-script/src/pq_shared.rs`: roles and one digest per group. Compute the roles in `CachedFfiTransaction::new` and `new_on`, only if an input is empty, and keep the branch ID that `new_on` uses. Compute the digest at first use in `verify_input` (a `OnceLock`), which runs on a Rayon thread (`script.rs:75-79`), so no hashing is added to an async thread.
  3. `verify_input`: with `Flags::Pq`, apply §2.4. For a LEADER clear `StrictEnc` (§4.6).
  4. `YcashSignatureChecker`: field `shared: Option<[u8; 32]>`. In `check_pq_sig`, if set, require `raw_bits() == 0x11` and verify over it. `DepositSignatureChecker` has none.
  5. `is_script_failure` must be true for the new error. Add its text in `script_error_text.rs`.
  6. Check every caller of `is_valid_in` on the synced tree (line numbers of today: `script.rs:78`, `vault_mempool.rs:216`, `:227`, `:250`, `:280-301`, `ycash_standard.rs:883`, `crates/kogany-rpc/src/yed/live.rs:932`, `crates/kogany-rpc/src/yugen.rs:1072`): each must go through all inputs.
  7. Confirm how a mempool verdict is reused for a block (§4.2) and add a test. The synced block verifier also reads spent coins once per block (`parent_utxos`): the list given to the group code must still hold **every** input's coin, in input order.
- Acceptance criteria: all vectors pass, with the same `inputs` strings as the C++ lines. `is_valid` (no context) refuses a shared spend. `cargo tree` shows no new package and the common fork's revision is unchanged. Existing golden and spend vectors pass unchanged. A bundled Yugen deposit with two Falcon coins of one address is refused in a block, with ycashd's reason, in the three cases of SS-1. A property test for "no empty PQ input: same result" as in SS-1.
- Reviews: consensus = two independent, plus the four-part check.
- Risks / traps: clear `StrictEnc` for a LEADER only. A digest stored in `CachedFfiTransaction` belongs to one branch ID.

### SS-11: kogany, policy, template, RPC field
- Repo / base branch / worktree and branch name: kogany / `upgrade/pqready` / `wt/b7-ss-kg-policy`, `b7/ss-policy`
- Goal: SS-2 for kogany.
- Depends on: SS-10 / Can run beside: SS-8
- Owns files: `crates/zakura-consensus/src/transaction/check/pq_shared_standard.rs` (stub from IN-7a) and its tests
- Contract used or provided: §2.5 to §2.7, the same strings.
- Steps:
  1. `are_inputs_standard` (`:693`), `pq_sig_op_count` (`:233`).
  2. The block template uses the same count and the same refusal since IN-7a: test both, also after a reorganisation to below `H_U`.
  3. Fill the mempool refusal below `H_U` (score 0). The height is IN-6's.
  4. Check the `getblockchaininfo` entry.
- Acceptance criteria: vectors match for `standardInputs` and `pqSigOps`. The template's `sigops` for a shared spend equals ycashd's. The refusal has the same text and code as on ycash6. The parameter comparison is green.
- Reviews: two independent.
- Risks / traps: the file-path filter of the lint job skipped contract copies until CI-2 step 4. If that has not merged, run the RPC check by hand.

### SS-12: Cross-line tests and measurements
- Repo / base branch / worktree and branch name: ycash6 / `upgrade/pqready` / `wt/b7-ss-qa`, `b7/ss-qa`
- Goal: prove that the three nodes agree, and replace the estimates of §1 with measurements.
- Depends on: SS-2, SS-4, SS-5, SS-7, SS-9, SS-11. The part without YED can run before SS-5 and SS-9 / Can run beside: MS-10, BZ-6
- Owns files: `qa/rpc-tests/pq_shared_cross_line.py`, `src/bench/pq_shared.cpp` (stubs from IN-2a), the heading "Shared signatures, measured" in `doc/pqready.md`
- Contract used or provided: all of §2.
- Steps:
  1. Network of ycash6, ycash-dd and kogany. Each mines blocks with shared spends made by the others' format. Same tip and same UTXO hash.
  2. The hand-made blocks of SS-1's `pq_shared_blocks.py`, given to kogany and ycash-dd too.
  3. Coinbase: a group of mature PQ coinbase coins before step 1, with the shielding rule on (allowed only without transparent outputs), and after step 1. **One immature coin in the group: REFUSED, `bad-txns-premature-spend-of-coinbase`, on three lines.**
  4. A reorg across PQREADY: the shared spend leaves the mempool.
  5. The network split: a 6.25.0-beta6 node beside three new ones; record its refusal, its score and its tip.
  6. Measure size, fee, signing time and block verification time for 1, 10 and 50 coins, both schemes, `-pqsharesigs=0` and `1`.
- Acceptance criteria: all three lines give the same verdict in each case. The table is in the document, with machine, compiler and flags. The connect time of a block near 2 MB of member inputs is measured against a block of the smallest inputs valid today (P2SH `OP_TRUE`, 43 bytes each) and is not more than 10 % slower.
- Reviews: one independent.
- Risks / traps: standardness checks are off on regtest by default; run the policy cases with `-acceptnonstdtxn=0`.

### SS-13: Release gate, replay and rollout
- Repo / base branch / worktree and branch name: workspace / `upgrade/pqready` / no code; the release train and its record
- Goal: show that the old chain still validates, then switch sharing on in the right order. **No separate work: TR-8b does steps 1 and 2, TR-12 sets `H_U`, TR-13 does the rest.** The criteria stay here.
- Depends on: SS-12 and the release candidates of all lines / Can run beside: the same gate of Bonsai and multisig (one replay serves all three)
- Owns files: the release train file and the values of `H_U` in `chainparams.cpp` (both C++ lines) and `parameters/ycash.rs`, set together in one small change set
- Contract used or provided: `H_U` for the fast testnet.
- Steps:
  1. Replay of the fast testnet from before 510,400, with script checks on (no checkpoint or assumed-valid skipping): ycash6 and kogany to the tip, **ycash-dd to 513,487 only** (it has no Yugen, which starts at 513,488).
  2. During the replay, count the inputs that spend a PQ coin with an empty scriptSig. The count must be 0.
  3. Update all nodes, light-wallet backends and explorers, then the seed and the pool last. Check each version by RPC.
  4. The peer minimum rises at `H_U`, in the same release.
  5. `H_U` passes. Send one shared spend, check it on all lines, then allow the clients.
- Acceptance criteria: the comparison table T.1.5 of test-and-release.md holds: block hashes on all lines to the heights above, `gettxoutsetinfo` on the C++ lines, and for kogany, which has no such call, the state hashes, pools and address samples named there. Count 0. No beta6 peer is connected from `H_U` on. The first shared spend confirms, and all nodes have the same tip 10 blocks later.
- Reviews: the lead architect signs off on `H_U`.
- Risks / traps: one forgotten node stops at the first shared spend. The replay must run the final binaries.

### SS-14: Documents for all three features
- Repo / base branch / worktree and branch name: workspace / `upgrade/pqready` / `wt/b7-docs`, `b7/docs`
- Goal: record the three rules where the next reader looks. SS-0, MS-1 and BZ-1 do not touch these files, so they need not wait for the rename.
- Depends on: SS-0, MS-1, BZ-1, RN-2 / Can run beside: all but ZS-11 (same file, which follows)
- Owns files: `docs/mapping.md` (§26, new rows), `docs/plans/yellowback-quantum-spec.md` (a new part of §2 on shared signatures, and the one-line amendment of R-B1 for multisig; BZ-1 has written its own two parts)
- Contract used or provided: copies §2 of this section; the generated specs follow with `make spec-prefix`.
- Steps:
  1. Shared signatures: rows for the empty scriptSig rule, `0x11`, the placeholder trap of `vault/node.cpp`, and the difference from Zakura's NU9 rule.
  2. Multisig: Zcash's `OP_CHECKPQSIGADD` against our opcode; the 520-byte reason; the kogany address trap (`address_variant`). R-B1 (one executed check per script) still holds; the counter now also counts `OP_CHECKPQMULTISIG`.
  3. Bonsai: the two predicates `IsKnownScheme` and `IsPlainScheme`, and why the first stays `{1, 2}`.
  4. Coins made before the update: one row for the pass of IN-11 and IN-12, in neutral words.
- Acceptance criteria: `make spec-check` passes. Each new row has a `path:line` citation.
- Reviews: one.
- Risks / traps: append rows, do not reorder.

## 7. Open decisions

- **SS-O1** is merged into **IN-O1** (00-integration.md §9): the value of `H_U`. Consensus stays at 510,400 as ruled.
- **SS-O2. An RPC field that names the leader of a member input.** Recommendation: no. Readers can see the empty scriptSig and the address. What would change it: an explorer that has no spent-output data and must explain such an input. Nothing is blocked.

## 8. Unverified

- Kogany's reuse of a mempool verdict for a block (§4.2). SS-10 step 7.
- How YEW learns the height through lightwalletd. The clients section plans a height table per network (its CL-7). That table must hold **`H_U`**, not 510,400.
- That the Python framework's `CTransaction` can write a Yugen version group transaction; if not, SS-0 adds it.
- All times. Older measured values, for orientation: one verification takes 247 µs (SLH-DSA) and 26.5 µs (Falcon) on an Apple M5 (`docs/plans/yellowback-quantum-plan.md:377`).
