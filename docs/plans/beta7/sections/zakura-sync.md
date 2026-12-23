# beta7: Zakura upstream sync (ZS)

kogany is a fork of Zakura. It last took upstream's changes on 2026-11-02, at `b44ec121d`. This section brings it up to date once, in beta7, and says what comes in, what stays out, and how we prove that nothing got worse.

Code read on 2026-12-23: kogany `origin/upgrade/pqready` `a3fae43dd`, zakura-common-ycash `55d7c3c4`, upstream `zakura-core/zakura` up to `v1.11.0` (`5f141638`), upstream `zakura-core/common` up to `e0e77837`.
"Measured" means a trial merge with `git merge-tree` in a scratch clone. **Nothing was compiled or run**, so a clean merge is not a claim that the result builds. Conflict counts are files, then marked hunks.
"SN-n" is an item of the security notes, a private file that is not published before the fixes ship. An implementation agent gets it with its package.

## Z.1 Summary

1. **Merge point: upstream `v1.8.9` (`23b79deda5419f834f7fa6117ab1a9e171afe189`, 2026-11-16), a full release.** It is commit 352 of the 676 in the range. Then **nine named picks** from the 324 later commits.
2. **Why there and not at v1.10.2 or v1.11.0.** Everything Ycash needs up to that point is before it, and every large thing Ycash refuses is after it: NU8 and the version 7 transaction, NU9, database formats 32 to 35, the new mempool crate, block propagation v1, the post-quantum peer handshake, the mining-gateway network.
3. **One trap alone rules out the later points.** At `v1.10.2` upstream's stored `BlockInfo` row is 68 bytes. kogany's own row is also 68 bytes, with other content. Upstream's reader would take our transaction count for a value pool, and consensus reads those pools. It compiles and passes upstream's tests (Z.4.3).
4. **Method: one real merge commit, resolved by hand in five lanes, followed by one commit per refusal.** Not `-X ours`: measured, it silently drops an upstream check we want, and still lets in five changes we refuse (Z.5).
5. **Order: before the kogany foundation and features, after the rename.** ZS-1 and ZS-2 start at once.
6. No hand port is done twice. KG-1 lands first, two other upstream fixes come with the merge (Z.6.3).

**Two findings about today's kogany, independent of the sync:**

- An operator rule of upstream that has no place on Ycash is still in the tree: SN-2. ZS-1 step 10 removes it.
- `getstandardfee` returns Zakura's 400 zatoshis (`methods.rs:5159-5163`, `unmined/zip317.rs:25`), while kogany's own relay rule uses 500 (`unmined/ycash_relay.rs:47`). Not changed by the sync. ZS-1 pins today's value; correcting it belongs to CI-9.

## Z.2 Facts

### Z.2.1 Where upstream's large changes sit (from the tags)

| Point | Commits after ours | Common crates | State format | NU8 code | Conflicts with kogany: files, hunks in lock files, other hunks |
|---|---|---|---|---|---|
| `v1.8.5` | 130 | 5.3.0 | 30 | no | 49, not split: 136 in all |
| **`v1.8.9`** | **352** | **5.4.0** | 31 (only a marker for builds without Sprout) | **no** | **84, 65, 165** |
| `v1.9.0-rc0` | 403 | 5.4.0 | 31 | no | 96, 65, 197 |
| commit 492 (`5ecec8755`), last before NU7.1/NU8 | 492 | 5.4.0 | 32 | no | 109 files |
| `v1.10.2` | 628 | 7.0.0 | 35 | yes | 129, 83, 317 |
| `v1.11.0` (pre-release) | 676 | 8.0.0-alpha.3 | 35 | yes, and NU9 | 135, 83, 339 |

`v1.9.1` is a release branch, not on `main`. It is not a candidate.

Between `v1.8.9` and `v1.9.0-rc0` lie 51 commits and 12 more conflicted files. They are mostly the new mempool crate, the new transaction relay and pushed blocks. We refuse all three. So the earlier point is better, and it is a release, not a candidate.

### Z.2.2 The common fork

The merge base of `zakura-common-ycash` and upstream Common is `16437a9d` (5.0.0-rc.4). Trial merges:

| Target | Conflicts | Script interpreter |
|---|---|---|
| **5.4.0 (`084ce07f5488cebc580c995bdb7dbf21935f11ff`)**, 57 commits | **4 files**: `ci.yml`, `Cargo.lock`, `Cargo.toml`, `zcash_primitives/src/transaction/mod.rs` (2 hunks) | **untouched** |
| 7.0.0 (`910a1267`), 162 commits | 9 files, 14 hunks in `transaction/mod.rs`, 2 in `interpreter.rs` | conflicts |
| 8.0.0-alpha.3 (`987e5ca7`), 198 commits | the same 9 | conflicts |

At 5.4.0 upstream's `SigHashAllOnly` (their bit 10, our `CHECKSEQUENCEVERIFY`) and their opcodes 0xba to 0xbc **do not exist yet**. The collision of the 2026-12-11 study does not arise in this sync.

### Z.2.3 Files changed by both sides, up to `v1.8.9`

kogany changed 914 files, upstream 2,354, both 232. Of those, 84 conflict and **148 merge without a word from git**. The silent ones are the danger. These wrong results were read in the merged tree:

| # | Silent result | Effect on Ycash if missed |
|---|---|---|
| H-1 | `mempool/storage.rs:378` of the merged tree refuses every transaction with a JoinSplit (`92525097a`) | Sprout holders cannot send through kogany; ycashd relays them |
| H-2 | `DATABASE_FORMAT_VERSION` becomes 31, kogany's minor stays 8 (`3216729d4`) | a new directory `state/v31`; beta6 cannot open it; every published snapshot has the wrong format name |
| H-3 | Sprout proof and signature checks move behind a feature that no kogany build turns on (`1fa18828c`, `07e0d81dc`, `aa403617b`) | above the last checkpoint kogany refuses a block with a JoinSplit that ycashd accepts: **a chain split** |
| H-4 | `getblock <hash> 0` returns the stored bytes (`1aab17764`; `methods.rs:3043` of the merged tree) | a finalized block with Yugen proofs is served **without** its proof sidecar; today it is served with it |
| H-5 | the finalized writer takes spent coins from `spent_outputs` and calls `expect` (`2eea5cc96`; `zakura_db/block.rs:1174,1189-1192,1452` of the merged tree) | kogany adds the coins that Yugen bundle deposits take to the same list. They are not transparent inputs, so the node can **panic on a bundle with a deposit** |
| H-6 | `getstandardfee` returns at least 1,000 (`1e3755827`) | another answer than today |
| H-7 | a pruned node advertises `NODE_NETWORK` and a new bit `1 << 25` (`754079b1d`) | ycashd peers choose it as a sync source and ask for blocks it no longer has. Today a pruned kogany advertises nothing (`start.rs:442-448`) |

The first conflict in the list of "take ours" is as bad: with `-X ours` one upstream check is still **defined** but no longer **called** (SN-9). It would look present and do nothing.

## Z.3 What must survive (the register)

Rule: every row is true on the merged tree. "Guard" is a test that exists today; its name is the check. **"WRITE FIRST"** means ZS-1 adds the test on today's code before the merge.

kogany paths without `crates/` in front. Lines at `a3fae43dd`.

### Z.3.1 Consensus

| # | Decision | Where | Guard |
|---|---|---|---|
| P-1 | Ycash heights, branch IDs, magics, ports, genesis; upgrade order `Ycash` after Sapling, then Shadow, PQREADY, Vault, Yugen before NU5 (K-1, K-5, K-7, K-10) | `zakura-chain/src/parameters/ycash.rs`, `network_upgrade.rs:319,353` | `parameters/ycash/tests.rs:65,108,131,182,209`; `pqready_tests.rs:83,518`; `vault_tests.rs:201,677`; `yugen_tests.rs:271`; `kogany-audit` vault-params leg |
| P-2 | Vault and Yugen are asked by name, never with `>=` | same | `vault_tests.rs:594`, `yugen_tests.rs:422`, `pqready_tests.rs:924` |
| P-3 | Only version 4 from PQREADY on; versions 5 and 6 refused (K-21) | `zakura-consensus/src/transaction.rs:1201-1265,1368-1374` | `transaction/tests/vault.rs:52`; `vault_tests.rs:557`; `yugen_tests.rs:388` |
| P-4 | **Sprout spends are valid** in blocks at every height and in the mempool | proofs: `zakura-consensus/src/transaction.rs:1195`; mempool conflicts: `mempool/storage/verified_set.rs:715` | **none on a Ycash build**: `transaction/tests.rs:3468-3469` is gated `cfg(not(feature = "ycash"))`. Block and mempool: **WRITE FIRST** |
| P-5 | Opcode bytes 0xb2, 0xc0, 0xc1, 0xc2; 0xbb to 0xbf never assigned | common fork `zcash_script/src/vault.rs:89-102`, `opcode/mod.rs:1316` | `vault/tests.rs:260-264,435,538` |
| P-6 | Script flag bits 10 to 13 are ours | common fork `interpreter.rs:209-226` | `vault/tests.rs:253-256`. No test says that **no other name uses these bits**: WRITE FIRST |
| P-7 | Sighash of v4, vault and Yugen transactions | `zakura-chain/src/transaction/sighash/v4.rs`, common fork `zcash_primitives` | `zakura-chain/tests/{vault_sighash,yugen_vectors}.rs`; `testdata/yellowback/vault_vectors.json` |
| P-8 | Vault, YED and Yugen state, vectors byte-equal to ycashd's | `crates/kogany-{vault,yellowback,yugen,pq}` | their test suites; `testdata/*/PIN`; mixed runs compare state hashes |
| P-9 | Two-step post-quantum coinbase rule, Sapling no-deposit rule, their stored heights | `zakura-state/src/service/pq_coinbase_guard.rs:53`, `transaction/check.rs:385-398` | `pq_coinbase_tests.rs`, `pq_coinbase_mixed.py`, `sapling_withdraw_only_mixed.py` (renamed by RN-5) |
| P-10 | Equihash (192,7) from block 570,000 on, bound to the height (K-16) | `zakura-chain/src/work/equihash.rs:49-152` | mainnet block vectors `testdata/ycash-mainnet/`; the sync gate |
| P-11 | Development-fund outputs and the founders' reward history | `parameters/ycash/ydf.rs` | subsidy tests; `value_pools_parity.py` |
| P-12 | Pre-Canopy blocks by checkpoint only; the lists never cover Vault blocks (K-9) | `parameters/checkpoint/ycash-*.txt` | `checkpoint/list/ycash_tests.rs` |
| P-13 | The Zcash fast-sync artefacts are off (K-12) | `finalized_state/vct.rs:627,650` | `is_ycash_network` tests in `vct.rs`; the sync gate |

