# Bonsai as scheme 0x03 (BZ)

Bonsai (ZPQ-B2SB-160) is a hash-based post-quantum signature that a hardware wallet can make in seconds. beta7 adds it as
the third scheme of `OP_CHECKPQSIG`, for plain YEC only, **on the fast testnet only**. Mainnet has no Bonsai height, and none is set here.

The design record is [`../bonsai-pq-scheme-plan.md`](../bonsai-pq-scheme-plan.md) ("the proposal"). This section is what gets built. Where the two differ,
this section wins; §3 lists every difference. The proposal numbers its decisions BZ-1 to BZ-16. Here they are written **BZ-D1 to BZ-D16**, because BZ-n names a package.

Code was read at `origin/upgrade/pqready`: ycash6 `70063b524`, ycash-dd `4f25f8fb5`, kogany `a3fae43dd`, zakura-common-ycash `55d7c3c4`, yew `82d84bd`. Paths without a
repository are ycash6. Upstream: `zakura@v1.10.2` (`7df154ad`), `zakura@v1.11.0` (`5f141638`). Nothing was built or run. "Computed" is arithmetic; nothing here is measured by us.

## 1. Summary

- One registry value behind a height parameter and a script flag. No new opcode, script shape, transaction field or branch ID.
- It applies from **510,400** on the fast testnet, the height of PQREADY there. Wallets, relay and miners use it from the common first-use height `H_U`.
- The registry `pq::IsKnownScheme` stays `{1, 2}`. It decides which vaults, YED mints and price tags exist, at every height. Scheme 3 gets a second, wider predicate.
- An input is 7,945 bytes, about the same as SLH-DSA. Fees follow from the size, as today.
- The foundation packages (00-integration.md, IN) carry every shared hook. The BZ packages fill new files, set one height and test.

## 2. Facts, checked again on 2026-12-23

