# Integration (IN): one contract, one foundation, one graph

This section joins the others: SS (shared-signatures.md), MS (falcon-multisig.md), BZ (bonsai.md), CL (clients.md), RN / KG / CI / RF (maintenance.md),
TR (test-and-release.md) and ZS (zakura-sync.md). **Where a name, number or file owner here differs from another section, this section wins.**

Code read at `origin/upgrade/pqready`: ycash6 `70063b524`, ycash-dd `4f25f8fb5`, kogany `a3fae43dd`, zakura-common-ycash `55d7c3c4`. Paths without a repository are ycash6. Nothing was built or run.

The Zakura sync is zakura-sync.md, ZS-1 to ZS-11. "SN-n" is an item of the security notes, a private file that is not published before the fixes ship. kogany and common-fork line numbers here are of today's tips; they move with the sync, so search by name.

## 1. How it fits

1. **Contracts first.** Three packages without code dependencies write the oracles: SS-0, MS-1, BZ-1. Wallets and nodes build against their vectors.
2. **Then a foundation on each node line** (IN-1 to IN-13). It adds every constant, parameter, flag, error, RPC field and hook the three features need, plus **empty files** for the features to fill. It changes no behaviour, and tests prove that.
3. **Then the three features in parallel.** Each fills its own files. After the foundation, SS, MS and BZ need **no merge order among themselves** on ycash6 and ycash-dd. §6.5 lists the few files that still force one.
4. ycash6, ycash-dd and the clients never wait for the Zakura sync. Only the common fork's hooks (IN-5, after ZS-2) and kogany's (IN-6, IN-7a, IN-7b, on the sync's branch) do.

**Three words.** *Consensus height*: from here a block that uses the feature is valid. *First-use height* `H_U`: from here our nodes relay and mine it, our wallets make it, and old peers are cut off. *Built*: a compile-time switch per feature and line, false in the foundation, set by the feature's own package.
*Line*: one of the three node programs, ycash6, ycash-dd, kogany. *Twin*: the same change on the other C++ line (§6.1).

## 2. The frozen contract

Changing a row needs a change to this table first. "Source" is the section that explains it.

### 2.1 Consensus constants

| Name | Value | Source |
|---|---|---|
| Scheme bytes | `SCHEME_SLH_DSA_SHA2_128S` 1, `SCHEME_FN_DSA_512` 2, **`SCHEME_BONSAI` 3** | BZ §4.1 |
| `pq::IsKnownScheme` | `{1, 2}`, unchanged. Vault owners, YED mint owners, price tags, channels | BZ §5 |
| **`pq::IsPlainScheme`** (Rust `is_plain_scheme`) | `{1, 2, 3}`, a constant, the same on all lines and at all heights. Coins, addresses, groups | BZ §5 |
| Key, signature sizes | 32 / 7,856; 897 / 666; **40 / 7,812** | BZ §4.1 |
| Opcode | **`OP_CHECKPQMULTISIG` `0xc3`** | MS §3.1 |
| Multisig output | `20 <policyHash:32> 52 c3` | MS §3.2 |
| Multisig policy | `k ‖ n ‖ n × 32`, hashes ascending; tag `YcashPQMultisig1`; `MAX_PQ_MULTISIG_KEYS` 16 | MS §3.2 |
| Multisig hash type | `0x01` only | MS §3.3 |
| Shared hash type | **`SIGHASH_PQ_SHARED` `0x11`** | SS §2.3 |
| Shared digest | BLAKE2b-256, personalization `YcashPQShare` ‖ LE32(branch ID); 288 bytes, or 320 with `hashYugen` | SS §2.3 |
| Spent-coins hash | BLAKE2b-256, personalization `YcashPQSpentCoin` | SS §2.3 |
| Bonsai context | `YcashT` | BZ §4.1 |
| Script flags | `SCRIPT_VERIFY_PQ_FALCON` 1<<12 and `SCRIPT_VERIFY_PQ` 1<<13 exist; **`SCRIPT_VERIFY_PQ_BONSAI` 1<<14** (Rust `PqBonsai`). Shared signatures and multisig have **no** flag of their own: they come with `SCRIPT_VERIFY_PQ`, multisig also needs the Falcon flag | SS D6, MS §3.1, BZ §4.2 |
| Executed checks per script | one, counted over `0xc2` and `0xc3` together | MS §3.3 |

### 2.2 Heights and versions

| Name in C++ | kogany | Fast testnet | Other public networks | Regtest option / kogany key |
|---|---|---|---|---|
| PQREADY (exists) | exists | 510,400 | none | exists |
| `pqBonsaiHeight` | `pq_bonsai_height` | **510,400**, set by BZ-3 and BZ-5 | none | `-pqbonsaiheight=<h>` / `pq_bonsai_height`. Not on ycash-dd |
| `nPQFeaturesUseHeight` | `PQ_FEATURES_USE_HEIGHT_FAST` | **`H_U`**, set at the cut by TR-12 | 0 | `-pqfeaturesuseheight=<h>` / `pq_features_use_height` |
| `nPQFeaturesProtocolVersion` | `PQ_FEATURES_PROTOCOL_VERSION_FAST` | **270400** | 0 | `-pqfeaturesprotocolversion=<v>` / `pq_features_protocol_version` |

- Shared signatures and multisig have no height parameter: PQREADY's height is theirs (for multisig also Falcon's, which is never later on a public network).
- `H_U` has this one name in every document and `nPQFeaturesUseHeight` is its one name in C++. `nPQSharedRelayHeight`, `IsPQSharedUsable` and `PQ_BONSAI_PROTOCOL_VERSION` of earlier drafts are withdrawn.
- 0 means "from the consensus height". A value between 1 and PQREADY's height is refused at start. While `H_U` is not yet set on the fast testnet in the code, the tree must not be released: the release guard `qa/yellowback-release-heights.sh` refuses a 6.25.0-beta7 build unless the value is above 536,224. IN-1 and IN-3 add that check.
- Constant `PQ_FEATURES_PROTOCOL_VERSION = 270400` in `src/version.h`.
- Params-tool keys: `pq_features_use_height`, `pq_features_protocol_version` on three lines; `pq_bonsai_height` line-optional, absent on ycash-dd.
- **No new height is recorded in any block database** (BZ §5 rule 3).

### 2.3 Functions every feature calls

```cpp
enum class PQFeature { SHARED, MULTISIG, BONSAI };
bool IsPQBonsaiActive(const Consensus::Params&, int nHeight);                     // consensus
bool IsPQFeatureActive(const Consensus::Params&, PQFeature, int nHeight);         // consensus, built and height
bool IsPQFeatureUsable(const Consensus::Params&, PQFeature, int nNextHeight);     // Active && nNextHeight >= nPQFeaturesUseHeight
bool IsPQCoinbaseScript(const Consensus::Params&, int nHeight, const CScript&);   // replaces the form without a height
```
kogany: `is_pq_feature_active`, `is_pq_feature_usable` on `Network`, and `is_pq_coinbase_eligible(network, height)`.
**Consensus code uses `Active` only. Relay, block templates and wallets use `Usable` only.** A review of any package checks this first.
A template asks for **every transaction it takes from the mempool** (`PQFeatureRelayRefusal` at the height of the block), not only for payees: after a reorganisation to below `H_U` the mempool may still hold a transaction with a new form, and older peers can still be connected.

The types and calls of the hooks, exactly:

```cpp
// src/script/pqshared.h. Includes no other header of src/script except script.h; forward-declares PrecomputedTransactionData.
enum class PQShareRole { NONE, LEADER, MEMBER };
enum class PQPrecheck { CONTINUE, ACCEPT, REFUSE };   // REFUSE sets *serror
struct PQSharedData { std::vector<PQShareRole> roles; uint256 hashSpentCoins; };
std::optional<PQSharedData> ComputePQShared(const CTransaction& tx, const std::vector<CTxOut>& spent);
PQPrecheck PQSharedPrecheck(const CScript& scriptSig, const CScript& scriptPubKey, unsigned int flags, PQShareRole role, ScriptError* serror);
// src/policy/pqfeatures.h. Returns the reject reason of §2.4, or nothing. Tests in the order shared, multisig, Bonsai.
std::optional<std::string> PQFeatureRelayRefusal(const CTransaction& tx, const std::vector<CTxOut>& spent, const Consensus::Params&, int nNextHeight);
// its three parts: a form test only, no height. Each is false while its feature is not built.
bool HasPQSharedGroup(const CTransaction& tx, const std::vector<CTxOut>& spent);   // src/policy/pqsharedpolicy.h
bool HasPQMultisigInput(const std::vector<CTxOut>& spent);                         // src/policy/pqmultisigpolicy.h
bool HasPQBonsaiInput(const std::vector<CTxOut>& spent);                           // src/policy/pqfeatures.h, complete from the start
```

### 2.4 Errors and reject reasons

| Name | Text |
|---|---|
| `SCRIPT_ERR_PQ_SHARED` | `OP_CHECKPQSIG shared signature group not valid` |
| `SCRIPT_ERR_PQ_MULTISIG_POLICY` | `OP_CHECKPQMULTISIG policy malformed` |
| `SCRIPT_ERR_PQ_MULTISIG_HASH` | `OP_CHECKPQMULTISIG policy does not match the output` |
| `SCRIPT_ERR_PQ_MULTISIG_KEY` | `OP_CHECKPQMULTISIG key not in the policy or out of order` |
| `SCRIPT_ERR_PQ_MULTISIG_SIG` | `OP_CHECKPQMULTISIG signature invalid` |

In this order after `SCRIPT_ERR_PQ_COUNT` (`src/script/script_error.h:65`). Vectors match by name, never by number. Bonsai adds none: it uses `SCRIPT_ERR_PQ_SCHEME`.

Mempool, below `H_U`, REJECT_NONSTANDARD, score 0, also where standardness checks are off: `pq-shared-signature-not-yet`, `pq-multisig-not-yet`, `pq-bonsai-not-yet`, tested in this order. **Outputs** of the new forms are non-standard below `H_U`: `scriptpubkey`, score 0, only where standardness checks are on.
A coinbase or bundle payee at a Bonsai address is refused by templates and relay below `H_U`, with today's texts for an inactive scheme (`src/miner.cpp:128`, `src/rpc/mining.cpp:1211`, `src/yugen/state.cpp:594-596`): a beta6 node rejects such a **block**, because the chain is past step 2.

### 2.5 RPC

`rpcversion` 15 in `YELLOWBACK_RPC_VERSION`, `YUGEN_RPC_VERSION` and `YED_RPC_VERSION`. Only IN-1, IN-3 and IN-6 edit them.

`getblockchaininfo.pqfeatures`, the only new object for the three features, on all lines:

```json
"pqfeatures": {
  "peerminimum": 270400,
  "sharedsignatures": {"height": 510400, "useheight": 540000, "nextblock": false},
  "multisig":         {"height": 510400, "useheight": 540000, "nextblock": false, "maxk": 5, "maxn": 16},
  "bonsai":           {"height": 510400, "useheight": 540000, "nextblock": false}
}
```
(540000 is an example for `H_U`.) `height` is the consensus height. `useheight` = max(`height`, `nPQFeaturesUseHeight`). `nextblock` = `IsPQFeatureUsable(tip + 1)`. **Clients read only `nextblock`** to decide, and `useheight` for a countdown.
An entry is absent where the network has no height, or the line has not built the feature: Bonsai is absent on mainnet and on ycash-dd. The object is absent on a network without PQREADY and on every node before beta7. `peerminimum` is 0 where there is none.