### Z.3.2 State, storage and snapshots

| # | Decision | Where | Guard |
|---|---|---|---|
| P-14 | State format **30.8.0**. beta6 opens what beta7 wrote, and the reverse. Published snapshots stay valid | `zakura-state/src/constants.rs:103-125` | `disk_format/upgrade.rs:1157`. The number itself: WRITE FIRST. TR-9 tests the directory |
| P-15 | The `BlockInfo` row is upstream's 60 bytes plus our 8 | `disk_format/chain.rs:226` | `ycash_upstream_block_info_row_is_still_60_bytes`. **Never edit this test to make it pass** (`.github/README-kogany.md`, "Before merging an upstream change to BlockInfo") |
| P-16 | A stored block is served with its Yugen sidecar; blocks from Yugen on are never pruned | `zakura_db/block.rs`, `zakura_db/yugen.rs:529` | backup: `non_finalized_state/backup.rs:444`. `getblock 0` of a **finalized** block: WRITE FIRST |
| P-17 | Yugen bundle deposits take part in the coin set, the address index and the pools | `zakura_db/block.rs` (`deposit_outpoints`) | the commit of a block that finalizes with a deposit, through the contextual path: WRITE FIRST (H-5) |
| P-18 | Offline rollback refuses to cross Vault (K-14) | `zakura_db/rollback.rs:508-510` | `zakura_db/vault/tests.rs:532` |
| P-19 | 1,000-block window (K-13), but a reorganisation over 99 blocks stops the node, with its record and restart rules | `non_finalized_state/reorg_guard.rs:51` | `reorg_parity.py` and the tests named in `docs/kogany.md`, "Deep reorganisations" |
| P-20 | The programs `zakura-prune-state` and `zakura-rollback-state` | `crates/zakurad/Cargo.toml:60,65`, `docker/Dockerfile:105,187` | none: ycash-infra builds pruned snapshots with the first (`bundles/state/mainnet/README.md:151-155`). WRITE FIRST (a build check) |

### Z.3.3 Network

| # | Decision | Where | Guard |
|---|---|---|---|
| P-21 | Legacy TCP only; the v2 stack cannot be turned on (K-11) | `zakura-network/src/config.rs:137-143` | `ycash/tests.rs:457,488` |
| P-22 | Service bits: `NODE_NETWORK` for an archive node, none for a pruned one, nothing else | `zakurad/src/commands/start.rs:442-448` | v2 bit: `peer/handshake/tests.rs:783`. The pruned case is asserted only by a test upstream rewrites: WRITE FIRST |
| P-23 | Versions 270013, 270200 and the fast testnet's peer minimum; `MSG_WTX` never sent or accepted; Zcash ports refused | `zakura-network/src/ycash.rs:35-69,212,288` | `ycash/tests.rs:64,140,187,363-411,552` |
| P-24 | 4.25 MiB messages, so a block with its sidecar fits | `zakura-chain/src/serialization/zcash_serialize.rs:18`, `codec.rs` | Yugen codec tests; the limit against `94ba5c418`'s new bounded parser: WRITE FIRST |
| P-25a | A local peer is disconnected but **not banned**; the ban lines in the log have ycashd's words, which the shared scripts read | `address_book.rs:777-800` | none by name: WRITE FIRST. **Upstream deletes this code path** (`822587946`) |
| P-25 | An isolated node redials after 10 s; `disconnectnode` keeps an address out; private addresses are not gossiped | `ycash.rs:240-251,345` | `ycash/tests.rs:718-936` |

### Z.3.4 Mempool, mining, RPC

| # | Decision | Where | Guard |
|---|---|---|---|
| P-26 | ycashd's standardness, sigop cost 20 and **peer scores** | `transaction/check/ycash_standard.rs`; `block.rs:267-273` | `ycash_standard/tests.rs`; `vault_mempool.rs:456`; `sapling_withdraw_only_tests.rs:202`; `mempool_ycash_parity.py` |
| P-27 | ZIP-401 random eviction | `mempool/storage/verified_set.rs` | `storage/tests/eviction.rs:1027` |
| P-28 | Transactions of a disconnected block come back and are checked again | `mempool/reorg_resurrect.rs`, `tip_recheck.rs` | their tests; `reorg_parity.py` |
| P-29 | Conventional input size 150 bytes, marginal relay fee 500 | `unmined/zip317.rs:31`, `ycash_relay.rs:47` | `ycash_relay.rs:163-166` |
| P-30 | Template choice by ycashd's rules: vault and YED filter, Yugen run, no unpaid-action limit | `get_block_template/zip317.rs:81-166,529-536`, `get_block_template/ycash.rs` | `ycash/tests.rs:688`, `zip317/tests.rs:565` |
| P-31 | `getcoinbasetemplatefor`, Sapling and post-quantum payouts, `mining.ydf` 0 | `coinbase_for.rs:151,774`, `config/mining.rs:192,207` | `coinbase_for_parity.py` |
| P-32 | RPC answers and errors of ycashd | `zakura-rpc/src/methods/types/ycash*.rs`, `kogany-rpc` | `rpc_{stock_contract,ycash_parity,verbose_parity,reject_parity}.py`; `ycash_reject/tests.rs:440,689` |
| P-33 | The insight node: `rpc.insight_explorer`, pools by type, transaction count | `config/rpc.rs:165`, `transparent_pools.rs` | `rpc_insight_inputs_parity.py`, `value_pools_parity.py` |
| P-34 | A block off the best chain is served; JSON-RPC 1.0 batches are answered | `methods.rs:1447`, `http_request_compatibility.rs` | `rpc_verbose_parity.py`; the middleware tests |

### Z.3.5 Build, release, process

| # | Decision | Where | Guard |
|---|---|---|---|
| P-35 | Features `ycash`, `yugen`; without them the tree behaves as upstream | `crates/*/Cargo.toml` | `kogany-tests.yml`: the "feature off" and "ycash" jobs |
| P-36 | The common fork by one exact revision (K-2) | `Cargo.toml:199-230`, `deny.toml:483` | `cargo deny`. That **all** lines name one revision: WRITE FIRST |
| P-37 | Name, version, user agent, directories | `crates/zakurad/Cargo.toml`, `application.rs:68-271` | `application.rs:604,633`; `ycash/tests.rs:342,521` |
| P-38 | Actions allowlist (K-15) | `.github/kogany-workflows.txt` | `kogany_audit.py workflows` (blocking) |
| P-39 | Compiler 1.100.0; carry-less multiply flags | `rust-toolchain.toml:5`, `.cargo/config.toml` | the `kogany-yugen` crate refuses to compile without the flags |
| P-40 | The operator rule of SN-2 is off on Ycash | SN-2 | WRITE FIRST, with the fix |

K-3, K-4, K-6, K-8, K-17 to K-20 and K-22 to K-26 touch no upstream file. They need only that the RPCs of P-32 stay.

## Z.4 Triage of the whole range `b44ec121d..v1.11.0` (676 commits)

How to read the classes:

- **TAKE**: comes in with the merge as upstream wrote it, resolved around our hunks.
- **ADAPT**: comes in, with the change named here.
- **REFUSE**: on a Ycash build the old behaviour stays.
- **INERT**: comes in unchanged because no Ycash node runs it. Leaving it out would cost a conflict at every later sync and protect nothing.
- **NOT MERGED**: after `v1.8.9`. It is not in the tree at all, and the next sync will show it again.

A refusal is written as `#[cfg(feature = "ycash")]` around our behaviour, with upstream's behaviour left for the build without the feature. So upstream's own tests keep passing in the "feature off" job, and the audit's `dormancy` check (no upstream test may be deleted) stays green.

### Z.4.1 The upstream fixes, one by one

Each fix in the range was read and judged. The table (commit, whether it applies to Ycash, verdict, how it arrives) is in the security notes, "Upstream fixes and how each arrives". In numbers: five arrive with KG-1, two with the merge as written, two more pairs with the merge and an adaptation, one with KG-2, three with ZS-9. The rest are for the v2 network stack,
version 7 transactions or relay features that Ycash does not run. **ycashd needs no change for any of them.** The ledger (Z.5) records the reason of each commit left out, `634d22b78` and `022cdb9be` included.

### Z.4.2 The merged range by group (352 commits)