| Topic | Finding | Source |
|---|---|---|
| Library in upstream releases | `zpq-blake2-160` **0.4.0** in both | `zakura@v1.10.2:Cargo.lock:4189-4192`, the same lines in v1.11.0, checksum `07ca987b…0308` |
| Newer published version | none. crates.io's last is 0.4.0 (2026-12-14), not withdrawn, needs Rust 1.87 | crates.io API |
| Format change since 0.4.0 | none in the published scheme | upstream changelog, "Unreleased": "Keys, signatures and the public API are unchanged" |
| **Unreleased signer fix** | the signer now also wipes hash states and full secret digests (#124, merged after 0.4.0). **0.4.0 does not have it.** The verifier is not affected | upstream `CHANGELOG.md`, "Unreleased" |
| **A possible second format** | "Bonsai v2" is an open draft (#127): signature 9,134 bytes instead of 7,812, faster to verify, opt-in beside v1. Its scriptSig would be 9,232 bytes (computed: 17 × 523 + 298 + 1 + 41 + 1), **over our 9,000-byte relay limit** | upstream pull request #127 |
| Other new crates | tags `zpq-sha2-160` 0.1.0 and 0.2.0, a SHA-2 variant. Not used by Zakura and not ours | upstream tags |
| Proof work | machine-checked bounds in an idealised model were merged 2026-12-17. The proofs that the Rust code matches the specification are still open (#106, #107, #118) | upstream commits and pull requests |
| Security advisories | none published for the library or for Zakura | GitHub API |
| Audit | **no report found.** ZIP 274 (Draft): "An external audit of this scheme is in progress, and deployment depends on its outcome." The library's README still says its hash choices "require review". Zakura still notes "This version awaits a dedicated package review" | zips.z.cash; upstream README; `zakura@v1.11.0:qa/supply-chain/config.toml:638-641` |
| Zcash activation | NU8 at 4,726,000 (test) and 3,685,000 (main), in both releases | `zakura@v1.10.2:crates/zakura-chain/src/parameters/constants.rs:83,117` |
| Our toolchains | ycash6 Rust 1.96.0, kogany newer: both can build the crate. **ycash-dd has 1.63.0 and cannot** | `Cargo.toml:23`; `ycash-dd/depends/packages/native_rust.mk:6` |
| New dependency | `blake2` (RustCrypto) is in neither ycash6's nor kogany's lock file; both have only `blake2b_simd` and `blake2s_simd` | the two `Cargo.lock` files |
| Bit 14 | free on both codebases (bits 0 to 13 used) | `src/script/interpreter.h:40-115`; common fork `interpreter.rs:155-227` |

What this changes: nothing in the choice of library or version. It adds two rules. **Pin 0.4.0 exactly**, and do not move to a later version because it is newer: key and signature lengths do not tell the
revisions apart. And one more mainnet gate: a published signer release that contains the wiping fix.

## 3. Differences from the proposal

| Proposal | Now | Why |
|---|---|---|
| BZ-D4, §4.2, §7: a height above the tip and above 536,224 | **510,400** | ruled by the lead architect |
| §4.2: `pqBonsaiHeight` must be at or above step 2 | Dropped. It must only be at or above PQREADY's height | with 510,400 that rule would refuse the fast testnet. §5 shows why no old block changes meaning |
| §4.6: `PQ_BONSAI_PROTOCOL_VERSION`, minimum from `pqBonsaiHeight` | One version, 270400, and one height `H_U` for all three features | a peer minimum from 510,400 would cut every beta6 node at once |
| BZ-D9: ycash-dd knows the addresses and refuses to **start** on a network that sets the height | ycash-dd has **no Bonsai height** and starts as today | the fast testnet now has the height. A refusal to start would stop ycash-dd there, and with it the replay of 510,400 to 513,487. ycash-dd leaves that chain at 513,488 for lack of Yugen anyway, before any Bonsai spend can exist |
| BZ-D9a: Bonsai addresses where the network has no Bonsai height (ycash6, kogany, wallets) | not decoded and not encoded: "invalid address", as on ycash-dd. With a height set, they decode at every height; a send is refused and the output is nonstandard until Bonsai is usable. `Solver` names the `OP_3` script `TX_PQPKH` everywhere | no wallet can send to an output that nobody can spend. Given up: a friendlier message |
| BZ-D9: Bonsai addresses on ycash-dd | not decoded: "invalid address" | smallest change. Given up: a friendlier message |
| BZ-D13: a `pqbonsai` object in the two template calls | `getblockchaininfo.pqfeatures.bonsai` only | one object for all features. No mining program needs more: the refusal text names the reason |
| §4.7: a Bonsai coin enters Yugen "with no Yugen rule change" | **A bundled deposit refuses it. Use a leaf deposit**, see §4.6 | clients.md finding 5, confirmed in the code |
| BZ-D12: classify by creation height | not needed: classify by script alone | a node that is updated in place completes its index and its pool amounts once, at start (IN-11, IN-12). The result is the same as after a fresh sync, so nobody has to reindex |
| T-3: new rows in `yellowback_pq_vectors.json` | a file of its own, `pq_bonsai_vectors.json` | the old file is owned by other tests on three lines; a new file can be made in parallel |
| Q-2: must a price tag's payee be the coinbase payee? | **No.** The tag's payee is its own setting, `-yellowbackpayoutaddress` | `src/yellowback/index.h:120`, `src/yellowback/policy.cpp:31-34`. A miner paid at a Bonsai address names a Falcon or SLH-DSA key for tags. R4 stays `{1, 2}` |

BZ-D1, D2, D5 to D8, D10, D11, D14 to D16 stand as recommended in the proposal.

## 4. Contract

The names shared with other features are in 00-integration.md §2. This chapter gives what only Bonsai needs.

### 4.1 The scheme

| Item | Value |
|---|---|
| Scheme byte | `0x03`, `pq::SCHEME_BONSAI` |
| Public key, signature | 40 bytes, 7,812 bytes |
| Name in RPC and wallets | `Bonsai`; in the specification ZPQ-B2SB-160 |
| Output | `20 <keyHash:32> 53 c2`, 35 bytes, type `TX_PQPKH`. `keyHash = SHA256(0x03 ‖ pk)` |
| scriptSig | `sig_1 … sig_16 OP_16 pk_1 OP_1`: 15 chunks of 520 bytes, one of 13 (it ends with the hash type), then the key. **19 pushes** (16 + 1 + 1 + 1) |
| scriptSig size (computed) | 15 × 523 + 14 + 1 + 41 + 1 = **7,902** bytes; whole input 7,945 |
| Message | the 32-byte digest an ordinary post-quantum input signs today (ZIP-243, `SIGHASH_ALL` and the other hash types as today), or the shared digest for a group's leader |
| Context | the 6 ASCII bytes `YcashT`. Verification is `zpq_blake2_160::verify(pk, digest, b"YcashT", sig)` |
| Policy signature operations | 20 per input, as the other schemes |
| Addresses | `sqb…` `4D DC 8C`, `tqb…` `4F 64 A1`, `rqb…` `4C 54 77`, 53 characters |
| Reserved, never produced or accepted | `ybb…` `56 AE 66`, `ytb…` `57 21 52`, `yrb…` `57 13 CD` |

### 4.2 When it is valid

- Parameter `pqBonsaiHeight` (C++), `pq_bonsai_height` (kogany). `IsPQBonsaiActive(params, h)` = PQREADY active at `h` and `h >= pqBonsaiHeight`.
- It sets `SCRIPT_VERIFY_PQ_BONSAI = 1 << 14` in `GetVaultScriptFlags` (`src/main.cpp:899`), beside `SCRIPT_VERIFY_PQ`. Without the flag scheme 3 is `SCRIPT_ERR_PQ_SCHEME`, exactly as in beta6 (`src/script/interpreter.cpp:1093-1094`).
- Values: fast testnet 510,400. Mainnet, slow testnet, legacy testnet: none. Regtest: none, or `-pqbonsaiheight=<h>`. ycash-dd: none anywhere, and no option.
- A start with a height below PQREADY's, or with the option off regtest, is refused.

### 4.3 Keys, seeds and modes

- Seed = 60 bytes: `HKDF-SHA256(wallet seed, info = "Ycash PQ key" ‖ 0x03 ‖ index:4 big-endian, L = 60)`. This is today's `DerivePQSeed` (`src/pqkey.cpp:71-82`) with a longer output. Bytes 0 to 39 are the secret, 40 to 59 the public seed.
- Mode: `0` regular (limit 2^21 signatures), `1` custody (2^28). **The mode is part of the key**: one seed gives a different public key in each mode. Default regular.
- Text form for `z_importpqkey` and wallet exports: `3:<mode>:<index>:<120 hex>`. The index is `-1` for an imported key, as for the other schemes.
- Signing: count first and write the count to disk; then sign twice and compare; then `is_canonical`; then release the signature. A mismatch is an error and nothing is released.

### 4.4 RPC

- `getnewaddress "pqbonsai"`. `"pq"` never means Bonsai. It is refused while `pqfeatures.bonsai.nextblock` is false.
- `validateaddress`, `z_validateaddress`, `listaddresses`, `listunspent`: `pqscheme` 3, `pqschemename` `"Bonsai"`.
- `validateaddress` of an own Bonsai key adds `"pqsignatures": {"used": n, "limit": 2097152, "mode": "regular", "exact": bool}`. `exact` is false after a restore.
- Value pools: `transparent_pq` includes Bonsai; `pq_by_scheme` gains the row of scheme 3 where the network has a Bonsai height. There is **no** separate pool id `pq_bonsai`: today's schemes have none either (`src/valuepools.cpp:634-658`).
- Error texts: `pqbonsai-not-active`, `pqbonsai-signature-limit`, `pqbonsai-signer-fault`.

### 4.5 Vector files

1. `pq_bonsai_kat.json`: the library's own `vectors/kat.json` of tag `zpq-blake2-160-v0.4.0`, unchanged, with its licence note and SHA-256.
2. `pq_bonsai_vectors.json`, format `ycash-pq-bonsai-vectors-1`. Rows `keys` (wallet seed, index, mode, 60-byte seed, public key, key hash, script, three addresses), `spends` (`tx`, `nIn`, `spent`, `branchId`, `flags`, `scriptSig`, `digest`, `result`) and
   `invalid_addresses` (the three reserved forms, wrong checksum, wrong length). Signing is deterministic, so a signer must reproduce the **signature bytes**.

Rejected `spends`: Bonsai flag off; PQREADY flag off; key of another scheme; one changed bit in key, signature or digest; the empty context; the context `ZcashT`; wrong chunk sizes; a signature of the wrong length; two executed checks; a wrong branch ID; a second valid counter is **accepted** by consensus and refused by our signer.

### 4.6 What Bonsai coins can and cannot do

| Use | beta7 | What decides it |
|---|---|---|
| Pay to, spend from, change | yes, from `H_U` | §4.2 |
| Shared signature for several coins | yes. Nothing special: the group rule covers schemes 1 to 3 | 00-integration.md §3 |
| Coinbase payout | yes, from `H_U` in our templates. It is a post-quantum address, so step 2 is met | `IsPQCoinbaseScript` with the height (§5, R2) |
| Prover payout of a Yugen bundle | **no** (lead architect, 2026-12-26; beta8 item) | The bundle proof's payee table takes P2SH, P2PKH and schemes 1 and 2 only, so a payout to a Bonsai address is refused with `bad-yugen-bundle-proof`. Not widened: Yugen is not touched in beta7. BZ-6 asserts the refusal (`qa/rpc-tests/pq_bonsai_yugen.py`) |
| **Deposit inside a Yugen bundle** | **no** | `DepositScriptOk` accepts schemes 1 and 2 only, byte for byte (`src/primitives/yugen.h:224-229`). It is consensus. Not widened: Yugen is not touched in beta7 |
| Deposit by a Yugen leaf | expected to work: it is an ordinary input of a v4 transaction, checked by the ordinary script path. UNVERIFIED until BZ-6 tests it | |
| Falcon multisig | no: only scheme 2 | MS §3.3 step 3 |
| Vault owner, YED holder, price tag payee | no | §5, R3 to R5 |
| Payment channel client | no: `MatchPQChannel` takes `OP_1` and `OP_2` only | `src/script/standard.h:147` |

## 5. Why applying from 510,400 changes no old block

The chain is past step 2 (535,072) and past 536,224. So the rule reaches back over blocks that beta6 already judged. For each place where consensus asks about a scheme, this table says what happens to those blocks. "Allows more" means: a block
that was valid stays valid; some blocks that were invalid would now be valid, and none of those is in the chain.

| # | Place | Today | In beta7 | Old blocks |
|---|---|---|---|---|
| R1 | the script interpreter, `src/script/interpreter.cpp:1093-1097`; common fork `vault.rs:304-311` | scheme 3 is an error | valid with flag 14 | allows more. An executed scheme-3 check was always an error, and an unexecuted one still is not looked at |
| R2a | coinbase from step 2: every paid output must be post-quantum, `src/main.cpp:1282-1290`; kogany `check.rs:654` | `OP_3` output refused | accepted | allows more |
| R2b | coinbase from step 1: no output of an inactive scheme, `src/main.cpp:1273-1281`; kogany `check.rs:647` | `OP_3` is an ordinary output, accepted | accepted: Bonsai is active at every height from step 1 on, because 510,400 is below 527,008 | same. **This is the row that would split if the height were above step 1**: then a widened list would refuse outputs beta6 accepted. So the list is asked with the height: below the Bonsai height, and on a network without one, an `OP_3` script is not in it |
| R2c | shielding waived for a post-quantum coinbase coin, `src/main.cpp:887-891`; kogany `zakura-state/src/service/check/utxo.rs:217` | `OP_3` coins not waived between the steps | waived | allows more: such a coin could not be spent at all |
| R2d | payees of a Yugen bundle, `src/yugen/state.cpp:600-609`; kogany `yugen_mempool.rs:187-192`, `get_block_template/ycash.rs:833` | `OP_3` refused from step 2 | accepted | allows more |
| R3 | vault and intent templates, `src/vault/template.cpp:91,158`; kogany `kogany-vault/src/template.rs:43,110,346` | owner scheme 1 or 2 | **unchanged** | same. Widening it would make old `OP_3`-owner outputs into vaults and change `vault_getinfo.statehash` |
| R4 | price tags and fee payees, `src/yellowback/tag.cpp:57-76,124`; kogany `codecs/tag.rs:81,111` | 1 or 2 | **unchanged** | same. Widening it would make an ignored tag count |
| R5 | YED holders and mint owners, `src/yellowback/script.cpp:122-137`, `state.cpp:361-363` | Falcon holders; owners 1 or 2 | **unchanged** | same |
| R6 | channels, `MatchPQChannel`; kogany `codecs/script.rs:249,298` | 1 or 2 | **unchanged** | same |
| R7 | Yugen bundle deposits, `src/primitives/yugen.h:224-229` | 1 or 2 | **unchanged** | same |
| R8 | not consensus: standardness, address index, value pools, wallet | 1 or 2 | scheme 3 added | an `OP_3` output made before the update has no index row and was counted as `transparent_ecc`. The node must handle such a coin by itself: IN-11 (kogany) and IN-12 (ycash6) add what is missing at the first start. The scan of TR-8a lists them for the record |

Rules for the code:

1. `pq::IsKnownScheme` keeps its name, meaning and value set `{1, 2}`: "may own a vault, hold a tag, sign a channel". Its comment says so.
2. `pq::IsPlainScheme` = `{1, 2, 3}`: "may appear in a `TX_PQPKH`". Only the interpreter, the group rule, the coinbase list (with a height) and the policy and wallet code use it.
3. No stored record of the Bonsai height is added to the block database. The guards that exist (`src/init.cpp:2560-2621`) would then stop every upgraded fast-testnet node and ask for `-reindex`. The scan and the replay replace that guard for this one change.
4. The proof is a release gate: TR-8b's scan (no spend of scheme 3, a verdict for each `OP_3` output found) and its replay. BZ-3's test proves the same rule on a made-up chain that does contain such outputs.

## 6. Design choices

**B1. Library.** Options: the upstream crate; our own C verifier; both, with the second only in tests. Chosen: the crate on ycash6 and kogany, and the library's Python verifier (`host/verify.py`) as the test oracle. It is the code Zcash runs. Given up: ycash-dd cannot verify.
**B2. Where it is linked.** ycash6 already links one Rust library into every program, the script library included (`src/Makefile.am:35`). kogany: in `kogany-pq`, beside the C code of the other two schemes. The common fork needs **no** new dependency: its interpreter asks a checker to verify.
**B3. Wallet record.** Options: today's `pqkey` record with scheme 3; a new record type. A 6.25.0-beta6 node that finds an unknown scheme in a `pqkey` record calls the wallet corrupt and does not start (`src/wallet/walletdb.cpp:1069-1074`, `:1271`, `:1331-1334`). It skips a record type it does not know (`:1257`).
Chosen: the new types `pqkey2` and `cpqkey2` of 00-integration.md §2.6. A downgraded node then opens the wallet and does not see the Bonsai coins.
**B4. Four-part check.** Zakura verifies Bonsai in a separate evaluator for a new transaction version (`zakura-zcash-script` 0.0.4 `src/pq.rs`), with its own opcodes 0xba to 0xbc and digest. The Ycash equivalent is `OP_CHECKPQSIG` in v4 scripts, which has none of these. So only the signature function is taken, as a registry value.
Rung: a value in an existing template, the lowest there is. A soft fork is impossible: an unknown scheme is an error today.

## 7. Packages

```
BZ-1 ──┬── BZ-2 ──┬── BZ-3 ───────────────┬── BZ-6
       │          └── BZ-4 with BZ-7 ─────┤
       └── BZ-5 (after BZ-3) ─────────────┘
IN-2a before BZ-2;  IN-2b before BZ-3;  IN-8 before BZ-4;  IN-9 before BZ-7;  IN-7a and IN-11 before BZ-5
```
The YEW core is CL-11, YecWallet CL-5, the servers and readers CL-22 and CL-23a to CL-23f.

### BZ-1: Specification, address proof and vectors
- Repo / base branch / worktree and branch name: workspace for the text, ycash6 for the vectors / `upgrade/pqready` / `wt/b7-bz-spec`, `b7/bz-spec` (one pull request in each)
- Goal: freeze §4 and §5 as normative text, and give every other package its vectors.
- Depends on: none / Can run beside: all.
- Owns files: workspace `docs/plans/yellowback-quantum-spec.md` (new §2.1a and §4.1a only), `scripts/pq_addr_prefix.py`; ycash6 `src/test/data/pq_bonsai_{kat,vectors}.json` (new), `contrib/bonsai-vectors/` (new: a small Rust program that uses the crate's signer), `qa/rpc-tests/test_framework/bonsai_verify.py` (new, from upstream's `host/verify.py`, with its licence). The rows of `docs/mapping.md` are SS-14's. The cross-line manifest row is IN-2a's and IN-4a's
- Contract used or provided: provides §4.1, §4.3, §4.5.
- Steps:
  1. Copy §4 and §5 into the specification. State both predicates of §5.
  2. Add the six versions to the prefix script. Generalise its line that counts "all twelve versions".
  3. Check the tag's commit and the crate's checksum (§2), then copy the KAT file.
  4. Write the generator with fixed seeds. Check each row with the Python verifier and the context `YcashT`.
- Acceptance criteria: `scripts/pq_addr_prefix.py prove` exits 0 for all versions, and no family overlaps, the `sqk` family included (its versions come from 00-integration.md §2.6, so that BZ-1 does not wait for MS-1). The generator run twice gives the same bytes. The Python verifier gives each row's `result`. A row with the context `ZcashT` is REJECTED. `make spec-check` passes.
- Reviews: two (consensus text). One rebuilds a key hash, an address and a digest by hand.
- Risks / traps: upstream calls Bonsai scheme 1. Never copy its number. MS-1 imports `pq_addr_prefix.py` and does not edit it.

### BZ-2: ycash6, the primitive
- Repo / base branch / worktree and branch name: ycash6 / `upgrade/pqready` / `wt/b7-bz-prim`, `b7/bz-primitive`
- Goal: a C++ function that verifies, derives and signs, which no consensus code reaches yet.
- Depends on: BZ-1 (KAT), IN-2a (the stub file). Pin twin on ycash-dd (`bonsai.cpp` is a shim, 00-integration.md §6.1) / Can run beside: SS-1, MS-2.
- Owns files: `src/rust/src/bonsai.rs` (new), the `mod` line in `src/rust/src/lib.rs` and the bridge list in `src/rust/src/bridge.rs`, `Cargo.toml`, `Cargo.lock`, `qa/supply-chain/*`, `src/crypto/pq/bonsai.cpp` (filled in; the header is IN-2a's and stays equal on both lines), `src/test/pq_bonsai_tests.cpp`, `contrib/` licence list, the shim hash
- Contract used or provided: `bool pq::BonsaiVerify(pk, msg32, sig)`; `bool pq::BonsaiKeyGen(seed60, mode, pk)`; `bool pq::BonsaiSign(seed60, mode, msg32, sig, error)`, which signs twice and runs `is_canonical`.
- Steps:
  1. Add `zpq-blake2-160 = "=0.4.0"`. The lock file must carry the checksum of §2. Record our own review of the crate in the supply-chain file.
  2. Write the bridge. A panic must not cross into C++: catch it, return false, log it.
  3. Wipe the seed buffers on the C++ side.
  4. Run all KAT cases, each with its own context, through a test-only entry that takes a context. The product function always uses `YcashT`.
- Acceptance criteria: every KAT case has its expected result, the negative ones included. Vector signatures are reproduced byte for byte in both modes. `pq::BonsaiBuilt()` is still false and the whole existing test suite passes unchanged. The build works offline. Measured and written down: verification, key setup and signing time, both modes, one named machine.
- Reviews: two (cryptography and key handling).
- Risks / traps: `CL-10` changes only `contrib/yugen-sendbuild`, which has its own lock file. Does signing rebuild the key's top tree each time? The cost was not found in the documents: measure it before BZ-4 decides whether to hold keys in memory.

### BZ-3: ycash6, switch on and prove history
- Repo / base branch / worktree and branch name: ycash6 / `upgrade/pqready` / `wt/b7-bz-rule`, `b7/bz-rule`
- Goal: scheme 3 is valid from 510,400 on the fast testnet, and no older verdict changes.
- Depends on: BZ-2, IN-1, IN-2b. Pin twin on ycash-dd (one line of `bonsai.cpp`) / Can run beside: SS-2, MS-3, BZ-4.
- Owns files: `src/crypto/pq/bonsai.cpp` (the one line `BonsaiBuilt`), `src/chainparams.cpp` (**one line**: `pqBonsaiHeight = 510400` in the fast profile), `src/test/pq_bonsai_rule_tests.cpp` (stub from IN-2a), `qa/rpc-tests/pq_bonsai_rule.py`, `qa/rpc-tests/pq_bonsai_history.py` (stubs), `src/fuzzing/PQBonsai/` (new), the shim hash
- Contract used or provided: §4.2, §5.
- Steps:
  1. Set the two lines. Replay `pq_bonsai_vectors.json`.
  2. **History test.** With a 6.25.0-beta6 binary, on regtest with PQREADY, steps 1 and 2, build a chain that holds `OP_3` outputs in ordinary transactions, in coinbases between step 1 and step 2, a vault-shaped output with an `OP_3` owner, and a tag that names scheme 3. Validate it with beta7, Bonsai height = PQREADY height. Compare each block verdict and `vault_getinfo.statehash`. beta7 may accept a block that beta6 refused; never the reverse.
  3. The same with the Bonsai height **above** step 1, to prove R2b: below the height an `OP_3` output is treated as beta6 does, and a transparent spend of an `OP_3` coinbase coin is refused with today's reason (R2c).
  4. Boundary: a spend at height minus 1 is refused in a block; a reorganisation below the height empties the mempool of it. After one to below `H_U` only, the template at `H_U - 1` holds no Bonsai spend.
- Acceptance criteria: steps 1 to 4 pass. `git diff` shows no change in `src/vault/template.cpp`, `src/yellowback/tag.cpp`, `src/yellowback/script.cpp` and `src/primitives/yugen.h`. Rejected: each rejected vector row; a bundled Yugen deposit from an `OP_3` coin; a mint with an `OP_3` owner; a YED output at an `OP_3` script; everything on mainnet parameters.
- Reviews: consensus = two independent, plus the four-part check (§6 B4).
- Risks / traps: kogany gets its height with BZ-5, one or more waves later. Until then a comparison of the C++ lines with kogany is report-only (00-integration.md §8.2). ycash-dd has no Bonsai key in the params tool, so its comparison stays green.

### BZ-4: ycash6, wallet and RPC
- Repo / base branch / worktree and branch name: ycash6 / `upgrade/pqready` / `wt/b7-bz-wallet`, `b7/bz-wallet`
- Goal: make, keep, spend, export and restore Bonsai keys, never beyond a key's limit.
- Depends on: BZ-2, IN-8. **Full twin: BZ-7** (`src/pqkey.*` and `src/crypto/pq/sign.*` must have the same bytes on both lines) / Can run beside: SS-4, MS-6a, BZ-3.
- Owns files: `src/pqkey.{h,cpp}`, `src/crypto/pq/sign.{h,cpp}`, `src/wallet/pqbonsai.{h,cpp}` (stub from IN-2a), `src/test/pq_bonsai_wallet_tests.cpp` (stub), `qa/rpc-tests/wallet_pq_bonsai.py` (stub), `doc/pq-bonsai.md` (new)
- Contract used or provided: §4.3, §4.4.
- Steps:
  1. `DerivePQSeed` returns 60 bytes for scheme 3. `CPQKey` gains the mode. For schemes 1 and 2 nothing changes, and their vectors prove it.
  2. Fill the hooks of IN-8: new address, record `pqkey2`, counter record `pqsigcount`, import and export text.
  3. The counter is written and flushed before the signature is returned. A warning at half the limit, `pqbonsai-signature-limit` at the limit.
  4. Restore: derive with the look-ahead, count the spent inputs of each key on the chain, add 1,024, and mark the count as not exact.
  5. Custody keys are made only with `z_importpqkey` or under the start option `-pqbonsaicustody` (for pools), so that no ordinary user picks that mode by accident.
- Acceptance criteria: seed to address equals the vectors in both modes; dump and import give the same address; the counter survives a kill between write and send; a test limit of 3 refuses the 4th signature; an injected fault gives `pqbonsai-signer-fault` and no signature; `getnewaddress "pqbonsai"` below `H_U` or on mainnet is REFUSED; a 6.25.0-beta6 node opens the wallet, keeps the records and shows the rest of the balance unchanged; the balances still add up.
- Reviews: two (key handling).
- Risks / traps: two copies of one seed count separately. Say so in the document. The fast testnet is where this is learned, not mainnet.

### BZ-7: ycash-dd, the key files of BZ-4
- Repo / base branch / worktree and branch name: ycash-dd / `upgrade/pqready` / `wt/b7-bz-keys-dd`, `b7/bz-wallet` (the same branch name as BZ-4)
- Goal: `src/pqkey.*` and `src/crypto/pq/sign.*` stay byte-identical on both C++ lines, although this line has no Bonsai.
- Depends on: IN-9, the text of BZ-4. **Full twin: BZ-4** / Can run beside: SS-7, MS-7b.
- Owns files: `src/pqkey.{h,cpp}`, `src/crypto/pq/sign.{h,cpp}`
- Contract used or provided: the same functions. Here `pq::BonsaiKeyGen` and `pq::BonsaiSign` are the stubs of IN-4a, which return false.
- Steps: 1. Copy the four files from BZ-4's branch. 2. Build; run this line's key and wallet tests. 3. Write in BZ-4's code no include that this line lacks: if the copy does not compile, BZ-4 changes, not the copy.
- Acceptance criteria: `qa/yellowback-cross-line.py` is green between the two branches. The vectors of schemes 1 and 2 pass unchanged. REJECTED: making or importing a scheme-3 key on this line, with a clear error and no crash.
- Reviews: two (key handling), the same two as BZ-4.
- Risks / traps: merge back to back with BZ-4, or the push tier of both lines is red.

### BZ-5: kogany, primitive and switch-on
- Repo / base branch / worktree and branch name: kogany / `upgrade/pqready` / `wt/b7-bz-kg`, `b7/bz`
- Goal: kogany gives the same verdicts as ycash6.
- Depends on: BZ-1, IN-7a, **IN-11** (before scheme 3 is switched on); BZ-3's recorded chain for step 4 / Can run beside: SS-10, MS-9, IN-10, BZ-4.
- Owns files: `crates/kogany-pq/src/bonsai.rs` (stub from IN-7a), `crates/kogany-pq/tests/bonsai_kat.rs` (new), `crates/zakura-chain/src/parameters/ycash.rs` (**one line**, the height), `crates/zakura-consensus/tests/pq_bonsai_vectors.rs` (new), `testdata/yellowback/pq_bonsai_{kat,vectors}.json` (their hashes in the rows IN-7a made)
- Contract used or provided: §4.1, §4.2, §5.
- Steps: 1. Verify through the crate, with default features off: no signer in the node. 2. Set the height. 3. Replay both vector files through the full script path. 4. Repeat the history test's chain, recorded by BZ-3 as raw blocks. On the synced tree the verifier takes a `BlockHandle`: decode each block with the bounded parser, then `Arc::new(block).into()`.
- Acceptance criteria: every row has the result and error text of ycash6. The history chain gives the same verdict per block. With the Bonsai height above step 1, a transparent spend of an `OP_3` coinbase coin below the Bonsai height is refused with ycashd's reason (R2c). `cargo tree -e normal` shows `zpq-blake2-160` 0.4.0 without its signer feature. Rejected: as BZ-3. `kogany-vault`, `codecs/tag.rs` and `codecs/script.rs` show no diff.
- Reviews: consensus = two independent, plus the four-part check.
- Risks / traps: `Cargo.toml` and `Cargo.lock` belong to IN-7a (which adds the crate) and IN-10. An indexed Bonsai address uses the same disk form as the other schemes, `Hash160(scheme ‖ keyHash)`, so it needs no new variant (`disk_format/transparent.rs:624-629`).

### BZ-6: Cross-line tests, uses and measurements
- Repo / base branch / worktree and branch name: ycash6 (`qa/`, `src/bench/`) / `upgrade/pqready` / `wt/b7-bz-qa`, `b7/bz-qa`
- Goal: show that the two verifying lines agree, that ycash-dd refuses cleanly, and what a Bonsai coin can be used for.
- Depends on: BZ-3, BZ-4, BZ-5, IN-12 / Can run beside: SS-12, MS-10.
- Owns files: `qa/rpc-tests/pq_bonsai_{cross_line,uses,update}.py`, `src/bench/pq_bonsai.cpp` (stubs from IN-2a), the Bonsai heading of `doc/pqready.md`
- Contract used or provided: all of §4.
- Steps:
  1. ycashd and koganyd on one regtest chain across the height. Each mines Bonsai spends that the other accepts.
  2. ycash-dd on the same chain: it follows to the first Bonsai spend and refuses that block with `OP_CHECKPQSIG scheme unknown or not active`.
  3. Uses, with the shielding rule on: a coinbase payout and its spend, a prover payout to a Bonsai address (must fail), a **leaf** deposit into Yugen, a bundled deposit (must fail), a shared group of 10.
  3a. **Update in place** (`pq_bonsai_update.py`): a 6.25.0-beta6 ycashd and a beta6 koganyd mine a block with an output `20 <32> 53 c2`; both are updated on the same directories; the output is spent; both restart; balances and pools equal those of a node synced from genesis.
  3b. A **leaf** deposit of an ordinary matured coinbase coin of scheme 1 and of scheme 2, with the shielding rule on: today's behaviour is recorded and stays the same.
  4. A soak of random spends of all three schemes.
  5. Measure on one machine: verification of the three schemes, a 2 MB block of Bonsai spends, and the worst block of quantum spec R-A1.
- Acceptance criteria: no divergence. In step 3a no node stops and none needs `-reindex`. The result of the leaf deposit is recorded and §4.6 corrected if it fails. The worst Bonsai block is not slower than the worst SLH-DSA block of the same run. The measured table is in the document.
- Reviews: one independent.
- Risks / traps: the 62 µs of upstream was measured on another machine than our 21 to 250 µs. Do not compare them.

## 8. Mainnet gates

None of these is beta7 work, and nothing here sets a mainnet height.
BG-1: a published external audit that covers the pinned format, with no open finding on verification. BG-2: no format change since the pin, or the packages repeated. **BG-2a (new): a published signer release with the memory-wiping fix (#124), and our pin moved to it after review.**
BG-3: Zcash mainnet has run Bonsai spends without a scheme defect for a time the lead architect names. BG-4: an external reader has checked §5 as built. BG-5: BZ-6's measurements repeated on release binaries. BG-6: the lead architect's written decision, height included.

## 9. Open decisions

None that block beta7. For the record: if upstream makes "Bonsai v2" its default, it would be a **new** scheme number here, and it does not fit today's relay limit. Nothing is prepared for it.

## 10. Not verified

- A leaf deposit into Yugen from an `OP_3` coin (BZ-6 step 3).
- Key setup and signing time in the node, a browser and a phone (BZ-2, CL-11).
- That no published audit exists: only the places named in §2 were searched.
- Whether an `OP_3` output already exists on the fast testnet (TR-8a's scan).
- The ZIP text was read through its web page, in part.