Other names: `getnewaddress "pqbonsai"`; `pqmultisig_*` (MS §4.3); `signrawtransaction` hash type `"ALL|PQSHARED"` (SS-3); `validateaddress.pqmultisig {policyhash, k, n}`; script type `pqmultisig`; `saplingNoDeposit` (RN).
Value pools: new pool id `pq_multisig`; Bonsai is part of `transparent_pq` with its own row in `pq_by_scheme`. There is **no** pool id `pq_bonsai`.

### 2.6 Addresses and stored forms

| Item | Value |
|---|---|
| Bonsai address | `sqb` `4D DC 8C`, `tqb` `4F 64 A1`, `rqb` `4C 54 77` |
| Multisig address | `sqk` `4D DD 99`, `tqk` `4F 65 AE`, `rqk` `4C 55 84` |
| Refused by every decoder | `ybb`, `ytb`, `yrb`; `ybk`, `ytk`, `yrk` |
| ycash-dd | decodes `…k`, not `…b` |
| Address index | Bonsai: the type of today's post-quantum key, key `Hash160(3 ‖ keyHash)`. Multisig: new type `P2PQMULTISIG`, 5 on ycash6 and 4 on ycash-dd, key `Hash160(2 ‖ policyHash)`; kogany disk variants 8 and 9 |
| Value-pool record | two more amounts, `pq3` and `multisig`. **Version 1 is written while both are 0, version 2 otherwise.** Both are read. So a directory stays readable by beta6 until the first such output exists. The same rule in kogany (`transparent_pools.rs:160-162,286-309`) |
| Coins of the new forms made **before** the update | beta6 did not know the two forms, so it wrote no address row for them and counted them as `transparent_ecc`. Every node that is updated in place makes this good **once, at start, before it connects a block** (IN-11, IN-12, IN-13), and again if beta6 has written to the directory in between. This can be exact, because no such coin can have been spent under beta6: the pass finds all of them in the coin set. The result equals a fresh sync |
| Wallet record, new types | `pqkey2` / `cpqkey2`: a post-quantum key with `role` (0 own, 1 co-signer) and `mode` (0 regular, 1 custody). Used for **Bonsai keys and co-signer keys**. `pqkey` stays for the rest |
| | `pqmultisig`: a policy, by policy hash. `pqsigcount`: a key's signature counter |
| Seed derivation | today's `DerivePQSeed(seed, scheme, index)`: 48 bytes, 60 for scheme 3. **Co-signer keys use an HKDF label of their own, `"Ycash PQ multisig key"`, with an index from 0** (multisig specification 4.1), not an index range: yew already uses indexes from `0x80000000`. Never index `0xffffffff` (`PQ_INDEX_NONE`, `src/pqkey.h:40`) |
| Partial transaction | magic `YPMT` (MS §4.4) |

**Why new record types.** beta6 stops with "post-quantum key corrupt" on a scheme it does not know, and treats that as a corrupt wallet (`src/wallet/walletdb.cpp:1069-1074`, `:1331-1334`). It also takes "highest index held + 1" as the next receive index (`src/wallet/wallet.cpp:1090-1095`),
so a co-signer key in a `pqkey` record would push an ordinary receive key into the co-signer range. An unknown record type is skipped (`walletdb.cpp:1257`). The new types avoid both, in beta6 and in our own code.

### 2.7 Vector files

| File | Master | Made by | Copies |
|---|---|---|---|
| `pq_shared_vectors.json` | ycash6 `src/test/data/` | SS-0 | ycash-dd `src/test/data/`, kogany `testdata/yellowback/`, yew `core/tests/vectors/` |
| `pq_multisig_static.json` | workspace `scripts/data/` | MS-1 | the three above, ycash6, zakura-common-ycash |
| `pq_multisig_spends.json` | ycash6 | MS-2 | as the first, zakura-common-ycash |
| `pq_bonsai_kat.json` | ycash6 | BZ-1 | kogany, yew |
| `pq_bonsai_vectors.json` | ycash6 | BZ-1 | **ycash-dd** `src/test/data/` (the whole file), kogany, yew; the addresses also lightwalletd-dd, ycash-infra |
| `pq_combined_vectors.json` | ycash6 | TR-5a | ycash-dd, kogany, yew |
| `sapling_no_deposit_vectors{,_2}.json` | ycash6 | RN-3 | kogany |

Copies are byte-identical and checked by hash. ycash-dd runs each row that needs the flag `PQ_BONSAI` without that flag and must refuse it. `shared_sig_vectors.json`, `pq_multisig_vectors.json` and "scheme 3 rows in `yellowback_pq_vectors.json`" are withdrawn names.

## 3. Interactions

"Test" names the package that proves the row. "TR-5" is the combined vector file: TR-5a writes it, TR-5b runs it on every line. TR-6 is the mixed network.

| # | Combination | Required behaviour | Test |
|---|---|---|---|
| X-1 | A shared group of Bonsai coins | Valid. A group is byte-equal `TX_PQPKH` scripts with an `IsPlainScheme` number. The Bonsai signature signs `sharedDigest` with the context `YcashT`. Ten coins: 7,945 + 9 × 41 = 8,314 bytes of inputs (computed) | TR-5, BZ-6 |
| X-2 | The same, Bonsai flag off (below its height, mainnet, ycash-dd) | Leader `SCRIPT_ERR_PQ_SCHEME`, transaction invalid. All inputs empty: `SCRIPT_ERR_PQ_SHARED` | TR-5 |
| X-3 | A group of scheme 2 and coins of scheme 3 of the same owner | Two groups: other script, other group. A member never crosses | TR-5 |
| X-4 | Multisig inputs beside a group | Valid. Each multisig input is checked alone, with its own k signatures. The group's message covers the multisig coins too, so it is signed when all inputs are final. Our wallets do not build this mix | TR-5 |
| X-5 | Empty scriptSig on a multisig coin | Invalid, `SCRIPT_ERR_INVALID_STACK_OPERATION`. A multisig coin is never in a group | TR-5 |
| X-6 | `0x11` as hash type inside a multisig | Invalid, `SCRIPT_ERR_SIG_HASHTYPE`, also in blocks | MS-2 |
| X-7 | Scheme 3 (or 1) in a multisig | Invalid, `SCRIPT_ERR_PQ_SCHEME`: the opcode takes `0x02` only | MS-2, TR-5 |
| X-8 | One Falcon key in an `sqf` address and in a policy | Allowed. Signatures do not carry over: §4.1, §4.2 | MS-2 |
| X-9 | `0xc2` and `0xc3` in one executed script | `SCRIPT_ERR_PQ_COUNT` | MS-2 |
| X-10 | Vault owner or intent owner of scheme 3 or a policy hash | Not a template, so an ordinary output, at every height | BZ-3, MS-3, MS-9 |
| X-11 | YED at an `sqb` or `sqk` script | Refused: `bad-yed-holder`. A Falcon YED transfer with several tokens of one address **may** share | BZ-3, MS-3, MS-9, SS-5 |
| X-12 | A group that holds YED coins and plain YEC of one key | Valid, and one signature releases both. Wallets keep the two apart as today; the signer sees all coins | SS-5 |
| X-13 | Coinbase to `sqb` | Allowed, §2.4 for the time below `H_U` | BZ-3, BZ-6 |
| X-14 | Coinbase to `sqk` | Refused from step 2: `bad-cb-pq-only-output-not-pq` | MS-3, MS-9 |
| X-15 | A group of matured coinbase coins; the same with one coin too young | Valid. With one immature coin the transaction is refused: `bad-txns-premature-spend-of-coinbase`. Maturity and shielding rules act per coin | SS-12 |
| X-16 | The no-deposit rule | Independent: it reads only the Sapling balance. Any of the new spends **into** Sapling is refused from 536,224; one **with** Sapling spends stays valid, and `sharedDigest` covers the Sapling parts | TR-5 |
| X-17 | Yugen transaction (version group Yugen) | A leaf may share; `hashYugen` is in the message. A **bundled** deposit never shares, and takes no `sqb` or `sqk` coin | SS-1, SS-10, BZ-6 |
| X-18 | Set-signed vault spend with shared fee inputs | Valid. The set signs with ANYONECANPAY first, the group last | SS-5 |
| X-19 | x402 payer | Unchanged: `signrawtransaction` shares only with `"ALL\|PQSHARED"`. The x402 checker refuses an input without a signature | SS-3, CL-23f |
| X-20 | Reorganisation below a consensus height | Mempool drops what is no longer valid. Below `H_U` only: nothing is dropped, but **block templates skip** every transaction that uses a new form (§2.3) | SS-2, TR-6 |

**Budgets together.** Policy signature operations of a transaction: `20 × (groups + single post-quantum inputs + owner paths) + 20 × Σk + ordinary operations`, at most 4,000. So 200 units. Consensus counts none of them.
Size is what is left: a transaction of 100 SLH-DSA coins as one group and one 2-of-3 input has 7,981 + 99 × 41 + 3,293 = 15,333 bytes of inputs and counts 20 + 40 = 60 (computed). The per-input limits stay: 9,000 bytes for relay, 10,000 for consensus, 520 per element.
A block's verification work is bounded by bytes: a new signature costs at least 672 bytes (multisig) of input data. The largest cost per block stays the one spec R-B1 already accepts (staged SLH-DSA signatures); TR-10 measures it.

## 4. Review against an attacker

### 4.1 Can anything unlock a second coin?

A member input passes without a check of its own, so the question is what a leader's signature can be.

| Attempt | Why it fails |
|---|---|
| Use an ordinary signature (any hash type, also `0x11`) as the leader | The leader must end in `0x11` **and** verify over `sharedDigest`. The ordinary digest starts from the personalization `ZcashSigHash` ‖ branch ID (`src/script/interpreter.cpp:1541-1544`), the shared one from `YcashPQShare` ‖ branch ID. Equal digests would be a BLAKE2b-256 collision |
| Use a shared signature as an ordinary one | same, the other way. Old code would hash `0x11` as "all" (`:1511-1521`), over the other personalization |
| Use a signature of another epoch | the branch ID is in both personalizations. The mempool's second try with the previous ID only chooses an error text (`src/main.cpp:3267-3284`) |
| Use one from another network | the mainnet-derived testnets have branch IDs of their own (`src/chainparams.cpp:718-730`); elsewhere the outpoints differ, and field 3 covers them |
| Use a multisig signature | it is an ordinary ZIP-243 signature with `0x01` over another scriptCode |
| Use a Yugen deposit signature | other message, and `0x01` only |
| Add a coin of the same address to a signed transaction | `hashPrevouts`, `hashSpentCoins`, `hashSequence` all change |
| Lie to the signer about a coin's value or script | field 4 covers every coin's value and script |
| Skip the leader's check | the leader has a non-empty scriptSig, its script is the fixed 35 bytes, so exactly one `OP_CHECKPQSIG` runs and its result is the script's result. The scriptSig is push-only, so it cannot do anything else |
| Get a caller to check only the members | every caller must check all inputs. `RecheckPQScripts` skips inputs whose coin is missing (`src/vault/node.cpp:201`); there the leader's digest is computed with an empty placeholder, so the leader fails and the transaction is dropped. SS-1 makes this an explicit error |
| Change the transaction ID | not worse than today. A member's scriptSig has one valid form. A leader's can get extra pushes in a **block** only: relay demands the exact count, minimal pushes and a clean stack |