| Group | Commits | Verdict | Reason and conditions |
|---|---|---|---|
| M1-SMALL | 11 | TAKE; two pairs ADAPT | small upstream changes, Z.4.1 |
| M2-CONSENSUS | 27 | TAKE under the consensus review gate | behaviour-preserving speed on the path Ycash uses: v4 sighash and txid without ZIP-244 work (`4465e3e1f`, `9165ce6bb`, `19318df72`, `1560bb7ec`), parent coins read once (`a6bb29475`), shielded first (`8ead54aed`), Sapling points in batches (`173a1d0e5`, `c04baa89d`), SHA-256 by `ring` and ARM instructions (`43a7e0716`, `870678be1`), one 256-bit type (`78289363c`). ZIP-244 and Orchard items are inert on Ycash. `a43bc2846` is NU7 only |
| M3-STATE | 28 | TAKE; `2eea5cc96` **ADAPT** | faster commit, address index and metrics; useful for the insight node (`54bcadef4`, `4a35a39f3`, `6c25f150e`). `2eea5cc96`: coins taken by Yugen deposits are read as before, never through the `expect` (H-5). `4098562fc` and `86decaf74` reshape the chain copy that carries our Vault, YED and Yugen state: state hashes must stay equal after a reorg |
| M4-RPC | 19 | TAKE | shorter paths for ordinary calls, 2-second long poll (`a3dc3a670`), state failures are no longer reported as "no such block" (`2affb70f3`). The new shortcut for plain calls (`daba08f66`, `4417c6b93`, `7224b7b18`) must still reach our extension and the 1.0 batches (P-34). `ca67306f6` stays off |
| M5-RAWREADS | 3 | **ADAPT** | a finalized block's stored bytes get their stored sidecar appended, or, simpler, a block at or above the Yugen height uses the old path (H-4). The same in the indexer's `GetBlock` and `05e9f2eac` |
| M6-MEMPOOL | 10 | TAKE; `94d8e99fb` ADAPT | cheaper removal, expiry and gossip. The Sprout owner map of `94d8e99fb` is kept, with a Sprout conflict check |
| M7-LEGACYNET | 36 | TAKE; defaults checked | the TCP path Ycash runs: adverts no longer wait behind a busy request (`7a1a2c4a6`), 2-second block request, no send delay (`0c46f8f85`), one checksum per message for all peers, cached peers first at start. Adverts go to 32 to 64 peers and to the rest 500 ms later. With fewer peers than that nothing is delayed |
| M8-NODE | 14 | TAKE | start-up supervision in one place, one-codegen-unit crates. Conflicts with `start.rs`, which carries 631 changed lines of ours |
| M9-COMMON | 5 | through ZS-2 | Common 5.4.0 |
| M10-SPROUT | 7 | **ADAPT: code in, always on** | `ycash` enables `sprout` in `zakura-consensus`, `zakura-state` and `zakurad`; a compile error if it does not. The format step 31.0.0 of `3216729d4` is **not** registered in a `ycash` build (H-2, H-3) |
| M11-REFUSED | 9 | **REFUSE** | next table |
| M12-ZCASHDATA | 6 | INERT | Zcash checkpoints and release state. Ycash builds read their own lists (P-12, P-13) |
| M13-RELEASECI | 52 | INERT; workflows by K-15 | crate versions follow upstream's in the merge, except the `kogany` package (P-37). New workflows go to `workflows-off/` |
| M14-V2SIM | 125 | INERT | v2 stack, QUIC, simulator, fuzz targets. Some also edit shared files: `4b890507f` alone changes 122 files of our overlay (for example `Arc<Block>` becomes `BlockHandle`). They are why our hunks move |

**The nine refusals in the merged range:**

| Commit | Upstream now | kogany keeps | Reason |
|---|---|---|---|
| `92525097a` | no JoinSplit in the mempool | accepted, with a conflict index | H-1. Valid on Ycash |
| `754079b1d` | pruned nodes advertise `NODE_NETWORK` and bit 25 | none; no new bit on the wire | H-7. The reading side (prefer archive peers) may stay: no Ycash peer sets the bit |
| `1e3755827` | `getstandardfee` at least 1,000 | today's value | H-6 |
| `c6203b162`, `aef7b992b`, `9f2a58ebe`, `8cb1351e6` | templates filled by ancestor package, last 3,000 bytes empty | our selection (P-30) | a Ycash block must pass the vault and YED filter and carry the Yugen run in ycashd's order. **Our selector moves to a new file** `get_block_template/ycash_select.rs`; `zip317.rs` becomes upstream's. That removes a conflict from every later sync |
| `41a5d9b3d` | padded warm-up pings, off by default | off, and refused in a `ycash` configuration | up to 2 MiB per connection, never tested with ycashd peers |
| `78911a2df` | removes two programs | both kept | P-20 |

### Z.4.3 After `v1.8.9` (324 commits, not merged)

| Group | Commits | Verdict | Reason |
|---|---|---|---|
| N1-PICK | 9 | taken now: ZS-9, KG-2 | one with KG-2 (SN-8) and three with ZS-9 (SN-11, SN-12); `000aa8250` (a block announced while the same peer's last block still verifies is remembered, not dropped. The limit for a legacy TCP peer is one block, `zakurad/src/components/inbound/downloads.rs:85`, so with few peers today's kogany waits for the next sync round); `13762b9fd` and `e68c40496` (ask the peer that announced a transaction; today a wrong peer answers "not found" and the download is lost); `2015397fd` (start-up dials do not block); `2eaa52c3c` (`getaddressutxos` cost follows the result, for the insight node) |
| N2-STATICFILES | 3 | REFUSE for beta7 | state format 32, a one-way move of all transaction bodies. Breaks P-14 and every snapshot. Worth a study of its own later |
| N3-NU8NU9 | 80 | **REFUSE** | version 7 and ZIP 248, NU8, NU9, Sapling closed by height, burning, lockbox pool, Bonsai as a Zcash output, formats 33 to 35, fee units of 160 bytes (`f7173ec5b`), `nsmValueBalance`. Ycash's Bonsai is scheme 0x03 of our own opcode and needs only the library |
| N4-MEMPOOLCRATE | 20 | REFUSE | a second mempool for the v2 relay. P-26 to P-28 live in the present one |
| N5-BLOCKRELAY | 20 | REFUSE | unsolicited blocks and service bit 26 (`35f7babbf`), hedged downloads, trusted submission, first-seen order between equal tips (fork choice: `0cdd15c12`, `18c4be65c`) |
| N6-REFUSED | 8 | REFUSE | operator calendar changes, removal of the 13× weight cap (`eb42fe72b`), regtest port edits (Ycash has its own) |
| N7-CONTEXTUALREUSE | 1 | later | `424d4733b` conflicts in 22 files today; pure speed |
| N8-RELEASECI, N9-V2SIM | 52, 131 | not needed | releases, deployment, block propagation v1, QUIC, mining gateways, simulator |

**Why these 80 + 3 commits must not come in half.** In `v1.10.2` the reader in `disk_format/chain.rs` treats every row of 68 bytes or more as "64 bytes of pools, then the size". A counted kogany row is 56 bytes of pools, 4 of size, 8 of count. It would decode with the wrong size and a pool that holds a mix of both. The pin test of P-15 exists for this moment. `v1.8.9` does not touch the row (only a test helper in the same file, `6c98b5c1c`).

### Z.4.4 Coverage

Every commit is in exactly one group. The list below is the data; the program checks it. Run it from the workspace root with `Z` set to any clone of upstream that has the tag `v1.11.0`.

```text groups
M1-SMALL e159ef55b 4f8bfa87e b11b64687 420e93609 4c0c4ad2e 6247e14ad 94ba5c418 f75698f49 658514960 822587946 6536921b0
M2-CONSENSUS 4465e3e1f 9165ce6bb 26cc35d8e 19318df72 a6bb29475 3e77e71d2 90b40faac 8ead54aed d7b2e2cc4 870678be1 dae209840 7f928c07a 6feb085b2 cf549543f 78289363c 44978846c 173a1d0e5 883efda1b 1560bb7ec c04baa89d b12b86649 627a2ddf5 3e6b00fbc 25a226e68 f8c1e597f a43bc2846 43a7e0716
M3-STATE 9902d9d46 dee2dd2c3 54bcadef4 c804e071e 6e0c7b60d c70007fe5 6c25f150e 34e492827 337b2d75e 4a35a39f3 294e3ef9e 2eea5cc96 2eea1b872 8323d9758 cc96db1f7 1a0d4bb5b 4098562fc 0db3e8140 850846a1f 95bbf2670 18a81e35e 72547a524 b2d5b3f5a 8f8804b8f 378c89c42 86decaf74 2996b5000 314c5be17
M4-RPC daba08f66 8b4ad2c3f c5350a968 6189b8ae8 a81e18e85 d1eb1e2c6 7258f67d7 ca67306f6 a0390d952 4417c6b93 afbad1bd8 6121f5633 7224b7b18 c57dda185 f3a2d88af 2affb70f3 bb7e37650 f79d71e17 a3dc3a670
M5-RAWREADS 1aab17764 e5aa2e4ce 05e9f2eac
M6-MEMPOOL ac5aa03b0 3dae7951f a3e67939c 2b7990c4d 6e9c37f08 c8c09ca51 94d8e99fb 697c093fd 54a143ca7 9b918b8f0
M7-LEGACYNET 1f6b1b067 c819678fc 0c46f8f85 341f22a0d 8b3ffc22c 098b93d6e 0d797be8b 8b9010986 5d303dac3 6fe707ad4 7a1a2c4a6 8a2c2360b 854db12b4 578501e76 18e6b8100 d58a32a3b f27ed94f4 846447745 1e5d6518e 22fc3f6fc 4cbf27bbd e97393f9a 45dac774b 376d7c497 71b795899 726deb5e1 1c81faae2 01ff4eadd 4c7a2499a efe1ec840 a94d226f7 344d6bb9c 7911c7d14 3355f7336 79706749d 006720347
M8-NODE b8dd08dfd b3edd0183 fcf34cb0c da633db98 7f7061e16 8a0723c95 14514807d 6cf9115b1 ec002033d 725361a50 6c98b5c1c 140e72482 efa6d1a53 3456b4dd0
M9-COMMON da8348df7 eefab9089 ea15ec0b5 c14cd85fa 369f064e0
M10-SPROUT 1fa18828c 07e0d81dc 96bffdcda aa66c7740 d78cfd213 aa403617b 3216729d4
M11-REFUSED 78911a2df 1e3755827 c6203b162 aef7b992b 8cb1351e6 41a5d9b3d 92525097a 9f2a58ebe 754079b1d
M12-ZCASHDATA c66d76531 59fb44153 b9be9e401 f23e63c24 3e1233abd 95cdad913
M13-RELEASECI 0078499bf 4a0c5506a cfd692bfe c57cfdb67 f5c20398c ddb7fc2d8 feddcaca8 4763d529d 98b72b603 636a97554 510982a33 8c9a9c201 6b1eed9b2 3c5e356d0 3026349c0 c82025ee4 40848547c 82a48d075 21238ee53 55ffb877c d72b7da11 f195bfede 618e972e5 50712a594 ef82a7103 3361239a0 fe180bc08 4a84155a8 f112a9b42 44cd99a81 eabee4d6d b7f7d0c89 cea307d8f 29869ef88 ecadcd97d fd74727ff a4a9fce72 545488e2a 1d9f12604 470dceb89 352db045b c879f071a 6081564b2 e48fb44ac 00aa0cad6 09104d127 41a2e7533 009b60bea 2658b035a afbc69476 59e7af52f 23b79deda
M14-V2SIM c6ee5ea4c c1796e7a6 399dd676a 657f73a1d 4b890507f bbe9e73d1 75e8a70a8 c2ae5f485 9fb3c63ea eb576f349 fb4034fca 25b7ef8ec 572a52cf4 efcf18441 4971c30b8 daf9be0ba e359f2f8d d61fab21c 0ec772b14 731224acd 29d26a509 bc41f1579 ea3e5b22c febedf279 71c2d011b d739dff3a cc01b44ec 710aafb26 1a97d245a 53758f8c4 7439ac32b debba4e31 591c3ee4c 43b4aa1d4 b2618849b 8c97b0651 55438b34e 67972688c 446092401 0b5dd02b4 6c53fe615 957e6c59e 2515d2364 69ba32c5b 42622ace1 67d7ef188 bd3671518 dd8fcf979 a67e77d5c e4437151f 6264aaaab 387b713da df9af66a7 508dd6210 fc0811d76 3b3a6ef35 cbff47bd8 15bd9cd3a a2b556ada 3479f2ed7 044b61222 8ecaa3663 bad5b62d6 33da23b2e 238a0d809 3aef554f1 f73d0fb96 0048985c4 40062ebba 91d930910 fb0c06485 5d6a28142 bd79a2cb2 fd2e52cc5 91c93fdf8 4cfa0c0dc 070be8c1e 3b39f2f6f ced6280bf 30d0985a7 bdedb806d 2ef6b9356 3812981cb 16d198234 2d04da315 03ef5d11c 70190a1c3 71a8eb77a 56dae4e55 c5cbe6508 57dc07f2a 2ad082470 cfd7ee15e 4f014d11d eab271c2d 53d731c90 ff5044d70 847bb54a7 ffeba628e b6a003674 e3a34a057 359a9f585 924807c00 153bb3af2 e82aed1e9 cdd585a09 65ecf74cd 9b13fae8d c85cdcf8f 16bdc4821 d0102ea36 3dea3fad7 8a29af9a8 1b2418c15 3675f1c48 ba5710e21 6ccfb6dc4 849166223 3bb1fa33e 51032be41 8b37f5094 2ec56d404 30a137573 599ae9461 f26ed1093
N1-PICK 13762b9fd 01b14db83 63cc20ff2 e68c40496 2eaa52c3c 2015397fd f4379c87a 338b0e3ba 000aa8250
N2-STATICFILES 519381522 da148cf0a a42e3ccc8
N3-NU8NU9 b6d878125 4a2aaa75f 54b431d3b 45dcceb82 966b9411b c50692aea a0cefe6fa 3b51dfabb 835913d9c d481e17c3 12be8b0c8 3a413aca1 c3fb7e0c8 3efa97877 b53cf4c3c 357e5bad7 4b6f7d9d4 4b9457023 921485fe7 25583d2bf 098737f71 5d666b011 e9ef67982 09a9c9c50 df99327cf 0ea8b64ba 9dc9578e0 48aa02250 c9ec2bbcf f45d53652 022cdb9be c6a5dc904 7ff06aba9 ba67c4da0 6810370ec eac3c3749 cdec8bf6d b96b46e33 4b60a41d7 c7e9fb6af bc77ed71e fa85d9779 61201de5a 3c6503d67 ed06a4e09 c576b5cd4 18315cccc 968016731 d38a60ec1 30ddf94b1 76aaa75d8 b613f680f 634d22b78 6ca556225 e2e7e0201 f7173ec5b 99d73e90c 2993e029d c2d556542 5ccb8cc80 7c932d262 45ceb95cd d016927df 51e4667c1 366b744ea a51e4b63c bc5d824d4 30b3004a9 b974c8f09 f88bae99c d54b261de ef5280004 134530438 471377c21 2008ad926 918c1fe93 c7b8236d5 2ec75b3a0 24a741e3e 3811603ec
N4-MEMPOOLCRATE bf0d8804b 3c17926ee 7734f8cef 93985ff53 d805c3125 0f83d0320 cc3bf27b8 4353a6df8 af4d9dcaf 45cf9801b b8eb98be9 664848dec d2f8cf82f a7d844289 be2c320d2 796c84157 6a724eb4a 4a3a2df91 3b1920845 2b4071d99
N5-BLOCKRELAY 00d02a945 dd25aa429 a6bb43a2d a902d9a4f 35f7babbf 561a9a879 bdb3302c1 e8a1cbe2c efda079b1 40f495b3c e37dc4585 194d784a5 9734e0d14 0cdd15c12 18c4be65c c25aebe8d c2792a9cd e55905f5f e72c14fba 72953bb3b
N6-REFUSED eb42fe72b 4a657c106 4569ed0da d288f5661 7d8da1176 8e37f7d73 f5ce19338 8c8a3501d
N7-CONTEXTUALREUSE 424d4733b
N8-RELEASECI 17f959e06 159316c96 4215c20aa d28559139 04c0eab40 0587215a4 fa78c8fa4 9f6d79f3e 8369b7d0d 01292435e 5663e547f ca464725d 5b57ffe7b 35a7d43d2 bc75a7b8f aa22f24ef f07db9365 a2892e873 78aecf4bb eb1d72684 0779c42b2 aa4a16f01 3cba8497a 5ba878fa2 dc7138bd5 606c3aff4 49b64691d 4a8975e80 6baa1980e 08fa93631 d0c391e1e 0bfd64236 f317549fd db7d24a41 74a5fd657 01625f5a6 29224fcc7 363d66dc2 bbf6618ce f4df2a7e4 a06c64e95 f81a5833d 7df154ade 45b73f388 d560b94d7 c8d890766 c8ec825d8 5dcc7f7ae 2258f06a8 e2e302e1b 1ff9555f3 5f1416383
N9-V2SIM c2a8eebde a2d8bd4e5 0ac2023fb 4546310f4 eecce6295 0d5d03868 56de86666 b3ee78a04 7164a4c60 01c7aec23 5a81cb579 ee5739940 f2f8ef4a6 e749c7caf f27179595 e0d6084e9 c19adda96 d9c179547 5791b6639 02c3cc77f a48862162 74f3e6d91 d2efdd4e7 bcdacb4df 748c991b8 34ccc58c4 01e899c2f 519eb89a8 bbe4a2d60 839cd5a1a 92ae2748a fc2d1cd3c 767725ba1 e87f4f7bb 02f7529f2 37a360bb5 95b8eaf3e 5aa45cbad 3d252d14e 35da34162 54e929bbf e97d58ff4 8e1ced6d9 b221b6b2a 1a071ce11 a7151f427 b779ea997 520671873 1e978bf13 5b1ebe2f1 4d31dc6ff e4b62cb4c cea03ce3b 16a67168c c1bf9f22b 50811d023 10969b209 746bd1a7b 24df4a40d bf06b23a3 a818ff415 35c2c9112 11ed84782 64a785ffb 58b57846e d597ed9eb af07d3dbe 0d6fad5b3 45fd835d3 e08e03738 d734cfd5e 39250b72b 9931081b7 6e8d28487 3b77267b3 cb148173c 46ff08c39 5ecec8755 73e7133a6 4660aaba0 ea3cc7651 5b8aab845 84e633edb eaa616288 4b8713c36 5f3f1aedf 6a902cad0 d77df6b6b 246ee3d65 5860f46a2 a349ba491 2d03ae952 ae80014d3 a95c0bf43 d3d80cc3a 6a04d1982 6203f8af2 b21882cfb 9423f8ab9 3d2b6ae12 fce6edd08 f9abc4bff 2981c01e2 f36834c0c 318c1d7c1 9a3a0467c 19f094107 b19047ac0 ba950217f 3222e1673 28f8b7298 e0328a558 f70a9114f ce6dc7f22 86b0e8961 9a00e1b0e 5dc6cb948 2b7b96127 e4bd18480 6918921b6 3a5ad9bda ed161ed60 548d3364f e956cab6e 6007bd282 a7538de31 49e42642c 11ba7c6bd 82b10fdde d99e5a2f8 acedf2919
```

```bash
python3 -I - "$Z" docs/plans/beta7/sections/zakura-sync.md <<'PY'
import subprocess, sys
z, doc = sys.argv[1:]
log = lambda r: {l[:9] for l in subprocess.run(['git','-C',z,'rev-list',r],capture_output=True,text=True,check=True).stdout.split()}
rows = [l.split() for l in open(doc).read().split('```text groups\n')[1].split('```')[0].splitlines()]
seen = [h for r in rows for h in r[1:]]
m = {h for r in rows if r[0][0] == 'M' for h in r[1:]}
assert len(seen) == len(set(seen)), 'a commit is in two groups'
assert set(seen) == log('b44ec121d..v1.11.0'), set(seen) ^ log('b44ec121d..v1.11.0')
assert m == log('b44ec121d..v1.8.9'), 'the M groups are not the merged range'
print('ok', len(seen), 'commits,', len(m), 'merged,', len(rows), 'groups')
PY
```