**Result: no way found.** One bound to add to the tests: `hashSpentCoins` hashes the script of **every** spent coin, up to 10,000 bytes each, before the scripts run. It runs once per transaction, only if a post-quantum coin has an empty scriptSig, and the node has just loaded those bytes from disk, so the cost is linear in work already done. SS-12 measures it with large scripts.

### 4.2 The multisig opcode

| Question | Finding |
|---|---|
| Can someone outside the policy change a spend? | Only add junk pushes below the arguments, in a block. Relay refuses it: `4k + 1` pushes, minimal pushes, clean stack. The clean-stack flag also covers the case where `AreInputsStandard` stops early at a P2SH input (`src/policy/policy.cpp:357-363`) |
| Can a signer? | Yes: a new signature, or another set of k signers, gives a new transaction ID. Falcon is randomised, so this cannot be avoided. MS §6 tells users |
| Is the Falcon encoding unique? | One fixed length, a canonical decoder and zero padding (`src/crypto/pq/falcon/ycash_falcon_verify.c`). The same code as for single keys, not a new question |
| Unused keys | shown as hashes. An invalid hash is a seat that can never sign: it can block, never steal. The same person can hold two seats, and nobody can detect that. The joining screen must say so |
| Can hashes be confused? | `keyHash` hashes `0x02 ‖ key`; `policyHash` hashes `YcashPQMultisig1 ‖ …`. The first bytes differ (0x02, 0x59) |
| Can a crafted policy collide with an honest one? | needs a SHA-256 collision; 32-byte hashes were chosen for this |
| Order and duplicates | keys strictly ascending in the policy, signers strictly ascending by position. One key cannot count twice |
| `k = 0`, `n = 0`, `k > n`, trailing bytes | refused in step 5 before any hashing of keys |
| Work before failure | at most one failing verification per input, after at most k − 1 good ones. A transaction is capped at 200 verifications by the 4,000 rule, about 5 ms (computed from 27 µs) |
| Consensus and relay limits differ | k = 6 is valid in a block and not relayed. Wallets refuse to make it |

**Result: sound as specified.** Two additions: the record type of §2.6 for co-signer keys, and the sentence about two seats.

## 5. Settled here

| Question | Options | Choice and reason |
|---|---|---|
| Three merge orders in three sections | an order; a foundation with stubs | foundation. Every order made one feature wait for the slowest review |
| One RPC object or three | `pqfeatures`; `pqMultisig` and others | one, as ruled. It gives consensus and first-use height per feature |
| Outputs below `H_U` | relay them; hold them back too | hold back. One rule for spends and outputs, and nobody parks coins that cannot move yet |
| Bonsai on ycash-dd | set the height and refuse to start; leave it out | leave it out. See bonsai.md §3 |
| YED sharing | none; node only; everywhere | node only (SS-5). YEW keeps one signature per input in beta7 (CL §2.4 rule 5). Both are valid; a later release aligns them |
| Pool id for Bonsai | own id; a row by scheme | a row, as the other schemes have |
| Who bumps `rpcversion` | TR-1 to TR-3; the features; the foundation | the foundation. TR-1, TR-2, TR-3 are now names for IN-1, IN-3, IN-6 |
| Coins of the new forms made under beta6 | (a) tolerate a missing row when the coin is spent; (b) a one-time pass at start that adds the rows; (c) a full reindex | **(b), with (a) as a safety net on kogany.** (a) alone never stops the node, but the balance of the address stays too small while the coin is unspent, and its history has a hole for good. (c) is right, but it is a full sync for every node, it depends on an operator knowing that it is needed, and it is needed again after each step back to beta6. (b) gives the right balance, received total and history, because all such coins are still unspent (no beta6 node accepts a spend of them). It costs one walk over the coin set |
| Consensus from 510,400 or from `H_U` | `H_U` would close the time in which one line follows a block the other refuses | **510,400** (lead architect). The rollout order closes that time instead: the seed and the pool move last (test-and-release.md T.4) |

## 6. Who owns which file

### 6.1 Rules

**Closed files.** After the foundation, a file marked **closed** is edited by nobody until TR-12, except for the single lines named. A feature that finds it needs a closed file asks for a change to the foundation and does not edit it. All new files are created empty, and listed in the build files and in the test runner, by the foundation.

**Files both C++ lines keep equal.** ycash6 and ycash-dd compare themselves in the push tier ("Cross-line identity") with the list `qa/yellowback-cross-line.manifest`. An `identical` path has the same bytes on both lines. A `tree` (`src/crypto/pq`, `src/vault`, `src/yellowback`) has the same files with the same bytes, except files marked `shim`, which may differ, but only
at the two SHA-256 values written in the manifest and in `qa/yellowback-cross-line-allow.txt`. The manifest itself is `identical`. A pull request is compared with the branch of the **same name** on the other line while that branch has an open pull request (`qa/yellowback-other-line-branch.py`), else with `upgrade/pqready`. So:

1. A pull request that changes an `identical` file, or a `tree` file that is not a shim, has a **full twin**: a pull request on the other line, **with the same branch name**, that makes the same change. Both are green before either merges. They merge back to back, ycash6 first.
2. A pull request that changes only a **shim** on its own line has a **pin twin**: a pull request on the other line, with the same branch name, that changes only the hashes in the manifest and in the allow file. The package that needs it makes it.
3. A new vector file gets its manifest row from the package that brings it to the **second** line; the first line gets a pin twin.
4. On ycash6 each of these also checks that `qa/yugen/cross-line-delta.patch` still applies in reverse (`qa/yellowback-audit.sh`), and regenerates it if not.
5. The manifest, the allow file and that patch are the one exception to "closed".

| What | Kind | Packages |
|---|---|---|
| params tool, its test, `qa/test_yellowback_release_heights.py` | identical | RN-3 with RN-4; IN-1 with IN-3 |
| `src/crypto/pq/scheme.*` and the new stubs under `src/crypto/pq` (tree); `src/vault/node.cpp` (shim) | full twin | IN-2a with IN-4a |
| `src/crypto/pq/bonsai.cpp`: **a shim from IN-2a on**. ycash-dd keeps the stub for good. `bonsai.h` stays identical | pin twin on ycash-dd | BZ-2, BZ-3 |
| `src/pqkey.*`, `src/crypto/pq/sign.*` | full twin | BZ-4 with **BZ-7** |
| `src/vault/node.cpp`, `src/yellowback/policy.cpp` (shims); the row for `pq_shared_vectors.json` | full twin | SS-1 with SS-6 |
| `src/yellowback/txbuilder.*` (shims) | pin twin each | SS-5 on ycash6, SS-9 on ycash-dd |
| rows for the two multisig vector files | full twin | MS-2 with MS-7a |
| the row for `pq_combined_vectors.json` | pin twin on ycash6 | TR-5b |

### 6.2 ycash6

| File | Owner after IN-1, IN-2a, IN-2b, IN-8, IN-12 |
|---|---|
| `src/script/{interpreter,script_error,script,standard,sign,ismine}.*`, `src/policy/policy.*`, `src/main.*`, `src/consensus/params.h`, `src/init.cpp`, `src/version.h`, `src/net.*`, `src/key_io.*`, `src/keystore.*`, `src/valuepools.*`, `src/miner.cpp`, `src/yugen/state.cpp`, `src/crypto/pq/scheme.*`, `src/rpc/{blockchain,misc,mining,yellowback,yugen,register,common}.*`, `src/policy/pqfeatures.*`, `src/Makefile.am`, `src/Makefile.{test,gtest}.include`, `qa/pull-tester/rpc-tests.py`, `qa/yellowback-vault-params.py`, `qa/yellowback-release-heights.sh`, `doc/yellowback-rpc-contract.json` | **closed** |
| `src/chainparams.cpp` | closed; one line BZ-3; one line TR-12 (`H_U`) |
| `src/script/pqshared.*`, `src/vault/node.cpp`, `src/fuzzing/PQScript/` | SS-1 |
| `src/policy/pqsharedpolicy.*` | SS-2 |
| `src/script/pqsharedsign.*`, `src/rpc/rawtransaction.cpp` | SS-3 |
| `src/wallet/{asyncrpcoperation_common,wallet_tx_builder}.*`, `src/wallet/wallet.cpp`, `src/wallet/rpcwallet.cpp` | SS-4 (CL-20 and IN-8 come before it) |
| `src/yellowback/{txbuilder.*,policy.cpp}`, `src/rpc/vault.cpp` | SS-5 |
| `src/script/pqmultisig.*`, `src/fuzzing/PQMultisig/` | MS-2 |
| `src/policy/pqmultisigpolicy.*` | MS-3 |
| `src/pqmultisig_tx.*`, `src/rpc/pqmultisig.cpp`, `src/fuzzing/PQMultisigContainer/` | MS-5 |
| `src/wallet/pqmultisig.*` | MS-6a |
| `src/wallet/rpcpqmultisig.cpp` | MS-6a, then MS-6b |
| `src/wallet/pqmultisigspend.*` | MS-6b |
| `src/crypto/pq/bonsai.*`, `src/rust/src/{bonsai,lib,bridge}.rs`, root `Cargo.{toml,lock}`, `qa/supply-chain/` | BZ-2, then one line BZ-3 |
| `src/pqkey.*`, `src/crypto/pq/sign.*`, `src/wallet/pqbonsai.*` | BZ-4 (twin BZ-7) |
| `src/wallet/{walletdb,rpcdump,crypter}.*`, `src/wallet/pqrecipient.*` | closed after IN-8 |
| `contrib/yugen-sendbuild/*`, `src/wallet/yugenaccount.cpp` | CL-10 |
| `doc/pqready.md` | IN-1 makes one heading per feature; each feature writes under its own |
| tests and `qa/rpc-tests/*` | one new file per package; stub suites come from the foundation |

### 6.3 ycash-dd

As ycash6 with the owners SS-6 (`pqshared.*`, **and its call sites** `src/main.cpp:2038,3382-3468`, `src/miner.cpp:663`, `src/vault/node.cpp`, `src/yellowback/policy.cpp`), SS-7, SS-8, SS-9, MS-7a, MS-7b, MS-8a, MS-8b, MS-8c. Bonsai has one package here, **BZ-7**, for the key files both lines keep equal. `src/main.cpp` and `src/miner.cpp` stay open for SS-6 alone,
because ycash-dd must first pass the spent coins to the checks, which is a real change and not a stub. `src/rpc/client.cpp` (argument table) is filled by IN-4b.

### 6.4 kogany and zakura-common-ycash

"Conflict" and "silent" are ZS's measurements up to `v1.8.9` (its Z.6.1): a file both sides changed, with or without a git conflict. ZS-1 to ZS-9 own all these files until ZS-8b is merged.