Groups were set by subject and changed paths. A candidate for the **next** sync, not for this one: `efda079b1` (koganyd's own miner keeps solving an empty block), which only matters on regtest. **Read by diff here:** the commits of Z.2.3 and the decisive parts of those in Z.4.1 and M11. About 100 more were read for the study of 2026-12-11 (its Appendix A). The rest is known by title and file list only; the lane owners read what they resolve, and ZS-8b reads the 148 silent files.

## Z.5 Method

| Option | Evidence | What it means for the next sync |
|---|---|---|
| (a) one merge with `-X ours` | 84 files resolve themselves. Measured on that tree: one check we want is defined but not called; H-1, H-2, H-5 and H-6 are still in, because they never conflicted | merge base moves, but the tree claims to hold fixes that do nothing. **Rejected** |
| (b) a merge per subsystem | git cannot merge a directory. A path-limited merge would record all of upstream as merged | the left-out half never comes back, in silence. **Rejected** |
| (c) picks only | 164 commits are in the groups we want; 72 of them conflict on their own | the merge base stays at `b44ec121d`: the 129 to 135 conflicted files remain and grow. **Rejected** |
| (d) several real merges at release tags | `v1.8.5` then `v1.8.9`: 49 + 57 files, 300 hunks, against 84 files and 230 hunks at once. Four steps: 131 files, 353 hunks | good for finding a fault, but 30 to 53 % more hunks and a full gate each time |
| **(e) one real merge at `v1.8.9`, resolved by hand in lanes, refusals as separate commits, then picks** | 84 files, 230 hunks, 65 of them in two lock files that are regenerated: **165 by hand** | merge base moves to `v1.8.9`. The next merge against `v1.10.2` shows 85 files and 189 hunks instead of 129 and 317; against `v1.11.0` 93 and 213 instead of 135 and 339 (measured on a tree resolved with `-X ours`, so an estimate) |

**Choice: (e).** "kogany's decisions win" is a rule for the person who resolves a hunk, not an option of git.

**The rule for a hunk, in this order:** (1) a row of Z.3 decides; (2) an M11 or M10 row decides; (3) otherwise take upstream's shape and put our lines back into it, unchanged; (4) if both sides changed the same rule and no row says who wins, stop and ask the coordinator. Never tidy.

**How a refusal stays refused.** Three things together, because each alone has a hole:

1. *Ancestry.* The refused commit is in the history of the merge, so git does not offer it again. Hole: a later upstream edit of the same lines conflicts, and someone may take it.
2. *A ledger*, `qa/UPSTREAM_DECISIONS.md` in kogany: one row per refusal and adaptation, with commit, file, what we keep, the test name, and what would change our mind. The resolver of the next sync reads it first. The next sync starts its triage from group N in Z.4.4.
3. *A test* (ZS-1) that fails if the behaviour returns. A new leg `decisions` in `qa/kogany_audit.py` checks that every ledger row names a test that exists.

**The merge must reach `upgrade/pqready` as a merge commit.** A squash loses the second parent, and the next sync would start from `b44ec121d` again. Pull requests here are normally squashed, so this is said in ZS-8b and checked afterwards.

## Z.6 Order against the rest of beta7

### Z.6.1 Which files meet

Measured: files that a kogany package owns, against files upstream changed up to `v1.8.9`.

| Package | Conflicting files it also edits | Changed by both, no conflict |
|---|---|---|
| RN-5 (rename) | 10: `network_upgrade.rs`, `consensus/transaction.rs`, `network/config.rs` and its vectors, `methods.rs` and its vectors, `state/error.rs`, `mempool.rs`, `mempool/storage.rs` and its vectors | 11 |
| KG-2 | 5: `block.rs`, `block/tests.rs`, `transaction.rs`, `state/error.rs`, `mempool.rs` | 4 |
| IN-6 | 3: `network_upgrade.rs`, `network/config.rs`, `methods.rs` | `network/testnet.rs` |
| IN-7a, IN-7b | 4: `transaction.rs`, `methods/types/transaction.rs`, `Cargo.lock`, `commands/start.rs` | `sighash.rs` (one deleted test), `transparent.rs`, `script/lib.rs` (8 lines), `error.rs`, `transaction/check.rs`, `check/utxo.rs`, `disk_format/transparent.rs` |
| SS-10, SS-11, MS-9, BZ-5 (after IN-7a and IN-7b took the shared hooks) | none | none |
| common fork, IN-5 and MS-4 | none | none: 5.4.0 leaves the interpreter alone |

This is less than 00-integration.md §6.4 expected: the version 7 digest and upstream's post-quantum evaluator are not in this range.

### Z.6.2 Choice

| Option | For | Against |
|---|---|---|
| features first, sync last | features never wait | every hook is resolved a second time in consensus files, and the consensus reviews of the features cover a tree that then changes |
| sync beside the features | none waits | two moving sides in `transaction.rs`, `methods.rs`, `start.rs` |
| **rename, sync, foundation, features** | hooks are written once, on the final shape; the qualification of TR-6 to TR-9 covers the sync as well | kogany's chain is the longest |

**Choice: the third**, as 00-integration.md §6.4 advises. To shorten it:

- ZS-1, ZS-2 and KG-1 depend on nothing but CI-1 and CI-2. They start before the rename.
- The new files of the features (`pq_shared.rs`, `pq_multisig.rs`, `bonsai.rs`, the two policy files) use only our own types. They are written and tested at the same time.
- When the lanes compile (the end of ZS-8a) the branch `b7/zs-merge` is frozen for others to **branch from**. IN-6, IN-7a and IN-7b start there, while the gate runs, and move onto `upgrade/pqready` when the merge lands.
- RN-5 goes first: it is mechanical, bound to RN-3, and its pull request is ready long before the lanes. If it is late, start the merge without it; the renaming script is then run again on the merged tree.

### Z.6.3 Fixes: first or with the merge?

- **KG-1 first: yes.** Four of its five picks are clean today, and picking all five first leaves the merge at the same 84 files (measured). They give the release something even if the sync slips.
- **KG-2: only its step 3 first** (the 4,000 limit). It is our own code, `ycash_standard.rs`, and the features need it. Steps 1 and 2 port two commits that the merge brings in their original form. Doing them first saves one hunk of 230 (measured) and costs a port and two consensus reviews that are thrown away. No release happens in between, so nothing is gained by hurrying. Their acceptance tests move into ZS-4.
- **KG-3:** replaced by ZS-9.
- **KG-4: first.** Its two tests are guards for exactly this merge. Its row in the ledger replaces the row in `docs/kogany.md`.
- **RF-1 is still needed.** After the sync `ref/zakura` is `v1.8.9`, which has no NU8, no Bonsai and no shared authorization. The tags `v1.10.2` and `v1.11.0` in the same clone (RF-1's choice; there is no second checkout) stay the source for those citations.

### Z.6.4 If the sync does not get through

The coordinator stops it, and the lead architect decides, if one of these is true: a red gate row can only be fixed by changing a consensus decision of kogany; or IN-1, IN-2b and ZS-1 to ZS-7 are done and the gate of Z.7 is still red on a row that nobody can explain. Then IN-6, IN-7a and IN-7b go onto today's base, KG-2 (whole) and KG-3 are revived, and ZS moves to directly after the release. Nothing is lost: the lanes, the ledger and the tests stay valid.

## Z.7 The gate: proof that nothing got worse

Two builds with the same compiler and flags: **B** = `v1.9.0-ycash.beta6` for release questions, and the parent of the merge for code questions; **S** = the synced tree before any feature. All rows block unless marked.

| # | What | How | Pass |
|---|---|---|---|
| G-1 | Test suites | on the parent and on S: every job of `kogany-tests.yml` (feature off, `ycash`, `yugen`, fuzz verdicts), `kogany-regtest`, `tests-unit.yml`, debug and `ci-tests` profiles. Compare the lists of test names | no test that passed before fails, is gone, or is newly skipped, except those upstream deleted. Those are listed |
| G-2 | Guards | ZS-1, ledger leg, audit legs `greps`, `dormancy`, `workflows`, `vault-params` | green |
| G-3 | Consensus delta | `git diff <pin> HEAD` over `qa/kogany-consensus-paths.txt`, before (pin `b44ec121d`) and after (pin `v1.8.9`), hunk by hunk | every hunk of ours is there; every new one is explained in the pull request |
| G-4 | Mainnet replay | S syncs from genesis to a height above the last checkpoint and on to the tip, `qa/kogany_sync_gate.py` against ycashd | 0 mismatches, 0 rejected blocks |
| G-5 | Full verification | the same range with `consensus.checkpoint_sync = false`: only blocks up to 1,100,005 go by checkpoint, so that Sapling, Sprout and scripts are really checked | every block accepted. This is the only run that would notice H-3 in old blocks |
| G-6 | Fast testnet replay | from genesis through 510,400, 513,488 and 536,224 to the tip, built with `ycash yugen` | as G-4; vault, YED and Yugen state hashes equal ycashd's at each boundary and at the tip |
| G-7 | Equal coin sets | B and S stop at the same finalized height. A new tool hashes every column family in key order | all digests equal, except the metadata rows named in the tool. This covers the coin set, address index, pools, vault, YED and Yugen state |
| G-8 | Mixed network | kogany with ycashd: all shards of `kogany-mixed`, and `crates/kogany-rpc/qa/*.py`; both sides mine; a reorganisation of 99 and of 100 blocks; B and S on one network | as before; no new `report` row |
| G-9 | RPC contract | the four contract scripts; `doc/kogany-rpc-openrpc.json` before and after; recorded answers of B and S to one list of calls at one height | the same methods, fields and errors, or an entry in the ledger. No new method is needed |
| G-10 | Speed and memory | one machine, B and S in turn, twice each: genesis sync, 5,000 blocks near the tip, start-up, `getblock` 0 and 2, `getaddressutxos` on a busy address, template time with a full mempool, peak memory | S not slower than B by more than 5 %, peak memory not more than 10 % higher. Outside that: explained and accepted by the coordinator, or fixed |
| G-11 | Database | S opens a stopped copy of a beta6 directory (archive, pruned, insight, past 536,224), adds 50 blocks; **beta6 opens it again** and adds 50; S again. Restore of the published snapshots | no resync, no format step, `state/v30` stays; format 30.8.0 |
| G-12 | Peers | version message of S, archive and pruned: version, services, user agent. A hostile peer sends v2 bits, a pushed block, bit 25 and 26 | bytes equal to B's except the version name; no effect |
| G-13 | Long run | S on the fast testnet and as a second mainnet node beside beta6, until 1,000 blocks are finalized on each | equal tips, no panic; memory after the last 100 blocks not more than 10 % above memory after the first 100 |

G-4 to G-7, G-10 and G-13 need long machine time but no attention. G-11 and G-6 run again as TR-9 and TR-8b on the release build.

**Rollback.** Before release: revert the merge commit with `git revert -m 1` (and, before the next sync, revert that revert: write it in the ledger). After release: install beta6 again on the same directory. G-11 proves that this works. It works until a feature of beta7 writes a new record form (00-integration.md §2.6). ZS itself writes none.

## Z.8 Contract

| Name | Value | Used by |
|---|---|---|
| Upstream pin after the sync | `23b79deda5419f834f7fa6117ab1a9e171afe189` (tag `v1.8.9`): `qa/UPSTREAM_PIN`, `kogany-legacy`, `ref/zakura`, `repos.yaml` | all citations `crates/…` without a prefix, RF-1 |
| Common baseline after the sync | `084ce07f5488cebc580c995bdb7dbf21935f11ff` (5.4.0); fork version string `5.4.0+ycash.1`, `zakura-zcash-script` stays `0.0.1+ycash.1` | IN-5, IN-7a, MS-4 |
| Sync branch others may branch from | kogany `b7/zs-merge`, from the commit ZS-8a announces | IN-6, IN-7a, IN-7b, ZS-10b |
| State format | 30.8.0, unchanged | TR-9, snapshots |
| `rpcversion` | not touched here (15 belongs to IN-6) | |
| Ledger | kogany `qa/UPSTREAM_DECISIONS.md`: `commit \| files \| class \| what kogany keeps \| guard test \| reopen when` | the next sync |
| Guard tests | names start with `sync_guard_`, so one filter runs them | CI, G-2 |
| Type change for feature authors | the block a verifier gets is `BlockHandle` (`block.header()`, `block.view().transactions()`), no longer `Arc<Block>`. A block's transaction request carries a `TransactionHandle` and `parent_utxos`, and the script cache is generic, `CachedFfiTransaction<T>`. The full list of touched packages is 00-integration.md §6.6 | IN-7a, IN-7b, SS-10, BZ-5 |

## Z.9 Packages

Order: `ZS-1, ZS-2, ZS-10a (at once) → ZS-3 → ZS-4 → ZS-5a, ZS-6 → ZS-5b → ZS-7 → ZS-8a → ZS-10b → ZS-8b → ZS-9, ZS-10c, ZS-11`. The lanes ZS-4 to ZS-7 are **written** side by side; the arrows say whose crates must compile first. Before ZS-3: CI-1, CI-2, CI-9, RN-5, KG-1, KG-2 step 3, KG-4.

### ZS-1: Guard tests, and the operator rule of SN-2
- Repo / base branch / worktree and branch name: kogany and zakura-common-ycash (one pull request each) / `upgrade/pqready` / `wt/b7-zs1`, `wt/b7-zs1-common`, `b7/zs-guards`
- Goal: every "WRITE FIRST" of Z.3 exists and passes on today's code.
- Depends on: CI-1, CI-2. / Can run beside: ZS-2, RN-5, KG-*, everything.
- Owns files: new files only: `crates/zakura-consensus/src/transaction/tests/sync_guard.rs`, `crates/zakura-state/src/service/finalized_state/tests/sync_guard.rs`, `crates/zakura-network/src/ycash/sync_guard_tests.rs`, `crates/zakurad/src/components/mempool/tests/sync_guard.rs`, `crates/zakurad/tests/sync_guard.rs`, `crates/zakura-rpc/src/methods/tests/sync_guard.rs`, common fork `crates/zcash_script/src/vault/flag_guard_tests.rs`, with one `mod` line each; `qa/UPSTREAM_DECISIONS.md` (new); `qa/kogany_audit.py` and `qa/test_kogany_audit.py` (leg `decisions`); `.github/workflows/kogany-audit.yml` (one matrix entry); the one product file named in SN-2 (the fix)
- Contract used or provided: test names, ledger format.
- Steps:
  1. P-4: a `ycash` build accepts a block and a mempool transaction with a valid JoinSplit that spends from Sprout, and refuses a second one with the same nullifier. Reuse the vectors of `transaction/tests.rs:3469`; build the shape for a Ycash height. Also: `verify_sprout_groth16` runs in a `ycash` build.
  2. P-6: list all names in `Flags`; no two share a bit; bits 10 to 14 have only our names.
  3. P-14: format equals 30.8.0; the list of format steps for `ycash yugen`, by version.
  4. P-16 and H-4: commit a block with a Yugen bundle until it is finalized; `getblock 0`, the indexer's block and P2P `getdata` return the bytes ycashd returns.
  5. P-17 and H-5: the same with a bundle that takes a deposit, through the contextual path; compare coin set and pools with the vector.
  6. P-22: handshake services for archive and pruned; the exact bytes of the version message.
  7. P-24: a block of 2,000,000 bytes plus the largest sidecar passes the codec; 2,000,001 bytes of block are refused.
  8. P-25a; P-20, P-36: a local peer at score 100 is disconnected and not banned, with the log text; the two programs are in the manifest; all lines of `[patch.crates-io]` name one revision.
  9. H-6: `getstandardfee` has the value of the base commit: 400, or 500 once CI-9 step 4 is in. Whichever of the two packages merges second updates the number.
  10. P-40: the fix of SN-2 and its three checks.
- Acceptance criteria: all pass on the base commit, except 10, which passes with the fix; each test is shown to FAIL on a one-line mutation that imitates upstream's change (paste the output); the audit leg fails when a row names a missing test.
- Reviews: one independent plus the coordinator. Step 10: two.
- Risks / traps: a test under `cfg(test)` without the feature proves nothing (M24-97). Check that `kogany-tests.yml` lists each one as run.

### ZS-2: Common fork on 5.4.0
- Repo / base branch / worktree and branch name: zakura-common-ycash / `upgrade/pqready` / `wt/b7-zs2`, `b7/zs-common-5.4.0`
- Goal: merge `084ce07f`; no behaviour of the `ycash` build changes.
- Depends on: CI-1, ZS-1 (its common part). / Can run beside: ZS-1's kogany part, KG-*, RN-5. **Before IN-5.**
- Owns files: the whole repository while it is open.
- Contract used or provided: provides the revision ZS-3 pins.
- Steps:
  1. Check that `084ce07f` reproduces the published crates of 5.4.0 that `v1.8.9`'s `Cargo.lock` names, file by file (the method of `doc/fork-sync-rc4.md` in kogany). If one was published from another commit, stop.
  2. `git merge`, four conflicts. `transaction/mod.rs`: `8925bdbf` lets a reader skip the transaction ID; our Yugen field and v4 rules go into both paths.
  3. Version strings `+ycash.1`. Regenerate the lock file.
  4. List for the reviewers the commits that touch what Ycash runs: Sapling verification (`6dac6102`, `17f8c007`, `0bfa7ab2`, `99c62256`), square roots in the pairing curve (`ef8c5415`), `8925bdbf`. The rest is Orchard and Halo 2.
- Acceptance criteria: CI with the feature on and off; ZS-1's flag test; replay of the vault, post-quantum and Yugen sighash vectors; Sapling proofs of 1,000 mainnet transactions verify, and each fails after one bit is flipped; `git diff 084ce07f HEAD` shows the same hunks of ours as `git diff 16437a9d HEAD` did before.
- Reviews: consensus, two independent, four-part check.
- Risks / traps: Common 5.x changed only speed by its commit messages. That is upstream's claim until step 4 and the replay.

### ZS-3: The merge base, lock files and CI
- Repo / base branch / worktree and branch name: kogany / `upgrade/pqready` / `wt/b7-zs3`, `b7/zs-merge`
- Goal: the merge is started once, and four agents can work on it at the same time.
- Depends on: CI-9, RN-5, KG-1, KG-2, KG-4, ZS-1, ZS-2. / Can run beside: feature work in new files.
- Owns files: `Cargo.toml`, `Cargo.lock`, `crates/*/Cargo.toml`, `deny.toml`, `osv-scanner.toml`, `rust-toolchain.toml`, `.config/`, `.github/**`, `docker/**`, `qa/**` except ZS-1's files, `README.md`, `docs/**`, `scripts/**`, `crates/{xtask,zakura-assets,zakura-jsonl-trace,zakura-test}/**` (no conflict in these four crates)
- Contract used or provided: provides the working branch and the lane list.
- Steps:
  1. `git merge --no-commit 23b79deda5419f83`. Commit the tree **with its conflict markers** on the private branch `zs/lanes`, with both parents, so that the lanes share one state. This commit never reaches `upgrade/pqready`.
  1a. **Rule for the lanes.** Each lane's branch holds two groups of commits, in this order: first the resolution (kogany's hooks put back into upstream's shape), then **one commit per refusal or adaptation**, each named by its row of Z.4.2. The lane writes the second group too. ZS-8a replays it on top of the merge commit.
  2. Post the list of conflicts and silent files per lane (`git diff --name-only`, both sides). Counts at `a3fae43dd` (measured): build and CI 15 files, 84 hunks (65 of them in lock files); ZS-4 17 and 31; ZS-5a and ZS-5b together 13 and 26; ZS-6 15 and 30; ZS-7 7 and 23 for RPC, 17 and 36 for `zakurad`.
  3. Manifests: upstream's versions; our features and crates; `ycash` lists `sprout` in `zakura-consensus`, `zakura-state`, `zakurad`; the package `kogany` keeps its name and version; both programs of P-20 stay. The pin to ZS-2's commit is its own commit.
  4. Lock files: upstream's, then `cargo update -p` of the patched crates, never merged by hand. New crates to vet: `ring` as a direct dependency of `zakura-chain`, `const-hex`, `memchr`, `ref-cast`, `ipnet`.
  5. Workflows: the seven new ones (`fuzz-campaign`, `fuzz-campaign-check`, `p2p-fuzz`, `sim-fuzz`, `release-notes`, `temporary-ci-smoke`, `update-testnet-checkpoints`) go to `workflows-off/`, with rows in `kogany-workflows.txt`. No new job runs.
  6. `qa/UPSTREAM_PIN`. `qa/kogany_audit.py`: the default base of `consensus-diff` becomes the pin (see ZS-11).
- Acceptance criteria: `cargo metadata --locked` works; `cargo tree` shows one revision of every fork crate and no crate twice from two sources; `cargo deny`, `cargo vet`, `kogany_audit.py workflows` pass; no file under `.github/workflows/` is new except by a row "kept".
- Reviews: one, plus the coordinator.
- Risks / traps: a clean merge of `Cargo.toml` can drop a feature. Compare the feature lists by script.

### ZS-4: Lane core: chain, script, header chain, consensus
- Repo / base branch / worktree and branch name: kogany / `zs/lanes` / `wt/b7-zs4`, `zs/core`
- Goal: the consensus crates, with every hook of ours in place.
- Depends on: ZS-3. / Can run beside: ZS-5a, ZS-5b, ZS-6, ZS-7.
- Owns files: `crates/zakura-{chain,script,header-chain,consensus,mmr-tree}/**`, `crates/kogany-{pq,vault,yellowback,yugen}/**`
- Contract used or provided: provides the signatures of `Block`, `BlockHandle` and `Request` to the other lanes: resolve `zakura-chain` first and publish it.
- Steps:
  1. `zakura-chain`: `block/serialize.rs` (sidecar and bounded parsing), `network_upgrade.rs`, `transaction.rs`, `transaction/serialize.rs`, `merkle.rs`, `zcash_primitives.rs` (our branch ID mapping meets the new v4 path).
  2. `zakura-consensus`: `block.rs` (both calls named in SN-9; height argument of the Equihash check; vault and Yugen snapshot), `transaction.rs` (context before proofs; keep versions 1 to 3 refused first; Yugen nullifiers stay checked where they are), `checkpoint.rs`, `router.rs`, `script.rs`, `prepared.rs`.
  3. Every new exhaustive `match` on `NetworkUpgrade` gets our upgrades by name, with the arm of Canopy unless ycashd differs.
  4. Read every silent file of the lane against both parents.
- Acceptance criteria: the crates build with no feature, with `ycash`, with `yugen`; their own suites pass as before; ZS-1's core tests; `vault_fuzz_verdicts`. The REJECTED cases of SN-9 and SN-10, each with its old reason. **What needs a running node** (`rpc_reject_parity.py`: the order of reasons for a transaction with two faults) is checked in ZS-8a; this lane's owner fixes a failure.
- Reviews: consensus, two independent, four-part check per hook whose surroundings changed.
- Risks / traps: `BlockHandle` hides the sidecar: check that `yugen_proofs` travels with it. A test initialiser that lacks one of our fields fails only when tests are compiled.

### ZS-5a and ZS-5b: Lane state
- Repo / base branch / worktree and branch name: kogany / `zs/lanes` / `wt/b7-zs5a`, `zs/state-db`; `wt/b7-zs5b`, `zs/state`
- Goal: upstream's faster state on our format, with our indexes. ZS-5a does the database, ZS-5b everything above it.
- Depends on: ZS-5a on ZS-3, ZS-4 (`zakura-chain`, to compile); ZS-5b on ZS-5a. / Can run beside: ZS-6, ZS-7; both are written at the same time.
- Owns files: ZS-5a: `crates/zakura-state/src/service/finalized_state/**`, `crates/zakura-state/src/constants.rs`. ZS-5b: the rest of `crates/zakura-state/**`, `crates/zakura-{storage,scheduler}/**`, `crates/zakura-node-services/**`
- Contract used or provided: provides `RawBlock` with the sidecar to ZS-7.
- Steps, ZS-5a: 1. Format: major 30 in a `ycash` build, 31 without; the step 31.0.0 only without. 2. `sprout` always on: `MAINTAINS_SPROUT_TREE` is true; the marker is never written. 3. `2eea5cc96`: resolve deposit outpoints by the old read (H-5). 4. `RawBlock` and `raw_block_bytes_within` append the stored sidecar (H-4). 5. The read limit of 8 GiB is a ceiling, not a reservation: measure in G-10. 6. Silent files as in ZS-4.
  Steps, ZS-5b: 1. The cheaper chain copy: Vault, YED, Yugen and pool state are copied or shared like the transparent index, and undone on a fork. 2. `backup.rs`: our best-tip file and sidecar, upstream's "write once". 3. Silent files as in ZS-4.
- Acceptance criteria: the crate's own suite with and without features; ZS-1's state tests; `ycash_upstream_block_info_row_is_still_60_bytes` **unedited**. **What needs a running node** is checked in ZS-8a, and the owner here fixes a failure: state hashes after a reorganisation of 99 blocks equal ycashd's; a beta6 directory opens and beta6 opens it again (first pass of G-11).
- Reviews: consensus, two independent.
- Risks / traps: this lane has the largest upstream change of the live crates (115 files, +11,202; 49 files changed by both sides, 13 of them with conflicts).

### ZS-6: Lane network
- Repo / base branch / worktree and branch name: kogany / `zs/lanes` / `wt/b7-zs6`, `zs/network`
- Goal: upstream's TCP path with our peers, bits and versions.
- Depends on: ZS-3; `zakura-chain` of ZS-4 to compile. / Can run beside: ZS-5a, ZS-5b, ZS-7.
- Owns files: `crates/zakura-network/**`, `crates/zakura-{quic,sim,rt}/**`
- Contract used or provided: provides `MisbehaviorReporter`, `handshake_services` to ZS-7.
- Steps: 1. `zakura/**`, QUIC, simulator: upstream's files, then our few hooks. 2. `address_book.rs`, `connection.rs`, `handshake.rs`, `set.rs`, `initialize.rs`: our redial, disconnect, routable and `MSG_WTX` rules. 3. The new score table: our score values, one entry per IP. P-25a moves into it: local peers are spared, the log lines stay. Otherwise a regtest network on one host bans itself. 4. `P2pStack::resolve`: our early return, checked by eye. 5. `tcp_warmup.enabled = true` is refused at start on Ycash.
- Acceptance criteria: `ycash/tests.rs` unchanged and green; ZS-1's bit and byte tests; KG-1's and KG-4's tests. **Checked in ZS-8a**, fixed here: a mixed regtest of three kogany and two ycashd nodes, 100 blocks, B and S in turn: the median time until all five have a block is not more than 10 % above B's.
- Reviews: one independent plus the coordinator; two for steps 3 and 4.
- Risks / traps: 298 files change here, nearly all v2. Do not read them all: read the ones the TCP path calls.

### ZS-7: Lane RPC and node
- Repo / base branch / worktree and branch name: kogany / `zs/lanes` / `wt/b7-zs7`, `zs/node`. Two agents if needed: (a) RPC, (b) `zakurad`.
- Goal: the outside of the node answers as before.
- Depends on: ZS-3; ZS-4, ZS-5a, ZS-5b, ZS-6 to compile. / Can run beside: them, for the text.
- Owns files: (a) `crates/zakura-rpc/**`, `crates/kogany-rpc/**`, `crates/zakura-utils/**`, `doc/kogany-rpc-openrpc.json`; (b) `crates/zakurad/**` without its `Cargo.toml` and ZS-1's change of step 10
- Contract used or provided: P-26 to P-34.
- Steps:
  1. (a) `methods.rs`: our off-chain blocks, pruned message, Yugen run, `BuildTimes`. (a) Move our selector to `get_block_template/ycash_select.rs`; take upstream's `zip317.rs` for the build without the feature. (a) `http_request_compatibility.rs`: the shortcut must hand our methods and batches to our layer. (a) `getstandardfee` as today.
  2. (b) `storage.rs`, `verified_set.rs`: undo `92525097a` with its Sprout map; ZIP-401 eviction; expiry index. (b) `mempool.rs`, `downloads.rs`: our recheck, resurrection and retry around the new block handling. (b) `start.rs`: our tasks inside the new supervision; pruned services. (b) `inbound*`, `download_work.rs`.
  3. Regenerate the OpenRPC file.
- Acceptance criteria: suites of both crates; ZS-1's tests; a `koganyd` starts on regtest and mines; `mempool_ycash_parity.py`, `coinbase_for_parity.py`, `pq_coinbase_mixed.py`; a template with a Yugen run, a vault spend and a YED mint is accepted by ycashd and has the same transactions in the same order as with B.
- Reviews: two for templates and mempool, one for the rest.
- Risks / traps: `methods.rs` has 12 hunks and is also IN-6's and CI-9's file. `getblocktemplate` must not lose `pqcoinbase`.

### ZS-8a: Put together: the tree that compiles
- Repo / base branch / worktree and branch name: kogany / `upgrade/pqready` / `wt/b7-zs3`, `b7/zs-merge`
- Goal: one merge commit, one commit per refusal, and an announced commit that others may branch from.
- Depends on: ZS-4, ZS-5a, ZS-5b, ZS-6, ZS-7. / Can run beside: feature work in new files.
- Owns files: `qa/UPSTREAM_DECISIONS.md`, `doc/sync-zakura-v1.8.9.md` (new), every file for fixes found here
- Contract used or provided: provides the commit "compiles" on `b7/zs-merge`. From then on commits are added, never rewritten.
- Steps:
  1. Join the lanes' first groups. Build the real merge commit with exactly two parents, the tip of `upgrade/pqready` and `v1.8.9`, and the joined tree. No conflict markers: `git grep -nE '^(<{7}|={7}|>{7})( |$)'` finds none that both parents lack.
  2. Replay the lanes' second groups, one commit per refusal or adaptation, each named in its ledger row.
  3. Build with no feature, `ycash`, `ycash yugen`. Announce the commit.
  4. The checks the lanes handed over: `rpc_reject_parity.py`; state hashes equal to ycashd's after a 99-block reorganisation; a beta6 directory opens, and beta6 opens it again; the five-node block time of ZS-6. The lane's owner fixes a failure.
- Acceptance criteria: the three builds; step 4; `git log --merges` shows one merge commit with the two parents; the audit leg `decisions` passes. REJECTED on this tree: every case the lanes list.
- Reviews: the coordinator. The consensus review is ZS-8b's.
- Risks / traps: upstream's commit messages carry attribution lines. The merge brings them in as upstream's history. This is unavoidable, and ZS-11 records it as an exception to AGENTS.md rule 8. Our own messages have none, and picks are rewritten.

### ZS-8b: The gate and the pull request
- Repo / base branch / worktree and branch name: kogany / `upgrade/pqready` / `wt/b7-zs3`, `b7/zs-merge`
- Goal: the sync is on `upgrade/pqready`, as a merge commit, with proof.
- Depends on: ZS-8a, ZS-10b (the two early runs). / Can run beside: IN-6, IN-7a and IN-7b, which are written on the same branch and merge after this.
- Owns files: as ZS-8a
- Contract used or provided: the synced `upgrade/pqready`.
- Steps:
  1. The remaining silent files: two agents read half each and sign the list of 148.
  2. G-1 to G-3, G-8, G-9, G-12.
  3. Record: conflicts and their resolution, gate results, as `doc/sync-zakura-20261102.md` did.
  4. Merge **with a merge commit**, own title and text (rule 8). GitHub allows it in this repository. Then check: `git merge-base upgrade/pqready v1.8.9` prints `23b79ded…`.
- Acceptance criteria: the gate rows of step 2; ZS-10b's report; every row of Z.3 has a green test or a signed reading; the merge-base check.
- Reviews: consensus, two independent of the lane authors, on `git diff <pin> HEAD` of the consensus paths and on the ledger. Two passes: "is every hook of ours still there", then "what did upstream change that nobody listed".
- Risks / traps: a squash would lose the second parent, and with it the point of the whole sync.

### ZS-9: The later picks
- Repo / base branch / worktree and branch name: kogany / `upgrade/pqready` / `wt/b7-zs9`, `b7/zs-picks`
- Goal: the three picks of SN-11 and SN-12, then `13762b9fd`, `e68c40496`, `2015397fd`, `2eaa52c3c`, `000aa8250`, one commit each.
- Depends on: ZS-8b. / Can run beside: IN-6, IN-7a, IN-7b, SS-10. **Before IN-11**, which edits `rollback.rs` and `non_finalized_state/chain.rs` too.
- Owns files: `crates/zakura-state/src/service/finalized_state/zakura_db/rollback.rs`, its test, `crates/zakura-state/src/service/{read.rs,read/address/utxo.rs,read/tests/vectors.rs,non_finalized_state/chain.rs,non_finalized_state/chain/index/tests.rs}`; `crates/zakura-network/src/peer_set/{set.rs,set/tests/getdata_routing.rs,initialize.rs,driver.rs,tx_retry.rs}`, `peer/error.rs`; `crates/zakurad/src/components/inbound/downloads.rs`, `mempool/downloads.rs` and tests; `docker/entrypoint.sh`
- Contract used or provided: none.
- Steps: measured on the synced tree: the container pick is clean; `2015397fd` and `2eaa52c3c` conflict in one test file each; the others need a small port, the pruned-node pick without its hedge tests. `000aa8250` (trial not made) without its hedged-download and local-submission parts: keep the newest hash a peer announces while its one slot is busy, fetch it when the slot frees. Ledger rows for all.
- Acceptance criteria: upstream's test for each; the ZS-9 list of the security notes; two blocks announced by one ycashd peer within the time the first needs to verify are both fetched without waiting for the next sync round; a transaction announced by a busy peer arrives from that peer; `getaddressutxos` gives the same answer as before on the insight node.
- Reviews: one independent plus the coordinator.
- Risks / traps: if this is late, it is the first thing to leave out of beta7, except the pick of SN-11.

### ZS-10a: Digest tool and scripts
- Repo / base branch / worktree and branch name: kogany and workspace / `upgrade/pqready` / `wt/b7-zs10`, `b7/zs-tools`
- Goal: the tools of G-4 to G-7 and G-10, proved on beta6 against beta6.
- Depends on: CI-1. / Can run beside: everything.
- Owns files: kogany `crates/zakura-state/examples/state_digest.rs` (new; the same file is put into the beta6 tree for its side), workspace `scripts/kogany_sync_bench.py` (new)
- Contract used or provided: digest tool and compare script to TR-8b, TR-9 and IN-11.
- Steps: 1. The digest hashes every column family in key order and prints one line per family. 2. The bench script runs two builds in turn. 3. Try both on beta6 against beta6.
- Acceptance criteria: two beta6 directories at one height give equal digests; a planted difference of one coin is found and named; a missing directory is REFUSED.
- Reviews: one.
- Risks / traps: name the metadata rows that may differ in the tool itself, not in its reader.

### ZS-10b: The two early runs
- Repo / base branch / worktree and branch name: kogany / `upgrade/pqready` / runs from `b7/zs-merge`; no code
- Goal: evidence for the merge: G-6 (fast testnet from genesis) and a mainnet run from the newest snapshot.
- Depends on: ZS-8a, ZS-10a. / Can run beside: ZS-8b's reading, IN-6, IN-7a, IN-7b.
- Owns files: records in `qa/kogany-sync-results.md`
- Contract used or provided: the report ZS-8b waits for.
- Steps: 1. G-6. 2. Mainnet from the newest snapshot to the tip, against ycashd. 3. Start G-5 now, it is the longest; its result belongs to ZS-10c.
- Acceptance criteria: 0 mismatches, 0 rejected blocks in both runs.
- Reviews: the coordinator.
- Risks / traps: never run on a live directory.

### ZS-10c: Full replay, equality, measurements
- Repo / base branch / worktree and branch name: kogany and workspace / `upgrade/pqready` / `wt/b7-zs10c`, `b7/zs-qualify`
- Goal: G-4, G-5, G-7, G-10, G-11, G-13. **Release gate**, not a merge gate.
- Depends on: ZS-8b, ZS-10b. / Can run beside: IN-6, IN-7a, IN-7b, features.
- Owns files: records in `qa/kogany-sync-results.md` and `docs/plans/beta7/`
- Contract used or provided: the G-11 run that TR-9 repeats.
- Steps: 1. Runs by the table of Z.7. 2. One table with both sides, machine, compiler, flags.
- Acceptance criteria: the table of Z.7.
- Reviews: one independent rerun of the comparison on the recorded data.
- Risks / traps: one heavy job at a time on a machine whose speed is being measured. Both builds must take the same blocks from the same peer for G-10.

### ZS-11: Re-pin
- Repo / base branch / worktree and branch name: workspace, kogany, zakura-common-ycash / `upgrade/pqready` / `wt/b7-zs11`, `zs/repin`
- Goal: everything that names the old baseline names the new one.
- Depends on: ZS-8b, RF-1, RN-2, SS-14 (same files). / Can run beside: ZS-9, ZS-10c.
- Owns files: `repos.yaml` (entries `ref/zakura`, `kogany`, `zakura-common-ycash`), `AGENTS.md` (layout block, third-node-line paragraph), `docs/mapping.md` pins table and §24, `docs/plans/kogany/kogany-yellowback-plan.md` (§4.2 rule 7, findings log), `yellowback.code-workspace` if the path text changes
- Contract used or provided: the citation base.
- Steps:
  1. `ref/zakura`: the procedure of rule 1 (`chmod -R u+w`, checkout, `chmod -R a-w`), tag `v1.8.9`.
  2. `kogany-legacy` and `zakura-common-ycash-legacy`: fast-forward to the two baselines of Z.8 (`bdbca121` is an ancestor of `084ce07f`). `scripts/bootstrap.sh` compares them with `repos.yaml`, so all move in one change.
  3. **`kogany-baseline` stays where it is** (`7924d1627`, the W0 commit). Moving a published tag rewrites a record. But as the default base of `consensus-diff` it would now show all of upstream's 352 commits as ours, so ZS-3 step 6 made the pin the default.
  4. `docs/mapping.md` §24: a script lists every citation `crates/…:line` without a prefix, finds the cited line at `b44ec121d`, and looks for the same text at `v1.8.9`. Found once: the number is updated. Not found, or found twice: the package's author opens both files, corrects or removes the citation, and lists it in the pull request. New rows M24-*: `BlockHandle`; `sprout` feature; format 31 refused; raw blocks and the sidecar; per-IP scores; the check of SN-9 (neutral words until the release).
  5. Kogany plan, rule 7: "at least monthly" becomes: a sync per release line; the target is a **release**, not `main`; triage starts from the ledger; before NU8 code may enter: the row layout (P-15), the flag and opcode collisions, and a decision on the state format.
  6. AGENTS.md rule 8: one sentence that the history of an upstream merge keeps upstream's own commit messages.
- Acceptance criteria: `make status`, `scripts/check-ref-pins.sh` and `make bootstrap` on a clean machine pass; `make diff` shows only our delta for both forks; the citation script reports none unresolved; `kogany_audit.py all` prints no "differs" note.
- Reviews: one; the coordinator samples 20 citations.
- Risks / traps: citations with a commit prefix are history and stay. The sections of beta7 cite kogany at `a3fae43dd`: their line numbers move with the merge, so implementers search by name.

## Z.10 Effect on the other sections

| Section | Change |
|---|---|
| maintenance.md | KG-1, KG-4: as written, before ZS-3. KG-2: only step 3 now; steps 1 and 2 come with ZS-4; the whole package is the fallback. KG-3: replaced by ZS-9. RF-1: still needed; after ZS-11 its text "kogany's baseline" means `v1.8.9`. M-OD1: answered by the ruling. The "read and not taken" list of M.3.1 agrees with Z.4 |
| 00-integration.md | the edge KG-2 → ZS becomes KG-2 step 3 → ZS-3. IN-5 waits for ZS-2. IN-6, IN-7a and IN-7b branch from `b7/zs-merge` when ZS-8a announces it. §6.4: `sighash.rs`, `interpreter.rs` and `address.rs` do **not** meet upstream in this range |
| test-and-release.md | TR-8b and TR-9 reuse ZS-10a's tools; TR-12 lists the peer and operator changes of M7 in the release notes, and the line given in SN-2 |
| features | block arguments change from `Arc<Block>` to `BlockHandle` |

## Z.11 Open decisions

| ID | Question | Recommendation | Blocked until answered |
|---|---|---|---|
| ZS-O1 | Is `v1.8.9` accepted as the meaning of "synced"? It leaves 315 of upstream's 324 later commits out | **Yes.** 80 are NU8 or NU9; about 234 serve the v2 stack, the second mempool, block relay we refuse, or releases; formats 32 to 35 would end the exchange of data directories with beta6. A later point costs 45 to 51 more conflicted files, the Common jump to 7.0 or 8.0, and the row trap of Z.4.3 | ZS-3 (ZS-1 and ZS-2 are needed either way, ZS-2 for 5.4.0 only) |
| ZS-O2 | the operator rule of SN-2 | off on Ycash (ruled 2026-12-23) | step 10 of ZS-1 |

## Z.12 Not verified
- Nothing was built. That the merged tree compiles in the three builds, and how many call sites break without a conflict, is unknown until ZS-8a.
- That `084ce07f` is byte-equal to the published 5.4.0 crates (ZS-2 step 1).
- H-5 is read, not triggered: a panic needs a contextually checked bundle with a deposit.
- H-4: that no other step adds the sidecar behind `raw_block_result` was read in `read/block.rs` and `methods.rs` only.
- What the new score table does with several peers behind one address on the test networks.
- Upstream's speed claims. G-10 decides.
- Titles and file lists, not diffs, are the basis for most INERT and NOT MERGED commits (Z.4.4).