| Repository, file | Foundation | Feature | Meets the sync? |
|---|---|---|---|
| common fork `crates/zcash_script/src/vault.rs` | IN-5: constants, scheme 3, opcode `0xc3`, dispatch | none | no (ZS-1 adds one `mod` line and `vault/flag_guard_tests.rs`) |
| common fork `crates/zcash_script/src/interpreter.rs` | IN-5: flag bit 14, four errors | none | no: Common 5.4.0 leaves it alone. Upstream's own evaluator and its bit 10 come only with 7.0 |
| common fork `crates/zcash_script/src/{lib.rs,pq_multisig.rs}` | IN-5: `mod` line, stub | MS-4 (`pq_multisig.rs`) | no |
| `Cargo.toml`, `Cargo.lock`, `deny.toml`, `qa/supply-chain/` | IN-7a, IN-10 | none | **conflict** (ZS-3) |
| `crates/zakura-chain/src/parameters/{ycash.rs,network_upgrade.rs,network/testnet.rs}` | IN-6 | one line BZ-5, one line TR-12 (`ycash.rs`) | `network_upgrade.rs` conflict, `testnet.rs` silent |
| `crates/zakura-chain/src/transparent.rs`, `transparent/{address,destination}.rs`, `transparent/pq_multisig.rs` (new) | IN-7b | MS-9 (`pq_multisig.rs`) | `transparent.rs` silent |
| `crates/zakura-chain/src/transparent/pq_coinbase.rs` | IN-7a | none | ours |
| `crates/zakura-chain/src/transaction/sighash.rs`, `sighash/v4.rs`, `sighash/pq_shared.rs` (new) | IN-7a: visibility, `mod`, stub | SS-10 (`pq_shared.rs`) | `sighash.rs` silent (one deleted test). No version 7 digest in this range |
| `crates/zakura-script/src/{lib,ycash,script_error_text}.rs`, `pq_shared.rs` (new) | IN-7a: hooks | SS-10 (`pq_shared.rs`) | `lib.rs` silent, but its cache becomes generic (§6.6) |
| `crates/zakura-consensus/src/transaction.rs`, `error.rs`, `transaction/{check,yugen_mempool}.rs`, `transaction/check/ycash_standard.rs`, `check/{pq_shared_standard,pq_multisig_standard}.rs` (new) | IN-7a | SS-11, MS-9: the two new files | `transaction.rs` conflict; `error.rs`, `check.rs` silent |
| `crates/zakura-state/src/service/check/utxo.rs` | IN-7a | none | silent |
| `crates/zakura-state/src/{transparent_pools.rs,service/finalized_state/disk_format/transparent.rs}` | IN-7b | none | the second silent. The state format stays 30.8.0 |
| `crates/zakura-state/src/service/finalized_state/zakura_db/{transparent,rollback}.rs`, `service/finalized_state/ycash_form_rows.rs` (new), `service/non_finalized_state/chain.rs`, `chain/yugen.rs` | IN-11 (after ZS-9) | none | silent |
| `crates/zakura-network/src/{ycash,config}.rs` | IN-6 | none | `config.rs` conflict |
| `crates/zakura-rpc/src/methods.rs`, `config/mining.rs`, `methods/types/{ycash_script,ycash,validate_address,z_validate_address,ycash_inputs,transaction,transparent_pools}.rs`, `methods/types/get_block_template/{miner_address,coinbase_for}.rs` | IN-6 (`methods.rs`; then IN-7b's match arms), IN-7b | none | `methods.rs`, `types/transaction.rs` conflict |
| `crates/zakura-rpc/src/methods/types/ycash_reject.rs`, `methods/types/get_block_template/ycash.rs` | IN-7a | none | ours |
| `crates/kogany-pq/src/{lib,bonsai}.rs`, `crates/kogany-yellowback/src/codecs/address.rs`, `crates/kogany-rpc/src/{yed/mod,yugen,insight}.rs` | IN-7a (`kogany-pq`), IN-7b (`address.rs`, `insight.rs`), IN-6 (the versions) | BZ-5 (`bonsai.rs`) | ours |
| `crates/zakurad/src/commands/start.rs` | IN-7b | none | conflict |
| `crates/zakurad/src/components/mempool/storage/ycash_policy.rs` | IN-7a | none | ours |
| **Must show no diff from any feature** | | | `kogany-vault/src/template.rs`, `kogany-yellowback/src/codecs/{tag,script}.rs`, `kogany-yugen` |

**Order on these two repositories** (settled with zakura-sync.md Z.6): KG-1, KG-2, KG-4 and ZS-1 at once; ZS-2 right after ZS-1's common part, then IN-5; RN-5, then ZS-3 to ZS-8a. When ZS-8a announces the tree that compiles, IN-6, IN-7a and IN-7b branch from `b7/zs-merge`. They **merge** after ZS-8b.
The new files (`pq_shared.rs`, `pq_multisig.rs`, `bonsai.rs` and the two policy files) use only our own types. They are written and unit-tested from wave 0 on.
Fallback if the lead architect stops the sync (Z.6.4): IN-6, IN-7a and IN-7b go onto today's base, KG-2 is done whole and KG-3 is revived. Nothing else in this section changes.

### 6.5 Files that still force an order

"A, B" means A merges first. "Either order" means the two change different lines: whichever merges second rebases, nobody waits.

| File | Order | Why |
|---|---|---|
| ycash6 `wallet.cpp`, `rpcwallet.cpp` | RN-3, CL-20, IN-2b (two visitor arms), IN-8, SS-4 | small real changes, then the owner |
| ycash6 `src/main.cpp`, `src/init.cpp`, `src/script/script.cpp`, `src/rpc/blockchain.cpp`, `src/valuepools.*` | RN-3, IN-1, IN-2a, IN-2b, IN-12 | foundation, in its own order |
| ycash-dd `main.cpp`, `miner.cpp`, `vault/node.cpp` | IN-3, IN-4a, SS-6 | spent coins |
| ycash-dd `init.cpp`, `valuepools.*` | IN-3, IN-4a, IN-4b, IN-13 | as ycash6 |
| ycash-dd `wallet.cpp`, `rpcwallet.cpp`, `asyncrpcoperation_*` | CL-21, IN-4b (one visitor arm), IN-9, SS-8 | as ycash6 |
| ycash-dd `qa/pull-tester/rpc-tests.py` | CL-21, IN-4a | |
| ycash6 `.github/workflows/yellowback-tests.yml` | CI-4 and RN-3: either order | |
| ycash6 `src/Makefile.{gtest,test}.include` | RN-1a, RN-3, IN-2a | |
| ycash6 `doc/yugen-node.md` | CI-8, RN-3, CL-10 | RN-1a leaves it alone |
| kogany `transaction.rs`, `ycash_standard.rs` | KG-2 and RN-5: either order; then ZS-4, IN-7a | same functions |
| kogany `error.rs` | CI-9, RN-5, ZS-4, IN-7a | |
| kogany `sapling_withdraw_only_tests.rs` | RN-1b and CI-9: either order; then RN-5 | one line of CI-9 |
| kogany `mempool.rs`, `indexer/tests/vectors.rs` | KG-1, RN-5; KG-1, KG-4 | |
| kogany `methods.rs` | CI-9, RN-5, ZS-7, IN-6, IN-7b | same |
| kogany `rollback.rs`, `non_finalized_state/chain.rs` | ZS-5a or ZS-5b, ZS-9, IN-11 | |
| kogany `testdata/yellowback/{PIN,CHECKLIST.md}` | RN-1b, RN-5, IN-6, **IN-7a adds the rows of all beta7 vector files**; SS-10, MS-9, BZ-5 and TR-5b then fill in the hash of their own row only: either order | |
| common fork, whole repository | ZS-1 (tests), ZS-2, IN-5, MS-4 | ZS-2 owns the repository while it is open |
| kogany `Cargo.toml`, `Cargo.lock` | ZS-3 (pin to ZS-2), IN-7a (pin to IN-5), IN-10 (pin to MS-4) | three moves, each by one named package. No feature package moves the pin |
| ycash6 `chainparams.cpp`, kogany `ycash.rs` | IN, BZ (one line), TR-12 (one line) | |
| ycash6 `src/wallet/yugenaccount.cpp`, `src/rpc/yugen.cpp` | CI-8, IN-1; CL-10 has only the first file | |
| `doc/pqready.md` (both C++ lines) | IN-1 makes the headings; one owner per heading: SS-2, MS-3, BZ-6, SS-12, TR-10. Either order | |
| yecwallet-dd `controller.cpp`, `mainwindow.cpp`, `settings.cpp`, `CMakeLists.txt` | CL-1, CL-2, CL-3, CL-4 (its hook), CL-5, CL-6 | |
| yew `core/Cargo.toml` | CL-8b, CL-7, CL-11 (one line) | |
| yew `yewd/README.md` | CL-8b, RN-6, CL-18 | |
| workspace `docs/mapping.md`, `AGENTS.md`, `yellowback-quantum-spec.md` | CI-3, RF-1, RN-2, then SS-14 (all new rows of §26), then ZS-11 (§24, pins). BZ-1 writes two new parts of the quantum spec before SS-14 | |

No other file forces an order between SS, MS and BZ.

### 6.6 What changes for our packages because of the sync

Read at upstream `v1.8.9`. The block a verifier gets is a `BlockHandle` instead of `Arc<Block>` (`zakura-consensus/src/block/request.rs:19-50`). It reads like a `Block` through `view()`, its `transactions()` gives `TransactionHandle`s, and `Arc<Block>` converts with `.into()`.
**The type change goes one level further than the block**: the verifier's `Request::Block` carries `transaction: TransactionHandle`, `transaction_id: UnminedTxId` and `parent_utxos` (`transaction.rs:203-226`), and the script cache is generic, `CachedFfiTransaction<T>` (`zakura-script/src/lib.rs:92-122`). Both handles give a plain `&Transaction`.

| Package | What changes in its steps |
|---|---|
| **IN-7a, IN-7b** | the caller of the pool record passes `block.view()`; the bundle's deposit coins come as before (ZS-5a). The role hook goes into the generic `CachedFfiTransaction<T>`, `new` and our `new_on`; the relay refusal reads `UnminedTx`, unchanged |
| **SS-10** | first step, steps 2, 6 and 7: groups and digest over `&Transaction`; callers and line numbers of the synced tree; the coin list stays complete and in input order although coins now arrive partly through `parent_utxos` |
| **BZ-5** | step 4: recorded raw blocks are decoded with the bounded parser and turned into a `BlockHandle` |
| **KG-4** | its indexer test: ZS-7 adapts the call (`BlockAndHash::new` takes a handle) |
| **KG-2** | none in step 3's form. Only the fallback text speaks of `Arc<Block>` |
| IN-6, IN-10, SS-11, MS-9, MS-4, IN-5, TR-5, TR-7 | none: they work on parameters, on `&Transaction` with its spent outputs, or on scripts. A test that builds a whole block converts it with `.into()` |
| ZS-4, ZS-5a, ZS-5b, ZS-6, ZS-7 | they carry the change for all existing code |

## 7. Foundation packages

Common rules. They merge right after the rename. A twin is explained in §6.1. Each has the same proof of "no behaviour change": (a) the whole push tier passes with no expected value edited; (b) all `Built` switches are false; (c) a differential run: the corpus of the existing script fuzz target and all existing vector files give the same verdict and error on the parent commit and on the new one; (d) `getblockchaininfo` differs only by `pqfeatures`.
Reviews of each IN package: consensus, two independent, and the four-part check with the answer "no rule changes".

**Issue ycash6 #218** (expired deposit reported as malformed) has an owner: CI-8 step 4, and CI-9 step 3 for kogany.

### IN-1: ycash6, parameters, peers, versions, RPC object (was TR-1)
- Repo / base branch / worktree and branch name: ycash6 / `upgrade/pqready` / `wt/b7-in1`, `b7/in-params`
- Goal: §2.2, §2.3 and §2.5 on this line, with no height set.
- Depends on: RN-3, CI-8. **Full twin: IN-3** (same branch name, merged back to back) / Can run beside: IN-5, SS-0, MS-1, BZ-1, all clients.
- Owns files: `src/version.h`, `src/net.cpp`, `src/consensus/params.h`, `src/chainparams.{h,cpp}`, `src/main.{h,cpp}`, `src/init.cpp`, `src/rpc/{blockchain,yellowback,yugen}.cpp`, `qa/yellowback-vault-params.py` and `qa/test_yellowback_vault_params.py`, `qa/yellowback-release-heights.sh` and `qa/test_yellowback_release_heights.py`, `doc/yellowback-rpc.md`, `doc/yellowback-rpc-contract.json`, `doc/pqready.md`, `qa/rpc-tests/pq_features_peer_minimum.py` (new)
- Contract used or provided: provides §2.2, §2.3 (first three functions), §2.5.
- Steps:
  1. Parameters, helper functions, regtest options (refused on other networks, as `src/init.cpp:1753`), the refusals of §2.2.
  2. `MinPeerProtoVersionAt` (`src/main.cpp:8724-8731`): from `H_U` the larger of today's value and 270400. `PushVersion` (`src/net.cpp:464`) advertises the largest version the network names. Assert at start that no minimum is above it.
  3. `GetVaultScriptFlags` (`src/main.cpp:899-914`) adds bit 14 where `IsPQBonsaiActive`.
  4. The RPC object. An entry appears when its feature is built.
  5. Options that features need later, so `init.cpp` stays closed: `-pqsharesigs` (default 1), `-pqbonsaicustody` (default 0), hidden until built.
  6. Version 15, and the whole text of the RPC document and contract for all features: the shapes are frozen here.
  7. The release guard: a version from 6.25.0-beta7 on is refused while the fast testnet's `nPQFeaturesUseHeight` is 0 or not above 536,224.
- Acceptance criteria: the four common proofs. With a version override of 270300 beside a normal node: at `H_U - 1` it stays, at `H_U` it is DISCONNECTED and a new connection is REFUSED as obsolete; the same for the existing 270300 step. Mainnet advertises 270200 and has no new minimum. The regtest options on a public network, and a use height below PQREADY, are REFUSED at start. The parameter comparison is green against IN-3's branch. (IN-6 has its own criterion for kogany.) `qa/yellowback-release-heights.sh --release-version 6.25.0-beta7` is REFUSED while the height is unset, and passes with a test tree that sets it.
- Reviews: as above.
- Risks / traps: `H_U` is policy and must not reach `ConnectBlock`. A search for `nPQFeaturesUseHeight` may hit only the peer check, the mempool, templates, wallets and RPC.

### IN-2a: ycash6, consensus hooks and all stubs
- Repo / base branch / worktree and branch name: ycash6 / `upgrade/pqready` / `wt/b7-in2a`, `b7/in-hooks-consensus`
- Goal: every shared place on the consensus path calls a per-feature function that does nothing yet, and every new file exists.
- Depends on: IN-1. **Full twin: IN-4a** / Can run beside: IN-5, CL-20.
- Owns files: `src/script/{interpreter,script_error}.*`, `src/script/script.{h,cpp}` (opcode and its name), `src/crypto/pq/scheme.*`, `src/main.*`, `src/miner.cpp`, `src/metrics.cpp`, `src/rpc/mining.cpp`, `src/rpc/{register,common}.*`, `src/yugen/state.cpp`, `src/vault/node.cpp`, `src/Makefile.am`, `src/Makefile.{test,gtest}.include`, `qa/pull-tester/rpc-tests.py`, `qa/yellowback-cross-line.manifest`, `qa/yellowback-cross-line-allow.txt`,
  `src/test/pq_script_tests.cpp` (its many calls of `IsPQCoinbaseScript` get the new arguments; **no expected value changes**), `src/policy/pqfeatures.{h,cpp}` (new), and the new stubs: `src/script/{pqshared,pqsharedsign,pqmultisig}.*`, `src/policy/{pqsharedpolicy,pqmultisigpolicy}.*`, `src/crypto/pq/bonsai.*`, `src/pqmultisig_tx.*`, `src/rpc/pqmultisig.cpp`, `src/wallet/{pqmultisig,pqmultisigspend,rpcpqmultisig,pqbonsai}.*`,
  one empty suite per feature package `src/test/pq_{shared,shared_policy,shared_sign,multisig,multisig_policy,multisig_container,bonsai,bonsai_rule,bonsai_wallet,combined}_tests.cpp`, `src/bench/pq_{shared,bonsai,forms}.cpp`, and the functional scripts of step 1
- Contract used or provided: provides the hooks of this table, with the declarations of §2.3. Signatures of the other SS and MS functions are those in their sections.

| Hook | Place | Stub answers |
|---|---|---|
| `PQSharedBuilt()`, `PQMultisigBuilt()`, `pq::BonsaiBuilt()` | the feature's own file | false |
| `ComputePQShared(tx, spent)`, stored in `PrecomputedTransactionData` | `src/script/interpreter.h:119-139` | none |
| `BaseSignatureChecker::PQShare()`, returns `PQShareRole` | `interpreter.h:158` | NONE |
| `PQSharedPrecheck(scriptSig, scriptPubKey, flags, checker.PQShare(), serror)` | first lines of `VerifyScript`, `interpreter.cpp:1764` | CONTINUE |
| the `STRICTENC` exception, and the leader's digest | `:1149`, `:1683` | never |
| `case OP_CHECKPQMULTISIG` calling `EvalPQMultisig` | after `:1163` | `SCRIPT_ERR_BAD_OPCODE` |
| `IsPlainScheme`, sizes of scheme 3, the flag test, `BonsaiVerify` | `:1093-1097`, `src/crypto/pq/scheme.cpp` | without flag 14: `SCRIPT_ERR_PQ_SCHEME` as today |
| `IsPQCoinbaseScript` with height | `src/main.cpp:854-891`, `:1273-1290`, `src/miner.cpp`, `src/rpc/mining.cpp`, `src/metrics.cpp:533`, `src/yugen/state.cpp:585-609` | `{1, 2}` |
| mempool re-check below the Bonsai height | `src/vault/node.cpp:266` | as Falcon |
| `PQFeatureRelayRefusal(tx, spent, params, nextHeight)` | `AcceptToMemoryPool` after `src/main.cpp:2234`, before the standardness test | none |
| **the same call for the block template**, with the template's height | `src/miner.cpp`, `BlockAssembler::TestForBlock` (`:665`), beside the expiry test | none |

- Steps:
  1. Create the stubs and the build-file rows, for the script library too (`src/Makefile.am:629`). Create and register these functional scripts, each passing and empty, because the runner refuses a script that is in no list (`qa/pull-tester/rpc-tests.py:481-486`): `pq_shared_blocks`, `pq_shared_relay`, `signrawtransaction_pq_shared`, `wallet_pq_shared`, `yellowback_pq_shared`, `pq_shared_cross_line`, `pq_multisig_policy`, `pq_multisig_wallet`, `pq_multisig_sign`, `pq_multisig_mixed`, `pq_multisig_update`,
     `pq_bonsai_rule`, `pq_bonsai_history`, `wallet_pq_bonsai`, `pq_bonsai_cross_line`, `pq_bonsai_uses`, `pq_bonsai_update`, `pq_index_forms`, `pq_beta7_mixed`, `pq_beta7_split` (all `.py`, in `qa/rpc-tests/`).
  2. Add the hooks in the order of the table, one commit per file group. `src/crypto/pq/bonsai.cpp` becomes a `shim` in the manifest.
  3. Consensus callers pass `Active`, policy callers `Usable`: for the coinbase list, templates and `PayeePolicyRefusal` also ask `Usable`.
  4. Tests.
- Acceptance criteria: the four common proofs. A test build with each `Built` switch forced to true shows that the hook is reached. The cross-line check is green against IN-4a's branch. REJECTED as before: `0xc3` executed; scheme 3; an empty scriptSig on a post-quantum coin (today's error text).
- Reviews: as above; one reviewer reads only for "is this the same as before when the stub answers".
- Risks / traps: no address type changes here. `CTxDestination` is IN-2b's.

### IN-2b: ycash6, addresses, index, pools and policy hooks
- Repo / base branch / worktree and branch name: ycash6 / `upgrade/pqready` / `wt/b7-in2b`, `b7/in-hooks-policy`
- Goal: the same for everything that is not consensus.
- Depends on: IN-2a, CL-20 (same wallet files) / Can run beside: SS-1, MS-2, BZ-2, IN-4b.
- Owns files: `src/script/{standard,sign,ismine}.*`, `src/script/script.{h,cpp}` (index part), `src/policy/policy.*`, `src/key_io.*`, `src/keystore.*`, `src/valuepools.*`, `src/rpc/{misc,rawtransaction}.cpp`, and **one visitor arm each** in `src/wallet/wallet.cpp` (`CAffectedKeysVisitor`, `:8916`) and `src/wallet/rpcwallet.cpp` (`GetSourceForDestination`, `:889`): without them the new address type does not compile
- Contract used or provided: provides the hooks of this table.

| Hook | Place | Stub answers |
|---|---|---|
| `MatchPQMultisig` and `TX_PQMULTISIG`, `CPQMultisigID` and all its visitors; scheme 3 in `MatchPayToPQKeyHash` only if built | `src/script/standard.cpp:67-155`, `src/key_io.cpp`, `src/keystore.cpp`, the visitors in MS-3 step 3 | no match |
| address index types, value-pool class and record rule (§2.6) | `src/script/script.cpp:270-316`, `src/valuepools.*`, `src/rpc/misc.cpp:611-654`, `src/rpc/rawtransaction.cpp:231-262` | nothing classified |
| standard outputs, input shapes, dust, operation counts: calls into the two policy files | `src/policy/policy.cpp:153-215`, `:263-372`, `:375-410`, `:439-476` | today's result |

- Steps: 1. The hooks in the order of the table, one commit per row. 2. Tests.
- Acceptance criteria: the four common proofs. A value-pool store and an address index written by beta6 open, and beta6 opens them again afterwards. A test build with each switch forced to true shows that each hook is reached. REJECTED as before: an `rqb…` and an `rqk…` address.
- Reviews: as above.
- Risks / traps:
  - **`GetScriptForPQKey` is reachable from consensus** (`src/yellowback/tag.cpp:92`, `src/script/standard.h:141`). It may accept scheme 3 only because `Payee` and the owner checks already refuse it (`tag.cpp:74-77`). `GetScriptForPQChannel` and `MatchPQChannel` stay at `{1, 2}`. A test pins both.
  - `ExtractDestination` now has one more result type. The compiler finds the visitors, but not `std::get<CPQKeyID>` (MS-3 lists them).

### IN-3, IN-4a and IN-4b: ycash-dd, the same three packages (IN-3 was TR-2)
- Repo / base branch / worktree and branch name: ycash-dd / `upgrade/pqready` / `wt/b7-in3`, `b7/in-params`; `wt/b7-in4a`, `b7/in-hooks-consensus`; `wt/b7-in4b`, `b7/in-hooks-policy`
- Goal: IN-1, IN-2a and IN-2b on this line.
- Depends on: IN-3 on RN-4 and CI-10, full twin of IN-1; IN-4a on IN-3, BZ-1 and CL-21 (test list), full twin of IN-2a; IN-4b on IN-4a, IN-2b (as the source) and CL-21 / Can run beside: IN-5, IN-8.
- Owns files: the same paths here, as far as this line has them. IN-4a also `src/test/data/pq_bonsai_vectors.json` (the copy of BZ-1's file and its manifest row, with IN-2a). IN-4b also `src/rpc/client.cpp` and the visitor arm in `src/wallet/wallet.cpp` (`:6969`, and what else the compiler names).
- Contract used or provided: §2, without Yugen and **without a Bonsai height or option**. `pq::BonsaiBuilt()` stays false for good; a scheme-3 check is always `SCRIPT_ERR_PQ_SCHEME`.
- Steps: as IN-1, IN-2a and IN-2b at this line's sites (`src/main.cpp:6450-6457`; the template at `src/miner.cpp`, before `:663`; MS-7a, MS-7b and SS-6 list the others). The constructor of `PrecomputedTransactionData` that takes spent coins is added in IN-4a, unused; SS-6 passes them. Index type 4 for multisig. IN-4a writes a test that replays every row of `pq_bonsai_vectors.json` without the Bonsai flag and finds every row that needs it refused; it needs BZ-1.
- Acceptance criteria: the common proofs; the parameter comparison and `qa/yellowback-cross-line.py` are green. `-pqbonsaiheight=<h>` has no effect: a scheme-3 spend at `h` is still REJECTED. REJECTED: an `rqb…` address; a 6.25.0-beta7 release build with `H_U` unset.
- Reviews: as above.
- Risks / traps: this line follows the fast testnet only to 513,487. It must still start there.

### IN-5: zakura-common-ycash, hooks
- Repo / base branch / worktree and branch name: zakura-common-ycash / `upgrade/pqready` / `wt/b7-in5`, `b7/in-hooks`
- Goal: everything Bonsai needs in the Rust interpreter, and the frame for multisig.
- Depends on: ZS-2 (Common 5.4.0) / Can run beside: everything outside this repository.
- Owns files: `crates/zcash_script/src/{vault,interpreter,lib}.rs`, `crates/zcash_script/src/pq_multisig.rs` (stub), `crates/zcash_script/src/vault/{tests,flag_guard_tests}.rs`
- Contract used or provided: flag `PqBonsai = 1 << 14`, scheme 3 and `is_plain_scheme`, `VaultOp::OP_CHECKPQMULTISIG`, the four errors, `pq_multisig::eval` as a stub that returns the bad-opcode error.
- Steps: 1. `vault.rs:39-71`, `:304-311`: scheme 3 needs `PqBonsai`. 2. `VaultOp` (`:87-129`) and `pq_sig_op_count`. 3. Extend the test that pins flag values (`vault/tests.rs:253-256`) and ZS-1's list of names that may use bits 10 to 14.
- Acceptance criteria: with the `ycash` feature off nothing changes. With it on, all vectors pass unedited. Without the flag scheme 3 is `PqScheme`; `0xc3` is refused as today.
- Reviews: as above.
- Risks / traps: the shared-signature error is kogany's own (SS §4.6), not here. Upstream's bytes 0xba to 0xbc are never mapped.

### IN-6: kogany, parameters, peers, versions, RPC object (was TR-3)
- Repo / base branch / worktree and branch name: kogany / `upgrade/pqready` / `wt/b7-in6`, `b7/in-params`
- Goal: IN-1 for kogany.
- Depends on: ZS-8b (branch from `b7/zs-merge` when ZS-8a announces it, merge after ZS-8b), IN-1 merged (for the PIN) / Can run beside: IN-2a, IN-2b, IN-8, ZS-9, ZS-10c. Base while waiting: `b7/zs-merge`, not `upgrade/pqready`.
- Owns files: `crates/zakura-chain/src/parameters/{ycash.rs,network_upgrade.rs,network/testnet.rs}`, `crates/zakura-network/src/{ycash,config}.rs`, `crates/zakura-rpc/src/methods.rs`, `crates/kogany-rpc/src/{yed/mod,yugen}.rs`, `crates/zakura-chain/examples/kogany_vault_params.rs`, `qa/kogany_vault_params.py`, `doc/kogany-rpc-openrpc.json`, the contract copy
- Contract used or provided: §2.2, §2.3, §2.5.
- Steps: 1. `pq_coinbase_peer_min_version` (`ycash.rs:145-154`) becomes a list of version and height. 2. Heights and helpers. 3. The object; run `cargo xtask generate-rpc-artifacts`. 4. Do not store a new height in `ycash-pq-coinbase-heights` (maintenance.md M.1.3).
- Acceptance criteria: the common proofs; the two-node peer test with ycashd in both directions; the "no custom parameters on a configured Testnet" rule holds; REJECTED as in IN-1.
- Reviews: as above.
- Risks / traps: a configured Testnet gets no peer minimum and no use height, as today.

### IN-7a: kogany, consensus and mempool hooks, and the first pin
- Repo / base branch / worktree and branch name: kogany / `upgrade/pqready` / `wt/b7-in7a`, `b7/in-hooks-consensus`
- Goal: IN-2a for kogany, on top of IN-5's commit.
- Depends on: IN-5, IN-6 (branch as IN-6) / Can run beside: IN-7b, IN-8, IN-9, ZS-9, ZS-10c.
- Owns files: the files of §6.4 marked IN-7a, with the new stubs; `Cargo.toml`, `Cargo.lock`, `deny.toml`, `qa/supply-chain/` (the pin from ZS-2's commit to IN-5's, and the crate `zpq-blake2-160` `=0.4.0`, default features off); `crates/kogany-pq/src/{lib,bonsai}.rs`; `testdata/yellowback/{PIN,CHECKLIST.md}` (a row for each beta7 vector file)
- Contract used or provided: the kogany side of IN-2a's table.
- Steps:
  1. The pin and the crate, in one commit.
  2. `Script::is_pq_coinbase_eligible` takes network and height. Its registry (`pq_coinbase.rs`, today `kogany_vault::template::is_known_pq_scheme`) becomes our own `is_plain_scheme` with the height; `is_known_pq_scheme` is not touched. Callers: `transaction/check.rs:654`, `yugen_mempool.rs:187`, `service/check/utxo.rs:217`, `get_block_template/ycash.rs:352,833`.
  3. **One** count of signature operations: `get_block_template/ycash.rs:646-690` calls `ycash_standard::pq_sig_op_count` (`:233`). Prove the two gave equal results before.
  4. Flags, role hook in `verify_input`, relay refusal in the mempool path, reject table.
  5. The template filter: `get_block_template/ycash.rs` leaves out every mempool transaction for which the relay refusal answers at the template's height.
- Acceptance criteria: the common proofs; the `kogany-mixed` run with ycash6 after IN-2a is green. `kogany-vault`, `codecs/tag.rs`, `codecs/script.rs`, `kogany-yugen` show no diff. REJECTED as before, with the ycash6 error name: `0xc3` executed, scheme 3, an empty scriptSig on a post-quantum coin.
- Reviews: as above.
- Risks / traps: hooks that hash must not run on an async thread (SS-10 step 2).

### IN-7b: kogany, addresses, index, pools and RPC display
- Repo / base branch / worktree and branch name: kogany / `upgrade/pqready` / `wt/b7-in7b`, `b7/in-hooks-policy`
- Goal: IN-2b for kogany.
- Depends on: IN-6 (branch as IN-6) / Can run beside: IN-7a (no common file), IN-8, IN-9, ZS-9, ZS-10c.
- Owns files: the files of §6.4 marked IN-7b, with the new stub `transparent/pq_multisig.rs`; the new match arms in `methods.rs`, after IN-6
- Contract used or provided: the kogany side of IN-2b's table.
- Steps:
  1. **Two matchers in place of one.** `Script::pq_key_id` (`transparent/destination.rs:49-60`) is built today on the YED holder matcher, `kogany_yellowback::codecs::script::{holder_key, pq_key_script}`. It must accept scheme 3, and the holder rule must not. So `pq_key_id` matches the 35 bytes itself, with `is_plain_scheme`, and scheme 3 only when Bonsai is built. Nothing changes in `kogany-yellowback`'s `codecs/script.rs`. Correct the header comment of `destination.rs`, which says the shape is "not re-derived here".
  2. `Address::PayToPqMultisig`, `Destination::PqMultisig`, address versions (`codecs/address.rs`).
  3. `address_variant` (`disk_format/transparent.rs:624-629`): the new arms before the catch-all arms.
  4. The value-pool record with its two forms.
  5. RPC display and the refusals of `miner_address.rs`, `coinbase_for.rs`, `config/mining.rs`.
- Acceptance criteria: the common proofs; a state directory of beta6 opens and beta6 opens it again. With the Bonsai switch forced on: for `OP_3`, `pq_key_id` is `Some` and `holder_key` is `None`; for schemes 1 and 2 both agree with today on every vector file. A search for `_ =>` over addresses and schemes lists no arm that hides a new variant. REJECTED as before: `rqb…`, `rqk…`.
- Reviews: as above.
- Risks / traps: a new match arm that a catch-all hides gives no compiler error.

### IN-8: ycash6, wallet hooks
- Repo / base branch / worktree and branch name: ycash6 / `upgrade/pqready` / `wt/b7-in8`, `b7/in-wallet`
- Goal: the three features meet in one place in the wallet instead of in `rpcwallet.cpp`.
- Depends on: IN-1, IN-2b, CL-20 (same files) / Can run beside: SS-1, MS-2, BZ-2.
- Owns files: `src/wallet/{wallet,rpcwallet,walletdb,rpcdump,crypter}.*`, `src/wallet/pqrecipient.{h,cpp}` (new)
- Contract used or provided: §2.6 records; `PQRecipientRefusal(dest, amount, nextHeight)`; loading and writing of `pqkey2`, `cpqkey2`, `pqmultisig`, `pqsigcount` by calls into `pqmultisig.cpp` and `pqbonsai.cpp`; `getnewaddress` type dispatch. `z_exportwallet` and `z_importwallet` (`rpcdump.cpp`) call `ExportPQMultisig` / `ImportPQMultisig` (`pqmultisig.cpp`) and `ExportPQBonsai` / `ImportPQBonsai` (`pqbonsai.cpp`), so that `rpcdump.cpp` stays closed.
- Steps:
  1. Move the bodies of `EnsurePQRecipientPayable` and `EnsurePQAmountNotDust` (`rpcwallet.cpp:186-221`) into `pqrecipient.cpp` and add, for scheme 3 and for `CPQMultisigID`, "only when usable". The `z_sendmany`, `z_mergetoaddress`, `sendtoaddress` and atomic-swap paths already call them.
  2. The new record types: read, write, encrypt with the wallet, keep in a salvage (`walletdb.cpp:1262-1283`).
  3. `NotePQIndex`, `SeedPQIssued` and the look-ahead see role 0 only.
  4. Names, balances and export text by scheme: loops over `{1, 2}` (`rpcwallet.cpp:646-672`, `wallet.cpp:1201`) use a list that includes 3 when built.
  5. At load: a `pqkey2` record in plain text in an encrypted wallet. beta7 warns, and encrypts it at the next unlock.
- Acceptance criteria: the common proofs; a wallet with a hand-made record of each new type loads, and 6.25.0-beta6 loads it too with the same balance and next receive address; an encrypted wallet encrypts them; after beta6 has encrypted a wallet that holds such a record, beta7 warns and encrypts the record at the next unlock. REJECTED: paying `rqb…` or `rqk…` in each send call, with the text of §2.4's feature names.
- Reviews: two (wallet file and keys).
- Risks / traps: no secret in a log line. `z_exportwallet` must write the new keys, or a backup is silently incomplete: a feature that is not built writes nothing. **beta6 does not know the new records: if the user encrypts the wallet there, they stay in plain text in the file.** This goes into the release notes (TR-12).

### IN-9: ycash-dd, wallet hooks
- Repo / base branch / worktree and branch name: ycash-dd / `upgrade/pqready` / `wt/b7-in9`, `b7/in-wallet`
- Goal: IN-8 on this line, for multisig.
- Depends on: IN-4b, IN-8, CL-21 / Can run beside: SS-6, MS-7a.
- Owns files: `src/wallet/{wallet,rpcwallet,walletdb,rpcdump,crypter,pqrecipient}.*`
- Contract used or provided: as IN-8. A `pqkey2` record of scheme 3 (a wallet moved here from ycash6) is kept and ignored.
- Steps: port.
- Acceptance criteria: as IN-8 without Bonsai.
- Reviews: two.
- Risks / traps: this line has another seed type (`HDSeed`).

### IN-10: kogany, the multisig pin
- Repo / base branch / worktree and branch name: kogany / `upgrade/pqready` / `wt/b7-in10`, `b7/pin-multisig`
- Goal: move the common-fork pin to MS-4's merge commit. Only ZS-3, IN-7a and this package touch it.
- Depends on: MS-4, IN-7a / Can run beside: SS-10, BZ-5.
- Owns files: `Cargo.toml`, `Cargo.lock`
- Contract used or provided: MS-9 builds on it.
- Steps: change the revision on every line of the patch section; check that all are equal; build; run the script tests.
- Acceptance criteria: `cargo tree` shows one revision of every fork crate; the lock file differs only in that revision; the tests pass; `0xc3` is still refused in kogany until MS-9 sets its switch.
- Reviews: two (it brings consensus code in).
- Risks / traps: agents may use a local path override while they wait. It must not be committed.

### IN-11: kogany, index rows for coins made before the update
- Repo / base branch / worktree and branch name: kogany / `upgrade/pqready` / `wt/b7-in11`, `b7/in-form-rows`
- Goal: a koganyd that is updated in place ends with the same address index and value pools as one that synced from genesis, whatever beta6 wrote (or did not write) for the two new output forms.
- Depends on: IN-7b, ZS-9 (same files; if ZS-9 is cut short, only its rollback pick). **BZ-5 and MS-9 wait for this package**: see SN-1 / Can run beside: SS-10, IN-10.
- Owns files: `crates/zakura-state/src/service/finalized_state/ycash_form_rows.rs` (new, with its tests), `crates/zakura-state/src/service/finalized_state/zakura_db/{transparent,rollback}.rs`, `crates/zakura-state/src/service/non_finalized_state/chain.rs`, `crates/zakura-state/src/service/non_finalized_state/chain/yugen.rs`, the one call where the database is opened (`crates/zakura-state/src/service/finalized_state/zakura_db.rs`)
- Contract used or provided: §2.6, "Coins of the new forms made before the update". State format 30.8.0 stays; no new column family.
- Steps:
  1. **The pass.** It runs when the state is opened, before a block is committed and before an RPC is answered. It walks `utxo_by_out_loc` for outputs `20 <32> 53 c2` and `20 <32> 52 c3`. The keys are in height order, so it starts right after the height in the marker of step 3, or at the beginning. For each output without a row in `utxo_loc_by_transparent_addr_loc` it adds what the block writer would have added: that row, the row in `tx_loc_by_transparent_addr_loc`, and the address's balance and received total, with the lowest output location as the address location.
     The coin set is enough: no coin of these forms can have been spent under beta6. It writes everything and the marker in one batch.
  2. **Pools.** If an output was added at height `h`, delete the pool rows from `h` on and refill them with the existing fill (`disk_format/upgrade/add_transparent_pools.rs`, `delete_transparent_pools_from`, `fill_transparent_pools`). On a pruned node, whose blocks are gone, move the amounts in the row of the tip only, and log it.
  3. **The marker.** One key in the existing `pruning_metadata` family, beside the one of `zakura_db/transparent.rs:91`: the finalized height up to which rows are complete. The block writer moves it with each block. beta6 does not know it and does not move it. So a marker below the tip means "beta6 wrote here", and the next start does the missing part.
  4. **The safety net.** For a spent output of one of the two forms, look for its row in `utxo_loc_by_transparent_addr_loc` or among the block's own new outputs. If there is none: no debit, no delete, no spend entry for the address, one warning in the log. Do this at every call of `output.address()` for a spent coin: `zakura_db/transparent.rs:744`, `:774`, `:923`, `:986`, `zakura_db/rollback.rs:886`, `:917`, `non_finalized_state/chain.rs:2281`, `:2326`, `chain/yugen.rs`. No code path may take for granted that a row exists.
- Acceptance criteria: tests with the switches forced to true, on a state directory **written by the beta6 binary** that holds unspent outputs of each form, among them a coinbase output and, if a bundle can make one, a Yugen bundle's record output.
  - Open it with this build: balances, received totals, history and pools equal those of a fresh sync (ZS-10a's digest, all families equal except the marker).
  - Commit blocks that spend each output: they are finalized, the node restarts, a second coin of the same address has the right balance, and an offline rollback across the spend gives the state before it.
  - beta7, then beta6 for 10 blocks with one more such output, then beta7: the same results.
  - With the pass turned off by a test switch, step 4 alone finalizes the same blocks without stopping the node.
  - A pruned copy and a copy without transparent indexes start too. On a mainnet copy the pass finishes, and its time is written down.
  - REJECTED: a marker above the tip is not trusted; the pass starts from the beginning.
- Reviews: two independent. One reads only the list of step 4 against a search for `.address(`.
- Risks / traps: `prepare_block_batch` has two ways to write balances, `Insert` and `Merge` (`zakura_db/block.rs`, `finished_format_upgrades`). The pass runs when no format upgrade is running, or writes for both.

### IN-12: ycash6, index rows and pool amounts for coins made before the update
- Repo / base branch / worktree and branch name: ycash6 / `upgrade/pqready` / `wt/b7-in12`, `b7/in-form-rows`
- Goal: IN-11 on this line. Nothing here is consensus; without it the value pools of an updated node stop at the first spend of such a coin (SN-13).
- Depends on: IN-1, IN-2b / Can run beside: SS-1, MS-2, BZ-2, IN-8.
- Owns files: `src/valuepools.{h,cpp}`, `src/init.cpp` (one call), `src/txdb.{h,cpp}` (a walk over the coin set), `src/gtest/test_valuepools.cpp`, `qa/rpc-tests/pq_index_forms.py` (stub from IN-2a)
- Contract used or provided: §2.6.
- Steps:
  1. A key of its own in the store `blocks/valuepools`: the hash of the last block **this build** wrote. `BlockConnected` and `Fill` write it in the same batch as the best block. beta6 writes only the best block. If the two are equal at start, nothing is to do.
  2. Else walk the coin set once for the two forms, before `Fill` runs. If there is none, write the key.
  3. If there are some: set the best block of the store to the parent of the lowest one, so that the existing `Fill` counts the blocks from there again. On a pruned node, move the amounts in the record of the tip and log it. With the address index on, add the missing rows (`txindex` comes from the block at that height).
- Acceptance criteria: as IN-11's first three points, by RPC: `getblockchaininfo.transparentPools`, `getaddressbalance`, `getaddressutxos`, `getaddressdeltas` equal a node that was reindexed. A directory without such coins starts as fast as before, apart from the first start, whose time is measured on a mainnet copy. A start that is stopped in the middle is repeated and ends right. REJECTED: a record of an unknown version is not read as version 1.
- Reviews: two independent.
- Risks / traps: the coin database here is ordered by transaction ID, so the walk always reads all of it. That is why the key of step 1 matters.

### IN-13: ycash-dd, the same
- Repo / base branch / worktree and branch name: ycash-dd / `upgrade/pqready` / `wt/b7-in13`, `b7/in-form-rows`
- Goal: IN-12 on this line.
- Depends on: IN-4b, IN-12 (as the source) / Can run beside: SS-6, MS-7a, IN-9.
- Owns files: `src/valuepools.{h,cpp}`, `src/init.cpp` (one call), `src/txdb.{h,cpp}`, `src/gtest/test_valuepools.cpp`, `qa/rpc-tests/pq_index_forms.py`
- Contract used or provided: §2.6. This line classifies a scheme-3 output as before (`transparent_ecc`), so only the multisig form is looked for.
- Steps: port.
- Acceptance criteria: as IN-12, for the multisig form. REJECTED as IN-12.
- Reviews: two.
- Risks / traps: none beyond IN-12's.

## 8. The whole graph

A package may be **written** before its needs merge, against §2 and the vectors: branch from the branch of the package you need (`b7/…`), and rebase onto `upgrade/pqready` when it has merged. The table says when it can **merge**.
CI-1 is one pull request per repository, and each unblocks **only its own repository**.

### 8.1 Packages

| Package | Needs | Wave |
|---|---|---|
| CI-1 | none | 0 |
| CI-2, CI-4, CI-6, CI-7, CI-8, CI-10 | CI-1 | 0 |
| CI-3, CI-5, CI-9 | CI-2 | 0 |
| RF-1 | CI-3 | 0 |
| RN-1a | CI-1 | 0 |
| RN-1b | RN-1a, CI-2 | 0 |
| KG-1, KG-2 | CI-1, CI-2 | 0 |
| KG-4 | KG-1 | 0 |
| **SS-0, MS-1, BZ-1** | CI-1 | 0 |
| ZS-1 | CI-1, CI-2 | 0 |
| ZS-2 | CI-1, ZS-1 | 0 |
| ZS-10a, TR-8a | CI-1 | 0 |
| CL-1, CL-8a, CL-8b, CL-16, CL-21 | CI-1 | 0 |
| CL-22, CL-23a, CL-23b, CL-23d, CL-23e, CL-23f | BZ-1, MS-1 | 1 |
| CL-23c | RN-7 | 1 |
| IN-5 | ZS-2 | 1 |
| RN-2 | CI-3, RF-1 | 1 |
| RN-3 | RN-1a, CI-8; twin RN-4 | 1 |
| RN-4 | CI-1; twin RN-3 | 1 |
| RN-5 | RN-1b, RN-3, CI-9, KG-1 | 1 |
| RN-6 | RN-3, CL-8b | 1 |
| RN-7 | CI-1 | 1 |
| RN-8 | RN-3 | 1 |
| CL-2 | CL-1 | 1 |
| CL-7 | CL-8b, SS-0, MS-1, BZ-1 | 1 |
| CL-9 | CL-8a | 1 |
| SS-14 | SS-0, MS-1, BZ-1, RN-2 | 1 |
| TR-4 | RN-2 | 1 |
| TR-5a | SS-0, MS-1, BZ-1 | 1 |
| CL-20 | RN-3 | 2 |
| **IN-1** (TR-1) | RN-3, CI-8; twin IN-3 | 2 |
| **IN-3** (TR-2) | RN-4, CI-10; twin IN-1 | 2 |
| **IN-2a** | IN-1; twin IN-4a | 2 |
| **IN-4a** | IN-3, BZ-1, CL-21; twin IN-2a | 2 |
| **IN-2b** | IN-2a, CL-20 | 2 |
| **IN-4b** | IN-4a, IN-2b, CL-21 | 2 |
| **IN-8** | IN-1, IN-2b, CL-20 | 3 |
| **IN-9** | IN-4b, IN-8, CL-21 | 3 |
| IN-12 | IN-1, IN-2b | 3 |
| IN-13 | IN-4b, IN-12 | 3 |
| ZS-3 | CI-9, RN-5, KG-1, KG-2, KG-4, ZS-1, ZS-2 | 2 |
| ZS-4 | ZS-3 | 2 |
| ZS-5a, ZS-6 | ZS-3, ZS-4 | 2 |
| ZS-5b | ZS-5a | 2 |
| ZS-7 | ZS-3, ZS-4, ZS-5a, ZS-5b, ZS-6 | 2 |
| **ZS-8a** | ZS-4, ZS-5a, ZS-5b, ZS-6, ZS-7 | 3 |
| ZS-10b | ZS-8a, ZS-10a | 3 |
| **ZS-8b** | ZS-8a, ZS-10b | 3 |
| ZS-9 | ZS-8b | 4 |
| ZS-10c | ZS-8b, ZS-10b | 4 |
| ZS-11 | ZS-8b, RF-1, RN-2, SS-14 | 4 |
| **IN-6** (TR-3) | ZS-8b, IN-1 | 4 |
| **IN-7a** | IN-5, IN-6 | 4 |
| **IN-7b** | IN-6 | 4 |
| **IN-11** | IN-7b, ZS-9 | 4 |
| CL-3 | CL-2 | 2 |
| CL-4 (new files from wave 0; its hook) | CL-3 | 2 |
| CL-11, CL-12, CL-13 | CL-7 | 2 |
| CL-14 | CL-7, CL-16 | 2 |
| CL-10 | CL-9, RN-3, IN-1 | 2 |
| CL-15 | CL-14 | 3 |
| CL-17 | CL-14, CL-16 | 3 |
| CL-5 | CL-3, CL-4 | 3 |
| CL-6 | CL-5 | 3 |
| CL-18 | CL-11, CL-12, RN-6 | 3 |
| CL-19 | CL-13, CL-18 | 4 |
| **SS-1** | SS-0, IN-2a; twin SS-6 | 3 |
| **SS-6** | SS-0, IN-4a; twin SS-1 | 3 |
| **MS-2** | MS-1, IN-2a; twin MS-7a | 3 |
| **MS-7a** | MS-1, IN-4a; twin MS-2 | 3 |
| **BZ-2** | BZ-1, IN-2a | 3 |
| MS-4 | MS-1, MS-2, IN-5 | 3 |
| SS-2 | SS-1, IN-2b | 4 |
| SS-3 | SS-1, IN-2b | 4 |
| MS-3 | MS-2, IN-2b | 4 |
| MS-5 | MS-1, MS-2, MS-3 | 4 |
| BZ-3 | BZ-2, IN-1, IN-2b | 4 |
| BZ-4 | BZ-2, IN-8; twin BZ-7 | 4 |
| BZ-7 | IN-9; twin BZ-4 | 4 |
| SS-7 | SS-6, IN-4b | 4 |
| MS-7b | MS-7a, MS-3, IN-4b | 4 |
| MS-6a | MS-3, IN-8 | 5 |
| MS-6b | MS-5, MS-6a | 5 |
| SS-5 | SS-2, SS-3 | 5 |
| SS-4 | SS-2, SS-3, IN-8 | 5 |
| MS-8a | MS-5, MS-7b | 5 |
| MS-8b | MS-6a, MS-7b, IN-9 | 5 |
| **SS-10** | SS-0, IN-7a | 5 |
| IN-10 | MS-4, IN-7a | 5 |
| **BZ-5** | BZ-1, BZ-3, IN-7a, IN-11 | 5 |
| SS-8 | SS-3, SS-4, SS-7, IN-9 | 6 |
| MS-8c | MS-6b, MS-8a, MS-8b | 6 |
| SS-11 | SS-10 | 6 |
| MS-9 | IN-10, IN-11, MS-3 | 6 |
| BZ-6 | BZ-3, BZ-4, BZ-5, IN-12 | 6 |
| SS-9 | SS-5, SS-8 | 7 |
| SS-12 | SS-2, SS-4, SS-5, SS-7, SS-9, SS-11 | 7 |
| MS-10 | MS-3, MS-6b, MS-7b, MS-8c, MS-9, IN-12, IN-13 | 7 |
| TR-5b | TR-5a, SS-1, SS-6, SS-10, MS-2, MS-7a, MS-9, BZ-3, BZ-5 | 7 |
| TR-7 | TR-5b, MS-5 | 7 |
| TR-8b | TR-8a, TR-5b, ZS-10a, SS-2, SS-7, SS-11, MS-3, MS-7b, MS-9, BZ-3, BZ-5, IN-11, IN-12, IN-13 | 7 |
| TR-6 | SS-12, MS-10, BZ-6 | 8 |
| TR-9 | RN-3, RN-5, IN-11, IN-12, IN-13, BZ-4, BZ-5, MS-6b, MS-9, ZS-9, ZS-10c | 8 |
| TR-10 | SS-12, MS-10, BZ-6 | 8 |
| CL-24 | CL-4, CL-5, CL-10, CL-15, CL-17, CL-18, CL-19, CL-20, CL-21, CL-22, CL-23a to CL-23f, SS-12, MS-10, BZ-6 | 8 |
| TR-11 | CL-22, CL-23a to CL-23f, CL-24 | 8 |
| TR-12 | everything above | 9 |
| TR-13 | TR-12 | 10 |
| RN-9 | TR-13 | after beta7 |

"Twin" is explained in §6.1: the two merge back to back, so each also waits for the other's needs. Not scheduled: KG-3 (replaced by ZS-9; fallback only). TR-1, TR-2, TR-3 are IN-1, IN-3, IN-6. SS-13 has no work of its own: TR-8b, TR-12 and TR-13 do it, with its criteria.
CL-6 is the one package that may be dropped without asking (CL-D2).

### 8.2 What runs at the same time

| Wave | ycash6 | ycash-dd | kogany and common fork | YEW, YecWallet, servers | Workspace, QA |
|---|---|---|---|---|---|
| 0 | CI-1, CI-4, CI-8, RN-1a, SS-0, BZ-1 | CI-7, CI-10, CL-21 | CI-2, CI-5, CI-9, RN-1b, KG-1, KG-2, KG-4, **ZS-1, ZS-2** | CL-1, CL-8a, CL-8b, CL-16, CL-4 (new files), CI-6 | CI-3, RF-1, MS-1, TR-8a, ZS-10a |
| 1 | RN-3 | RN-4 | RN-5, IN-5 | RN-6, RN-7, RN-8, CL-2, CL-7, CL-9, CL-22, CL-23a to CL-23f | RN-2, SS-14, TR-4, TR-5a |
| 2 | IN-1, IN-2a, IN-2b, CL-20, CL-10 | IN-3, IN-4a, IN-4b | **ZS-3, then ZS-4, ZS-5a, ZS-5b, ZS-6, ZS-7 written side by side** | CL-3, CL-4 (hook), CL-11 to CL-14 | |
| 3 | **SS-1, MS-2, BZ-2**, IN-8, IN-12 | **SS-6, MS-7a**, IN-9, IN-13 | **ZS-8a, ZS-10b, ZS-8b**, MS-4 | CL-5, CL-6, CL-15, CL-17, CL-18 | |
| 4 | SS-2, SS-3, MS-3, MS-5, BZ-3, BZ-4 | SS-7, MS-7b, BZ-7 | IN-6, IN-7a, IN-7b, ZS-9, IN-11, ZS-10c | CL-19 | ZS-11 |
| 5 | SS-4, SS-5, MS-6a, MS-6b | MS-8a, MS-8b | **SS-10, BZ-5**, IN-10 | | |
| 6 | BZ-6 | SS-8, MS-8c | SS-11, MS-9 | | |
| 7 | SS-12, MS-10, TR-5b | SS-9 | | | TR-7, TR-8b |
| 8 | TR-6, TR-10 | | TR-9 | CL-24 | TR-11 |
| 9, 10 | TR-12, then TR-13, on all | | | | |

Waves are about dependencies, not about waiting for a whole row: a package starts when its own needs are met. **Pairs that merge back to back:** RN-3 with RN-4, IN-1 with IN-3, IN-2a with IN-4a, SS-1 with SS-6, MS-2 with MS-7a, BZ-4 with BZ-7. **Pin twins:** BZ-2, BZ-3, SS-5, SS-9, TR-5b.
While kogany waits for ZS-8b, a check of the C++ lines against it is report-only; it is a gate again from TR-6 on.

### 8.3 Critical path

Computed from the table of §8.1 (longest chain of needs, each package counted as one step): **21 steps, through kogany.**

`CI-1 → RN-1a → RN-1b → RN-5 → ZS-3 → ZS-4 → ZS-5a → ZS-5b → ZS-7 → ZS-8a → ZS-10b → ZS-8b → IN-6 → IN-7a → SS-10 → SS-11 → SS-12 → CL-24 → TR-11 → TR-12 → TR-13`

Multisig (IN-10, MS-9, MS-10) and Bonsai (IN-7b, IN-11, BZ-5, BZ-6) are as long up to CL-24. In place of the four steps up to RN-5, `CI-1 → CI-2 → ZS-1 → ZS-2` or `CI-1 → CI-2 → KG-1 → KG-4` is as long. Without kogany the longest chain has 15 steps:
`CI-1 → CI-8 → RN-3 → IN-1 → IN-2a → SS-1 → SS-2 → SS-4 → SS-8 → SS-9 → SS-12 → CL-24 → TR-11 → TR-12 → TR-13`

The first draft had 20 steps. Two needs that were stricter than necessary are gone (KG-2 no longer waits for the rename, RN-3 no longer waits for the kogany half of RN-1), which gives 18. Three packages on the path were cut into parts that one agent can finish (ZS-5, ZS-8, and the early runs ZS-10b), which adds three steps and no work.

So the sync decides the release. It holds up nothing else before SS-12's kogany leg, MS-10, BZ-6 and TR-5b.

Ways to shorten it:

- RN-1a, ZS-1 with ZS-2, and KG-1 start at once, side by side. ZS-3 may start without RN-5 if the rename is late (zakura-sync.md Z.6.2).
- ZS-5a, ZS-5b, ZS-6 and ZS-7 are written side by side with ZS-4; they only wait for its crates to **compile**. ZS-4 publishes `zakura-chain` first.
- IN-6, IN-7a and IN-7b start at ZS-8a's commit, not at the merge. The kogany feature files are ready by then.
- Port to ycash-dd as each ycash6 package passes review. Run SS-12, MS-10 and BZ-6 first with the lines that are ready, and add kogany's leg later.

## 9. Open decisions

| ID | Question | Recommendation | Blocked until answered |
|---|---|---|---|
| IN-O1 | The value of `H_U` (SS-O1 and TR-OD1 are this question) | the formula of TR T.4.1: expected tip at the start of deployment + 1,152, rounded up to a multiple of 16. The same for relay, wallets and the peer minimum 270400 | only step 2 of TR-12 |

Other sections keep their own: MS-OD-1, CL-D1 to CL-D3, SS-O2, ZS-O1, ZS-O2. All are listed in ../beta7-plan.md §6 (SS-O2 is settled as "no").

## 10. Not verified

- Nothing was compiled. That the hooks of IN-2a, IN-2b, IN-7a and IN-7b can be behaviour-free is argued from the code read, and proved only by their tests.
- The Falcon decoder's uniqueness was read in the file's own comments and structure, not analysed.
- That 6.25.0-beta6 keeps unknown wallet records through a full session: read in the load path only; IN-8 and TR-9 test it.
- That beta6 ignores a third key in kogany's `pruning_metadata` family, and that no code walks over that family (IN-11 tests it).
- That no coin of a new form was spent under beta6: argued from the interpreter (every such spend was an error at every height), and checked by TR-8a's scan.
- That the hooks of IN-6, IN-7a and IN-7b fit the synced tree: read at upstream `v1.8.9`, not on a merged tree, which does not exist yet.
