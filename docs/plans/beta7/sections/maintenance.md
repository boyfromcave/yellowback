# beta7: maintenance (RN rename, KG kogany fixes, CI tooling, RF Zakura reference)

The upstream Zakura sync of kogany is in this plan with its own section, `zakura-sync.md` (ZS), by the ruling of 2026-12-23.

Code read on 2026-12-23 at these `origin` tips (each equal to GitHub when read): ycash6 `70063b524`, ycash-dd `4f25f8fb5`, kogany `a3fae43dd`,
yew `82d84bd11`, yecwallet-dd `0c866b982`, ycash-infra `75f6b82e4`, workspace `6238c6768`.
Zakura code is cited as `zakura@<commit or tag>:path`. "Confirmed" means read in the code; nothing was built or run.
"SN-n" is an item of the security notes, a private file that is not published before the fixes ship. An implementation agent gets it with its package.

## M.0 Summary and order

| Wave | Packages | Why here |
|---|---|---|
| 0a | CI-1 | The `osv-scanner` security check is red in every repository with `contrib/semgrep`. By the merge rule (green CI) nothing else can merge there. It is one pull request per repository, and **each unblocks only its own repository** |
| 0b | CI-2, then CI-3; RN-1a, RN-1b; RF-1; CI-4 to CI-10; KG-1, KG-2, KG-4 | Short, no feature work depends on their content, and they touch files the rename or the features edit |
| 1 | RN-2 to RN-8, one change set | The rename edits the same consensus files as all three features |
| 1b | ZS-3; the foundation packages IN (00-integration.md §7, which took over TR-1 to TR-3); TR-4 | After the rename on each line, before feature branches open in the same files |
| 2 | the features | Cut from the renamed tips |

**Why the rename lands before the features (confirmed from the file overlap).** Of ycash6's 35 affected files, these are also
edited by shared signatures, Falcon multisig or Bonsai: `src/main.cpp`, `src/main.h`, `src/init.cpp`, `src/chainparams.cpp`,
`src/chainparams.h`, `src/consensus/params.h`, `src/txmempool.cpp`, `src/rpc/blockchain.cpp`, `src/wallet/rpcwallet.cpp`,
`src/wallet/wallet.cpp`, `src/wallet/wallet_tx_builder.{h,cpp}`, `src/Makefile.gtest.include`, `src/Makefile.test.include`,
`qa/pull-tester/rpc-tests.py`, `qa/yellowback-vault-params.py`. In kogany: `parameters/ycash.rs`, `network_upgrade.rs`,
`network/testnet.rs`, `zakura-consensus/src/{error.rs,transaction.rs,transaction/check.rs}`, `ycash_reject.rs`, `methods.rs`, `mempool/storage.rs`.
Options: rename first; rename last; rename mixed into each feature. Last would conflict with every feature and force a second
consensus review of reviewed code. Mixed breaks the ruling "rename and nothing else". **Choice: first.**
Feature agents may write code on local branches meanwhile, but cut or rebase onto the RN merge commits before they open a pull request.

## M.1 Contract

### M.1.1 The rename (used by every section)

| Old | New | Where |
|---|---|---|
| "Sapling withdraw-only" (text) | "Sapling no-deposit" | all prose. First mention in a page: "Sapling no-deposit (called withdraw-only up to 6.25.0-beta6)" |
| `getblockchaininfo.saplingWithdrawOnly` | `saplingNoDeposit` (`height`, `nextblock` unchanged; absent where no height is set) | ycash6, kogany. ycash-dd has no such field |
| `bad-txns-sapling-withdraw-only` | `bad-txns-sapling-no-deposit` | ycash6, kogany; the rename changes no score. ycash6 today: 100 in a block, 0 in the mempool (`src/main.cpp:1054-1059,1318-1324`). kogany says 10 in the mempool (`crates/zakura-consensus/src/error.rs:777-779`); **CI-9 step 5** makes it 0 |
| `-saplingwithdrawonlyheight` | `-saplingnodepositheight` | ycash6, regtest only. The old option is **not** kept as an alias |
| `sapling_withdraw_only_height` (kogany config and params-tool key) | `sapling_no_deposit_height` | kogany config; the params tools of all three lines |
| `nSaplingWithdrawOnlyHeight`, `IsSaplingWithdrawOnlyActive`, `SaplingWithdrawOnlyMessage`, `SaplingWithdrawOnlyRefusal`, `RefuseSaplingToIfWithdrawOnly` | `nSaplingNoDepositHeight`, `IsSaplingNoDepositActive`, `SaplingNoDepositMessage`, `SaplingNoDepositRefusal`, `RefuseSaplingToIfNoDeposit` | ycash6 |
| `UpdateRegtestSaplingWithdrawOnlyHeight`, `SetRegTestSaplingWithdrawOnlyHeight`, `Read/WriteSaplingWithdrawOnlyHeight` | same pattern with `NoDeposit` | ycash6 |
| `SAPLING_WITHDRAW_ONLY[_FAST]`, `sapling_withdraw_only[_at]`, `is_sapling_withdraw_only_active`, `SaplingWithdrawOnly*` | `SAPLING_NO_DEPOSIT[_FAST]`, `sapling_no_deposit[_at]`, `is_sapling_no_deposit_active`, `SaplingNoDeposit*` | kogany |
| locals `wo`, `woNow`, `woStored`, `sapling_wo_height`, `withdraw_only` | `nd`, `ndNow`, `ndStored`, `sapling_nd_height`, `no_deposit` | everywhere |
| `sapling_withdraw_only_vectors.json`, `..._2.json` | `sapling_no_deposit_vectors.json`, `..._2.json` | ycash6 `src/test/data/`, kogany `testdata/yellowback/` |
| `format` `ycash-sapling-withdraw-only-vectors-1`, JSON key `withdrawOnlyHeight` | `ycash-sapling-no-deposit-vectors-1`, `noDepositHeight` | both vector files |
| train key `fast-sapling-wo-height`, output `TRAIN_TESTNET_FAST_SAPLING_WO_HEIGHT` | `fast-sapling-nd-height`, `TRAIN_TESTNET_FAST_SAPLING_ND_HEIGHT` | workspace. A train with a version up to 6.25.0-beta6 keeps the old key |
| faucet metrics `faucet_sapling_withdraw_only`, faucet `/info` field `saplingWithdrawOnly` | `faucet_sapling_no_deposit`, `saplingNoDeposit` | ycash-infra (server and page in one image) |

"Withdraw-only" is reserved from beta7 on for a later, stricter rule. No height, rule, score or branch ID changes.
The symbol `W` for the height may stay in prose.

**A small contradiction in the list, settled here.** The list says the vectors differ "only in the reject string and format label",
and also that the search finds nothing. The key `withdrawOnlyHeight` and the `about` / `note` / `name` texts would fail the second. So those
strings are renamed too, and the criterion is checked by a script: all fields `hex`, `valueBalanceSapling`, `saplingSpends`, `saplingOutputs`,
`consensusBranchId`, `checks[].height`, `checks[].valid` are identical, case by case, to the old files.

### M.1.2 The stored height record in ycash6

- Today: key `(DB_FLAG, "saplingwithdrawonlyheight")`, an int (ycash6 `src/txdb.cpp:814-820`).
- New: key `(DB_FLAG, "saplingnodepositheight")`. Read the new key; if absent, read the old one. Write only the new key. Never delete or change the old one.
- Confirmed trap 1: changing the key alone makes a node past 536,224 stop with "has no record of the Sapling withdraw-only height" (`src/init.cpp:2627-2651`).
- **Confirmed trap 2 (not in the list):** the write happens only when `ndStored != ndNow` (`src/init.cpp:2653-2657`). A height read through the fallback equals the current one, so the new key would never be written.
  The reader must also report which key it read, and the write condition becomes "differs, or came from the old key".
- **Limit, accepted:** a data directory first created by beta7 has only the new key. If its chain is past 536,224, 6.25.0-beta6 refuses to open it. The ruling covers a beta6 directory upgraded and downgraded, which works.
  The release notes say so. A snapshot bundle built on beta7 is likewise not for beta6.

### M.1.3 kogany's stored record needs no migration (confirmed)

kogany keeps one text file, `ycash-pq-coinbase-heights`, with up to four numbers told apart **by position** (`crates/zakura-state/src/service/pq_coinbase_guard.rs:50`, `format` `:71-85`, `parse` `:90-109`).
The words "withdraw only" are not in the file or its name. Do not rename the file. Do not add a fifth field in the rename: a three-or-four field reader refuses it (`_ => None`, `:107`).

### M.1.4 Readers and deployment order

Readers of the RPC field, found by a new search over every repository: yewd (`yewd/wallet/src/withdraw_only.rs:21-25`) and the faucet (`images/faucet/faucet.py:571`). The faucet's own page reads the faucet's `/info`
(`images/faucet/testnet.js:38,63`). No other reader exists. Both take `saplingNoDeposit` and fall back to `saplingWithdrawOnly`, and are **deployed before any beta7 node**: a reader that misses the field believes there is no height
and tries deposits the node refuses. The fallback goes away with RN-9.

### M.1.5 The full file list (search redone, case-insensitive, `withdraw[-_ ]?only` and the abbreviations `wo`, `_WO_`)

- **ycash6 (35 files; RN-3):** `.github/workflows/yellowback-tests.yml`; `doc/{pool-operators-pq-payouts,pqready,release-notes,yellowback-mining,yellowback-rpc,yugen-node,yugen-sendmany}.md`; `doc/yellowback-rpc-contract.json`;
  `qa/pull-tester/rpc-tests.py`; `qa/rpc-tests/sapling_withdraw_only{,_heights,_p2p}.py`; `qa/{test_yellowback_vault_params,yellowback-vault-params}.py`; `src/Makefile.{gtest,test}.include`; `src/chainparams.{cpp,h}`; `src/consensus/params.h`;
  `src/gtest/test_sapling_withdraw_only.cpp`; `src/init.cpp`; `src/main.{cpp,h}`; `src/rpc/{blockchain,yellowbackwallet}.cpp`; `src/test/data/sapling_withdraw_only_vectors.json` (and `_2` after RN-1a); `src/test/sapling_withdraw_only_params_tests.cpp`;
  `src/txdb.{cpp,h}`; `src/txmempool.cpp`; `src/wallet/{rpcwallet,wallet,wallet_tx_builder}.cpp`; `src/wallet/wallet_tx_builder.h`. Untouched: `doc/release-notes/release-notes-6.25.0-beta6.md`.
- **ycash-dd (4; RN-4):** `doc/pqready.md:376-377`, `qa/test_yellowback_vault_params.py`, `qa/yellowback-vault-params.py`, `src/txdb.cpp` (one comment). It has no rule and no field.
- **kogany (RN-5, 40 files):** `.github/workflows/kogany-mixed.yml`; `crates/kogany-rpc/qa/sapling_withdraw_only_mixed.py`; `crates/zakura-chain/examples/kogany_vault_params.rs`;
  `crates/zakura-chain/src/{local_genesis,parameters}.rs`; `crates/zakura-chain/src/parameters/{network/error,network/testnet,network_upgrade,sapling_withdraw_only_tests,ycash}.rs`; `crates/zakura-consensus/src/{error,transaction}.rs`;
  `crates/zakura-consensus/src/transaction/{check,check/sapling_withdraw_only_tests,tests}.rs`; `crates/zakura-consensus/tests/nu7_diff_dump.rs`; `crates/zakura-network/src/{config,config/tests/vectors,zakura/testkit/cluster}.rs`;
  `crates/zakura-rpc/src/{methods,methods/tests/vectors,methods/types/ycash_reject,methods/types/ycash_reject/tests}.rs`; `crates/zakura-state/src/error.rs`;
  `crates/zakura-state/src/service/{finalized_state/tests/prop,finalized_state/tests/rollback,finalized_state/vct_fast_sync_fixture,pq_coinbase_guard,write/tests/full_state_coherence,write/vct_authentication_sweep/tests}.rs`;
  `crates/zakurad/src/components/{mempool,mempool/storage,mempool/storage/tests/vectors,mempool/tests/prop}.rs`; `doc/yellowback-rpc-contract.json`; `docs/kogany.md`; `qa/{kogany_vault_params,test_kogany_cross_line,test_kogany_vault_params}.py`;
  `testdata/yellowback/{CHECKLIST.md,PIN,sapling_withdraw_only_vectors.json}`. Untouched: `doc/release-notes/v1.9.0-ycash.beta6.md`.
- **yew (15; RN-6):** `yewd/README.md`; `yewd/facade/src/{yugen,yugen_account}.rs`; `yewd/qa/yewd_sapling_withdraw_only.py`; `yewd/wallet/src/{attest,build,claim,lib,merge,shield,withdraw_only,yed,zsend}.rs`; `yewd/wallet/tests/{common/mod,send_matrix}.rs`.
- **ycash-infra (4; RN-7):** `images/faucet/{README.md,faucet.py,testnet.js,tests/test_faucet.py}`. The private operations repository has one comment with the old name: change it with the next deploy pull request, not alone.
- **yecwallet-dd (2; RN-8):** `docs/yellowback-rpc-contract.json`, `docs/yellowback.md:41`. Untouched: `docs/release-notes/release-notes-6.25.0-beta6.md`. There is no such text in its `src/`.
- **Workspace (RN-2):** `AGENTS.md:174`, `releases/README.md:64`, `scripts/release-train.py:25,97,100,271`, `scripts/test_release_train.py`, `docs/plans/pqready/pqready-plan.md` (a note at the top only: it is the record of a finished run).
  Untouched: `releases/v6.25.0-beta6.yaml`, the two dated decision records. `docs/mapping.md` §26 does **not** contain the words today; it gains one row for the rename.
- **No hits:** librustzcash6, zakura-common-ycash, lightwalletd-dd, yolo, chain-viz, x402-ycash, inzyght, yb-calibration, wyec, hawkeye, kogany-site, ycash-team-site, ycash-pq-paperwallet.

## M.2 RN: the rename

### RN-1a and RN-1b: Land the open second vector file under its old name
- Repo / base branch / worktree and branch name: **RN-1a** ycash6 (#233, `pq/wo-vectors-2`) / `upgrade/pqready` / `wt/b7-rn1-y6`; **RN-1b** kogany (#84, same branch name) / `upgrade/pqready` / `wt/b7-rn1-kg`. Two pull requests that already exist.
- Goal: the rename then moves both vector files at once and no old-name pull request is left open.
- Depends on: RN-1a on CI-1; RN-1b on RN-1a and CI-2. / Can run beside: CI-*, KG-*, RF-1.
- Owns files: RN-1a, ycash6: `src/Makefile.gtest.include`, `src/Makefile.test.include`, `src/gtest/test_sapling_withdraw_only.cpp`, `src/test/data/sapling_withdraw_only_vectors_2.json`. RN-1b, kogany: `testdata/yellowback/{PIN,CHECKLIST.md,sapling_withdraw_only_vectors_2.json}`, `crates/zakura-consensus/src/transaction/check/sapling_withdraw_only_tests.rs`, `crates/kogany-rpc/qa/sapling_withdraw_only_mixed.py`.
- Contract used or provided: provides the second vector file (coinbase, Yugen group, vault and YED, edge values).
- Steps:
  1. ycash6 #233: state on 2026-12-23 is mergeable with no failed check. Update to the tip. Drop its change to `doc/yugen-node.md`: CI-8 edits that file at the same time, and RN-3 writes the sentence under the new name. Let CI run, two reviews, merge.
  2. kogany #84 conflicts, and its diff still contains all of #79 (40 files). Rebuild the branch on the tip with only its own change: the vector file, its replay test, the deeper reorg in the mixed script, the PIN row at the #233 merge commit.
- Acceptance criteria: `sha256` of the file equal in both repositories and in `PIN`; the replay tests of both lines read it; #84's diff has no file under `crates/*/src` other than the test file.
- Reviews: one independent reviewer per repository (tests and vectors only), plus the coordinator.
- Risks / traps: merging #84 as it stands would re-apply old code over later changes. CI-9 step 5 changes one other line of the same test file: whichever merges second rebases.

### RN-2: Workspace: train key, tools and text
- Repo / base branch / worktree and branch name: workspace (`boyfromcave/yellowback`) / `upgrade/pqready` / `wt/b7-rn-ws`, `rn/workspace`.
- Goal: the train tool accepts the new key for beta7 and the old one for published trains.
- Depends on: CI-1, CI-3. / Can run beside: RN-3 to RN-8.
- Owns files: `scripts/release-train.py`, `scripts/test_release_train.py`, `releases/README.md`, `AGENTS.md` (only the pqready paragraph's phrase), the header note in `docs/plans/pqready/pqready-plan.md`, one row in `docs/mapping.md` §26. TR-4 edits the same script **after** this package.
- Contract used or provided: provides `fast-sapling-nd-height`.
- Steps: 1. `PQREADY_TESTNET` (`scripts/release-train.py:100`) becomes a function of the version: old key up to `6.25.0-beta6`, new key after. 2. Same order rule (step 1 < step 2 <= the height, `:262-271`). 3. Tests for both keys, for both keys at once (refused), and for the wrong key for a version (refused). 4. Text.
- Acceptance criteria: `scripts/test_release_train.py` passes; `release-train.py check releases/v6.25.0-beta6.yaml` still passes with that file unchanged (`git diff` empty for it); a beta7 train with the old key is refused.
- Reviews: one.
- Risks / traps: do not edit published trains or dated records.

### RN-3: ycash6: the rename
- Repo / base branch / worktree and branch name: ycash6 / `upgrade/pqready` / `wt/b7-rn-y6`, `rn/sapling-no-deposit`.
- Goal: every name of M.1.1 on this line, nothing else.
- Depends on: RN-1a, CI-8. / Can run beside: RN-2, RN-4 to RN-8 (written in parallel, merged as one change set). **Pair with RN-4** (the params tool is a file both lines must keep identical, 00-integration.md §6.1): the two merge back to back. CL-20 comes after this package.
- Owns files: the ycash6 list in M.1.5.
- Contract used or provided: provides the RPC field, reject reason, option, vector files, message texts that RN-5 and RN-6 copy byte for byte.
- Steps:
  1. `git mv` the three functional scripts, the gtest, the params test and the two vector files; update `src/Makefile.*.include`, `qa/pull-tester/rpc-tests.py`, `.github/workflows/yellowback-tests.yml`.
  2. Rename in `src/consensus/params.h:277-287`, `src/chainparams.cpp:700-703,1106,1328`, `src/main.cpp:893-896,1309-1323,5225`, `src/txmempool.cpp:710,980`, `src/rpc/blockchain.cpp:1707,1773-1779`, `src/rpc/yellowbackwallet.cpp:664-697,1097,1199,1446`, the wallet files.
  3. `src/txdb.{h,cpp}`, `src/init.cpp`: M.1.2, both traps. The old key survives as one named constant with a comment.
  4. Vectors: a script rewrites the strings and compares the kept fields with the old file. It is run in the pull request and its output is pasted.
  5. Params tool: key `sapling_no_deposit_height`, field `nSaplingNoDepositHeight` (`qa/yellowback-vault-params.py:211-238`).
  6. Docs, with the sentence of #233 on the second vector file. Links to the old section title of `doc/yugen-node.md` are updated everywhere.
- Acceptance criteria:
  - `git grep -niE 'withdraw[-_ ]?only'` hits only: the old-key constant, "called withdraw-only up to 6.25.0-beta6" notes, `doc/release-notes/`.
  - Unit test on the store: old key only gives the height and then writes the new key; both keys present, the new one wins; neither gives "no record"; the old key's bytes never change.
  - Functional: the renamed `sapling_no_deposit_heights.py` keeps every refusal it has. `-saplingwithdrawonlyheight=<h>` has no effect: `saplingNoDeposit` is absent and a deposit at `h` is accepted. (ycash6 has no check for unknown options.)
  - A copy of a stopped fast-testnet directory past 536,224 starts on this build without `-reindex`, has both keys afterwards, and starts again on 6.25.0-beta6. (TR-9 repeats it on the release build.) The full push tier is green.
  - `git diff -M --word-diff` shows no changed number, operator or control flow outside `txdb` and the record block of `init.cpp`.
- Reviews: consensus, two independent. The body cites the lead architect's exception to rule 7 of AGENTS.md and gives the four-part check as "no rule change". One reviewer checks only the word diff.
- Risks / traps: `src/rpc/blockchain.cpp` help and code must agree. The reason string is matched by kogany and yewd, so RN-5 and RN-6 must be ready.

### RN-4: ycash-dd: tools and text
- Repo / base branch / worktree and branch name: ycash-dd / `upgrade/pqready` / `wt/b7-rn-dd`, `rn/sapling-no-deposit`.
- Goal: the params tool knows the new key, so the cross-line comparison stays green.
- Depends on: CI-1. **Pair with RN-3.** / Can run beside: all RN.
- Owns files: `doc/pqready.md`, `qa/yellowback-vault-params.py`, `qa/test_yellowback_vault_params.py`, `src/txdb.cpp` (comment).
- Contract used or provided: the params key.
- Steps: 1. same tool change as RN-3 (the two copies stay equal). 2. Its audit reads ycash6's live branch: merge within the RN change set.
- Acceptance criteria: the tool's tests pass; the key is absent for this line (line-optional, as today, test at `qa/test_yellowback_vault_params.py:212-229`); comparison with the merged ycash6 is green.
- Reviews: one.
- Risks / traps: between the ycash6 and ycash-dd merges one audit run is red. Merge back to back.

### RN-5: kogany: the rename
- Repo / base branch / worktree and branch name: kogany / `upgrade/pqready` / `wt/b7-rn-kg`, `rn/sapling-no-deposit`.
- Goal: as RN-3.
- Depends on: RN-1b, CI-9, KG-1 (one line of `mempool.rs`), RN-3 merged (the PIN names its commit). / Can run beside: the writing of RN-3.
- Owns files: the kogany list in M.1.5.
- Contract used or provided: same RPC field and reason as ycashd.
- Steps: 1. Rename Rust items, config key, `getblockchaininfo` serde name (`crates/zakura-rpc/src/methods.rs:6223`), CI variable `SAPLING_WITHDRAW_ONLY_MIXED`. 2. `ycash_reject.rs:283` and the text match at `:697-702`: that table matches the error's **text**, so `error.rs:203` and the table change together.
  3. Keep the record file and its format (M.1.3). 4. Copy vectors, set `PIN` and `YCASH6_REV` to the RN-3 merge commit. 5. Regenerate `doc/kogany-rpc-openrpc.json` (`cargo xtask generate-rpc-artifacts`).
- Acceptance criteria: the same search criterion; a config with the old key is REJECTED as an unknown field; a `ycash-pq-coinbase-heights` file written by v1.9.0-ycash.beta6 past 536,224 is accepted unchanged, and the file written by beta7 is byte-identical to it; `rpc_reject_parity.py` and the renamed mixed script agree with ycashd; `audit vault-params` green.
- Reviews: consensus, two independent.
- Risks / traps: `Default`-less struct literals in tests (`sapling_withdraw_only: None`, 8 files) fail to compile if one is missed, which is harmless; a missed string in the reject table is not a compile error.

### RN-6: yew: yewd reads both names
- Repo / base branch / worktree and branch name: yew / `upgrade/pqready` / `wt/b7-rn-yew`, `rn/sapling-no-deposit`.
- Goal: rename, with the fallback read, refusal texts equal to ycashd's.
- Depends on: CI-1; the texts of RN-3; CL-8b. / Can run beside: all RN. Order against clients.md: after CL-8b (it edits `yewd/README.md` and the facade), before CL-18.
- Owns files: the yew list in M.1.5 (`withdraw_only.rs` becomes `no_deposit.rs`).
- Contract used or provided: reads `saplingNoDeposit`, else `saplingWithdrawOnly`.
- Steps: 1. `height_of` reads the new name, then the old, with a comment naming RN-9. 2. Messages as RN-3. 3. Tests: new only, old only, both (new wins), neither, `null`.
- Acceptance criteria: `yewd/qa/yewd_sapling_no_deposit.py` passes against a 6.25.0-beta6 node **and** a beta7 node; a deposit from the height on is REFUSED against both.
- Reviews: one independent, plus the coordinator.
- Risks / traps: the refusal text contains the reason name; against a 6.25 node yewd's own text says the new name while the node's says the old. Accept, and test only the prefix there.

### RN-7: ycash-infra: the faucet reads both names
- Repo / base branch / worktree and branch name: ycash-infra / `upgrade/pqready` / `wt/b7-rn-infra`, `rn/sapling-no-deposit`.
- Goal: faucet, page, metric names and README.
- Depends on: CI-1. / Can run beside: all RN.
- Owns files: `images/faucet/*` in M.1.5.
- Contract used or provided: as RN-6.
- Steps: 1. `faucet.py:571` reads both. 2. `/info` and `testnet.js` change together (one image). 3. Rename the metric, and search ycash-infra and the private operations repository for a dashboard or alert that uses it (none found on 2026-12-23).
- Acceptance criteria: `images/faucet/tests/test_faucet.py` covers old, new and missing field; page test shows the notice for both.
- Reviews: one.
- REJECTED: from the height on, a deposit payout is refused with the new field and with the old one.
- Risks / traps: this image must be live before the first beta7 node (TR-13).

### RN-8: yecwallet-dd and contract copies
- Repo / base branch / worktree and branch name: yecwallet-dd / `upgrade/pqready` / `wt/b7-rn-yw`, `rn/sapling-no-deposit`.
- Goal: `docs/yellowback.md:41` and the contract copy (`when` text, line 61) equal ycash6's.
- Depends on: RN-3. / Can run beside: RN-5.
- Owns files: the two files. If clients.md or TR-4 already regenerate the contract copy for `rpcversion` 15, fold this package into that pull request.
- Contract used or provided: contract copy.
- Steps: regenerate, edit one line.
- Acceptance criteria: `make spec-check` finds no difference on this text; the search finds only the old release notes.
- Reviews: one.
- Risks / traps: none.

### RN-9: Drop the readers' fallback (after beta7)
- Repo / base branch / worktree and branch name: yew, ycash-infra / the then-current line / `rn/drop-old-field`.
- Goal: remove the old field name once no 6.25.0-beta6 node is left. Not part of the beta7 release. The old **database** key stays.
- Depends on: TR-13 finished, and the peer minimum passed. / Can run beside: anything.
- Owns files: `yewd/wallet/src/no_deposit.rs`, `images/faucet/faucet.py` and their tests.
- Contract used or provided: none.
- Steps: delete the fallback and its tests.
- Acceptance criteria: the search finds only historical records and the old database key.
- Reviews: one.
- Risks / traps: too early removal silently re-enables deposits in the wallet's view.

## M.3 KG: kogany upstream fixes

### M.3.0 Relation to the upstream sync (ZS)

| Package | When | Why |
|---|---|---|
| KG-1 | **before ZS-3** | five small upstream commits on the network path Ycash uses. The merge still conflicts in the same 84 files with it (measured by ZS) |
| KG-2 | **before ZS-3, but only the signature-operation total** | it is our own code and the features need it. Two other refusals come in upstream's own form with ZS-4. Porting them first would cost two consensus reviews of code that is then replaced |
| KG-3 | **replaced by ZS-9** | its fix is one of ZS-9's picks |
| KG-4 | **before ZS-3**, after KG-1 | its tests exist to check the merge |

**Fallback** (zakura-sync.md Z.6.4): if the lead architect stops the sync, KG-2 is done whole and KG-3 is revived. Their text below is kept for that.

### M.3.1 What was checked, and what changes against the list

kogany's base is `b44ec121d`. Trial cherry-picks were made in a scratch clone with `git merge-tree` (measured, no code changed). Nine upstream commits were on the list: **seven need a port, two do not apply** (KG-4 guards those two). Two more were found while reading the range. The table with the commits, the evidence and the comparison with ycashd is in the security notes, SN-3 to SN-11 and SN-14.
ycashd needs no change for any of them.

**Read and not taken** (v1.9.3 to v1.11.0, all 68 commits by title, some by diff): the changes to the v2 network stack, which is forced off on Ycash (`zakura-network/src/config.rs:137-143`), and everything for version 7 transactions. One of these moves work for post-quantum inputs off the async threads: SS-10 checks that our own hashing does the same.

**`yugen-ref` re-pin and `-yugencheckrate` parity: OUT of beta7.** kogany links `e93f9775` (0.5.5, `crates/kogany-yugen/Cargo.toml:18`), ycash6 uses `4166114c` (0.6.0). kogany already runs the 0.6.0 vectors with its own rules (`testdata/yugen/PIN`), and no divergence was found on 2026-12-04 (from the list, not re-run). The re-pin changes a consensus dependency with no behaviour gain, and yewd's signer pins the same commit
(`yewd/signer/Cargo.toml:53`), so it is a change set of its own. `-yugencheckrate` protects a call that needs the RPC password (`access = Admin`, `kogany-rpc/src/yugen.rs:110`) and belongs to the bundling work that moved to a later release. Both go to the next Yugen release, not into ZS: neither comes from upstream Zakura.

### KG-1: Five network and endpoint picks (before ZS-3)
- Repo / base branch / worktree and branch name: kogany / `upgrade/pqready` / `wt/b7-kg1`, `kg/net-limits`.
- Goal: port the five upstream commits of SN-3 to SN-7, one commit each.
- Depends on: CI-1, CI-2. / Can run beside: RN-1a to RN-8, ZS-1, ZS-2, all features. **Before RN-5** (one line of `mempool.rs`), KG-4 and ZS-3.
- Owns files: `crates/zakura-network/src/{constants.rs,peer/connection.rs,peer/connection/tests/vectors.rs,peer/handshake.rs,peer/handshake/tests.rs}`, `crates/zakurad/Cargo.toml` (one tokio feature), `crates/zakurad/src/components/{inbound.rs,inbound/tests/fake_peer_set.rs,metrics/prometheus/endpoint.rs,metrics/prometheus/tests.rs,mempool/downloads.rs,mempool.rs}`, `crates/zakura-rpc/src/indexer/{server.rs,tests/vectors.rs}`.
- Contract used or provided: none.
- Steps: 1. Pick in the order SN-3, SN-4, SN-5, SN-6 (by hand), SN-7. 2. Port upstream's tests. 3. Credit the upstream commit in each message, neutrally worded; no attribution lines copied (rule 8).
- Acceptance criteria: the KG-1 list at the end of SN-3 to SN-8, each as a test, the REFUSED request included.
- Reviews: one independent plus the coordinator (no consensus file).
- Risks / traps: `Cargo.lock` must not move. The commit messages are public.

### KG-2: The signature-operation total before scripts (before ZS-3)
- Repo / base branch / worktree and branch name: kogany / `upgrade/pqready` / `wt/b7-kg2`, `kg/early-refusals`.
- Goal: a mempool transaction over 4,000 signature operations is refused before any script runs, as in ycash6 (SN-8).
- Depends on: CI-2. / Can run beside: KG-1, KG-4, ZS-1, ZS-2, RN-5 (which changes one other line of `transaction.rs`, `:588`; the call here is at `:651`. Whichever merges second rebases). **Before ZS-3**, and so before IN-7, which adds the hooks of the features at the same place.
- Owns files: `crates/zakura-consensus/src/transaction/check/ycash_standard.rs` and its tests, the call in `crates/zakura-consensus/src/transaction.rs`, new `transaction/tests/mempool_precheck.rs`.
- Contract used or provided: provides the place where the shared-signature and multisig packages add their own operation count (`mempool_standard_checks` and the total check).
- Steps: 1. Apply ycash6's rule and its reason name before scripts, also when standardness is off, with our own count (`pq_sig_op_count`, `ycash_standard.rs:233`; the checks at `:804-837`). 2. The check at storage (`mempool/storage.rs:416`) stays.
- Acceptance criteria: the KG-2 list of the security notes: one input over the limit is REJECTED, one at the limit is not; `rpc_reject_parity.py` and `mempool_ycash_parity.py` agree with ycashd as before.
- Reviews: consensus, two independent, four-part check: "refuses earlier what is already refused; no verdict changes".
- Risks / traps: reason order against ycashd when a transaction has two faults.
- **Only in the fallback** (no sync), as two more commits with the same reviews:
  - SN-9: after the Merkle check and `coinbase_is_first` (`block.rs:578-597`). Without the sync kogany passes `Arc<Block>`, not upstream's block handle: hand port. Return the state's `DuplicateTransparentSpend`, so the reason stays the one at `ycash_reject.rs:410`.
  - SN-10: move the state query for anchors and nullifiers from `transaction.rs:786-802` to after the fee and Yugen balance checks (`:683-688`). Keep v1 to v3 refused first (`version_has_a_verifier`). Yugen nullifiers are not covered by the moved query.
  - Their criteria (same reason as before, a chain of spends inside one block still accepted, a repeated input inside one transaction keeps its old reason) are otherwise ZS-4's.

### KG-3: Rollback keeps rows of zero-value coins (replaced by ZS-9; fallback only)
- Repo / base branch / worktree and branch name: kogany / `upgrade/pqready` / `wt/b7-kg3`, `kg/rollback-zero-value`.
- Goal: port the fix of SN-11. **Not scheduled.** ZS-9 does it on the synced tree with the same criterion.
- Depends on: CI-1. / Can run beside: everything except a Bonsai change to the pool index in the same file, which comes after.
- Owns files: `crates/zakura-state/src/service/finalized_state/zakura_db/rollback.rs`, `.../finalized_state/tests/rollback.rs` (after RN-5, one line there).
- Contract used or provided: none.
- Steps: delete a row only when the first output of the address lies above the target height; port the test for a zero-value coin.
- Acceptance criteria: after a rollback the rows equal those of a fresh sync to the target; the test fails on the old code.
- Reviews: one independent plus the coordinator.
- Risks / traps: rollback past Vault stays refused (kogany plan K-14).

### KG-4: Guard tests for the two fixes that are not needed (before ZS-3)
- Repo / base branch / worktree and branch name: kogany / `upgrade/pqready` / `wt/b7-kg4`, `kg/guard-tests`.
- Goal: tests that would fail if the sync brought in the two defects of SN-14, which kogany does not have.
- Depends on: CI-1, KG-1 (one shared test file). / Can run beside: all others.
- Owns files: `crates/zakura-network/src/address_book/tests/vectors.rs`, `crates/zakura-rpc/src/indexer/tests/vectors.rs`. ZS-8a writes the ledger row for both tests in `qa/UPSTREAM_DECISIONS.md`; no row in `docs/kogany.md`.
- Contract used or provided: none.
- Steps: 1. After a ban, `sanitized` and `cacheable` do not contain the address. 2. `BlockAndHash::decode` returns nothing for a block above 2,000,000 bytes.
- Acceptance criteria: both pass on today's code with no product change, and again on the merged tree. There `BlockAndHash::new` takes a `BlockHandle` and `decode` uses the bounded parser: ZS-7 adapts the call, never the assertion.
- Reviews: one.
- Risks / traps: none.

## M.4 CI: tooling, wave 0

No branch in ycash6 or kogany has a required status check in GitHub (rules API: only "no force push", "no deletion"). The merge rule is ours: green CI. So a red `osv-scanner` stops merges by policy.

### CI-1: `wcmatch` 13.0 in 16 repositories
- Repo / base branch / worktree and branch name: one pull request each in ycash-dd, ycash6 (#246, exists), librustzcash6, kogany, zakura-common-ycash, yew, yecwallet-dd, lightwalletd-dd, yolo, chain-viz, x402-ycash, ycash-infra (`upgrade/pqready`); yb-calibration, wyec, hawkeye (`upgrade/vault`); the workspace (`upgrade/pqready`) / `wt/b7-ci1-<repo>`, `ci/wcmatch-13`.
  The private operations repository, inzyght, kogany-site, ycash-team-site and ycash-pq-paperwallet have no `contrib/semgrep`.
- Goal: clear GHSA-5fhc-4v76-7q52 (affected up to 12.0.4, fixed in 13.0.0; medium).
- Depends on: none. / Can run beside: everything. **First of all.**
- Owns files: `contrib/semgrep/requirements.txt`, `contrib/semgrep/security-overrides.txt`.
- Contract used or provided: none.
- Steps: 1. `wcmatch==13.0` with the two hashes of #246 in the locked file and the override. 2. Also update what #246 leaves stale: the comment lines `security-overrides.txt:11` and `requirements.txt:11` (advisory and date; in yolo that text is on another line). 3. kogany first, it unblocks CI-2.
- Acceptance criteria: `git grep -h 'wcmatch==' | grep -v '==13.0'` prints nothing in each repository; `osv-scanner` and the semgrep job (a full scan) are green in each repository; the finding count of the semgrep job is unchanged.
- Reviews: one reviewer reads one diff and compares the other 15 with it.
- Risks / traps: semgrep declares `wcmatch~=8.3`; the override installs with `--no-deps`, so only the full scan proves it works (it passed on #246).

### CI-2: kogany: open pull requests and the lint filter
- Repo / base branch / worktree and branch name: kogany / `upgrade/pqready` / `wt/b7-ci2`; #90, #88, #86 exist; new branch `ci/lint-contract-paths`.
- Goal: a green tip, and no silent gap again.
- Depends on: CI-1 (kogany). / Can run beside: other CI.
- Owns files: `doc/kogany-rpc-openrpc.json` (#90), `.github/workflows/kogany-client-legs.yml` schedule block (#88), the nine workflow files of #86, `.github/workflows/lint.yml`.
- Contract used or provided: a green kogany base.
- Steps, in this order: 1. #90: its only failure is `osv-scanner`; update and merge. 2. #88: fails `rust checks` because of the stale file #90 fixes; update and merge. 3. #86 (artifact retention): its workflow files overlap #88; update, review, merge. 4. New pull request: add `doc/*-rpc-contract.json` and `doc/kogany-rpc-openrpc.json` to **both** path lists of `lint.yml` (`pull_request` and `push`).
- Acceptance criteria: the four merged and the tip green; a throwaway pull request that edits only the contract copy runs `rust checks` and FAILS until `cargo xtask generate-rpc-artifacts` is run; it is then closed.
- Reviews: one each (two reviews of #90 exist per the list).
- Risks / traps: `a3fae43dd` added a skip for `doc/`; the two new paths must win over it.

### CI-3: Workspace: the AGENTS.md commit
- Repo / base branch / worktree and branch name: workspace / `upgrade/pqready` / main tree has the edit uncommitted.
- Goal: commit the branch-line corrections and the schedule paragraph (it cites ycash6 #242, merged, and kogany #88).
- Depends on: CI-2 step 2. / Can run beside: other CI. Before RN-2 and RF-1, which edit the same file.
- Owns files: `AGENTS.md`. The coordinator commits it; no agent stages other untracked files of the main tree.
- Contract used or provided: none.
- Steps: check each changed sentence against `repos.yaml` and GitHub, commit, push.
- Acceptance criteria: `git diff` empty for the file; `workspace-check` green.
- Reviews: the coordinator.
- Risks / traps: other sessions commit in this tree.

### CI-4: ycash6: stale nightly targets
- Repo / base branch / worktree and branch name: ycash6 / `upgrade/pqready` / `wt/b7-ci4`, `ci/sidecar-fanout-pqready`.
- Goal: the sidecar nightly tests the live line.
- Depends on: CI-1. / Can run beside: all. RN-3 edits two other lines of this file afterwards.
- Owns files: `.github/workflows/yellowback-tests.yml`.
- Contract used or provided: none.
- Steps: 1. `sidecar-fanout` (`:362-374`): `vaults/kogany-compat` becomes `upgrade/pqready`, with the same "tip already green" test as `schedule-fanout`. 2. Comments at `:62-85`. 3. The pinned kogany and yew commits of the mixed tier move to `upgrade/pqready` tips. 4. After CI-5, drop `upgrade/vault` from `bin-refresh` (`:396`).
- Acceptance criteria: `git grep kogany-compat` finds only the push branch list and history notes; one manual `sidecar` run on the live line completes (report-only).
- Reviews: one.
- Risks / traps: this turns on a tier that has tested an old branch until now. Expect new red rows; it stays report-only.

### CI-5: kogany client legs on the live line
- Repo / base branch / worktree and branch name: kogany / `upgrade/pqready` / `wt/b7-ci5`, `ci/client-pins`.
- Goal: the legs test the clients that ship.
- Depends on: CI-2. / Can run beside: all.
- Owns files: `.github/workflows/kogany-client-legs.yml`.
- Contract used or provided: none.
- Steps: `LWD_REV` (`:95`) to `562c5bfc8`, `CHAINVIZ_REV` (`:182`) to `700951a6c`, `YOLO_REV` (`:273`) to `b99dd6707`, `YCASH6_BRANCH` (`:97,184`) to `upgrade/pqready`. Re-bump at the freeze (TR-12).
- Acceptance criteria: each pin is an ancestor of its live branch; one run on the live line is recorded with its result per leg.
- Reviews: one.
- Risks / traps: report-only legs hide failures: read the job, not the run.

### CI-6: Client repositories: stale branch names
- Repo / base branch / worktree and branch name: yew, chain-viz, x402-ycash, lightwalletd-dd, yolo (one small pull request each) / `upgrade/pqready` / `ci/live-line`.
- Goal: schedules and kogany legs no longer name retired branches.
- Depends on: CI-1. / Can run beside: all.
- Owns files: yew `.github/workflows/{devnet-nightly.yml:46-47,99-100; yewd-parity.yml:26-27,69-70}` (they dispatch `upgrade/yugen` nightly and `upgrade/vault` weekly); chain-viz `ci.yml:244,254,308,328`; x402-ycash `ci.yml:294,304,361,381`; lightwalletd-dd `yellowback-tests.yml:456,463`; yolo `ci.yml` pins; also ycash-dd `yellowback-tests.yml:80` (`SCHEDULE_REFS`, used by the audit's fetch: read its use at `:520-562` first).
- Contract used or provided: none.
- Steps: schedules run on `upgrade/pqready` only, with the "already green" test (the ruling of 2026-12-20). kogany legs run on `upgrade/pqready` pushes or stay dispatch-only: keep dispatch-only, to save runner time.
- Acceptance criteria: no `schedule` job dispatches `upgrade/yugen`, `upgrade/vault` or `vaults/kogany-compat`; one dispatched run per changed workflow.
- Reviews: one.
- Risks / traps: ycash-infra has image workflows that still run only from `upgrade/vault` (`value-pools`, `yugen-bundler`, `yugen-hostd`, `miner`, `prefix-frame`). beta7 needs `yugen-bundler-image.yml:25` and possibly `value-pools-image.yml:21`: TR-12 owns that change.

### CI-7: ycash-dd: `curve25519-dalek` 5.1.0 in the attest agent
- Repo / base branch / worktree and branch name: ycash-dd / `upgrade/pqready` / `wt/b7-ci7`, `deps/attest-dalek`.
- Goal: same lock as ycash6 (RUSTSEC-2026-0620).
- Depends on: CI-1. / Can run beside: all.
- Owns files: `contrib/yellowback/attest/{Cargo.lock,.cargo/audit.toml,deny.toml}`, `osv-scanner.toml:111-114`, `contrib/secops/deny-node.toml:18`.
- Contract used or provided: none.
- Steps: 1. Take ycash6's lock file: the two differ in two lines (measured). 2. Remove the acceptance in the attest files. 3. The root acceptance stays: this line's node has **3.0.2** (`Cargo.lock:398`), not 4.1.3 as the list says (4.1.3 is ycash6's).
- Acceptance criteria: the lock equals ycash6's byte for byte; `cargo audit` and `cargo deny` in the attest directory pass with no exception for this advisory; `osv-scanner` green.
- Reviews: one.
- Risks / traps: none.

### CI-8: ycash6: four small corrections
- Repo / base branch / worktree and branch name: ycash6 / `upgrade/pqready` / `wt/b7-ci8`, `fix/rpc-text`.
- Goal: right answers in four places; replaces #218.
- Depends on: CI-1. / Can run beside: all but RN-3 (merge before it). RN-1a leaves `doc/yugen-node.md` alone.
- Owns files: `src/consensus/upgrades.cpp` (one string), `src/rpc/{misc,net,yugen}.cpp`, `doc/{yugen-node,yugen-bundler-first}.md`, `src/gtest/test_yugen.cpp`, `src/net.{h,cpp}` (one helper).
- Contract used or provided: `scheme` of `yugen_getblockdata`; `protocolversion` = the advertised version.
- Steps:
  1. `upgrades.cpp:113`: drop "(devnet only)".
  2. `protocolversion` (`misc.cpp:98`, `net.cpp:546`): report the value of `net.cpp:464`, through one shared function. TR-1 later raises that value in the same function.
  3. `yugen.cpp:686`: `SCHEME2` (bit 9) is a **reserved** bit that every valid transfer has clear (`src/primitives/yugen.h:93`), so today every transfer is labelled `SLH-DSA-SHA2-128s`. Yugen accounts sign with Falcon-512. Return `"FN-DSA-512"`; correct `doc/yugen-node.md:946`. Confirm the name in the Yugen specification first.
  4. Port #218: `tx-overwinter-expired` maps to `anchor-window`. Close #218 (it targets `upgrade/yugen`).
- Acceptance criteria: on the fast testnet parameters `getnetworkinfo` and `getinfo` give the version sent in the `version` message, on mainnet 270200; the gtest of #218 passes; no text says devnet only.
- Reviews: `upgrades.cpp` is a consensus path but the change is display text: two reviewers, the four-part check says so.
- Risks / traps: a reader that parses the scheme label (Inzyght): search before merging.

### CI-9: kogany: the same corrections
- Repo / base branch / worktree and branch name: kogany / `upgrade/pqready` / `wt/b7-ci9`, `fix/rpc-text`.
- Goal: parity with CI-8, and the same peer score as ycash6 for the Sapling rule.
- Depends on: CI-2. / Can run beside: CI-8, RN-1b; before RN-5.
- Owns files: `crates/zakura-rpc/src/methods.rs` (`:2433,5063,5159-5163`), `crates/zakura-rpc/src/methods/types/ycash_yugen.rs:71`, `crates/kogany-rpc/src/yugen.rs:321-341,1659`, `crates/zakura-consensus/src/error.rs`, and the one line on the score in `crates/zakura-consensus/src/transaction/check/sapling_withdraw_only_tests.rs:199-202`.
- Contract used or provided: as CI-8.
- Steps: 1. `protocolversion` from `zakura_network::ycash::advertised_version(network)` (exists, `ycash.rs:58`). 2. The scheme label (the list named only ycash6; kogany has the same code). 3. `tx-overwinter-expired` to `anchor-window`: kogany has only `tx-expiring-soon` there, so #218 needs this twin. 4. `getstandardfee` returns Zakura's 400 (`methods.rs:5159-5163`) while our relay rule counts 500 (`unmined/ycash_relay.rs:47`): on a `ycash` build return 500.
  5. **Mempool score of the Sapling rule: 10 becomes 0.** `mempool_misbehavior_score` (`error.rs:777-779`) follows an older ycashd. Since then ycash6 scores 0 (`src/main.cpp:1319-1320`): the height has no branch ID, so an honest peer one block behind relays such a transaction. The block score stays 100. Correct the comment and the pinned test. The error keeps its old name here; RN-5 renames it.
- Acceptance criteria: `rpc_ycash_parity.py` compares the first three with ycashd and agrees. `getstandardfee` (ycashd has no such call) is 500 with the feature `ycash` and 400 without. Such a transaction from a peer is REFUSED and leaves the peer's score at 0; a block that holds one still scores 100.
- Reviews: one independent plus the coordinator; for step 5 two (a consensus-path file).
- Risks / traps: none.

### CI-10: ycash-dd: `protocolversion`
- Repo / base branch / worktree and branch name: ycash-dd / `upgrade/pqready` / `wt/b7-ci10`, `fix/protocolversion`.
- Goal: step 2 of CI-8 on this line (`src/rpc/misc.cpp:92`, `src/rpc/net.cpp:499`, value at `src/net.cpp:464`).
- Depends on: CI-1. / Can run beside: all.
- Owns files: `src/rpc/{misc,net}.cpp`, `src/net.{h,cpp}`.
- Contract used or provided: as CI-8.
- Steps: as CI-8 step 2.
- Acceptance criteria: as CI-8.
- Reviews: one.
- Risks / traps: none.

The false text in `yewd/README.md` (ycashd refuses a post-quantum source in `z_shieldcoinbase`; `:398`, `:401-402`, `:470`) is corrected by CL-8b step 3 in clients.md. No package here.

## M.5 RF: a current Zakura reference until the sync

Facts (measured 2026-12-23): `ref/zakura` is `b44ec121d`, also `kogany-legacy` and the merge base with upstream. v1.10.2 (GitHub "Latest", NU8 at 3,685,000 on Zcash mainnet) is 628 commits ahead, v1.11.0 (pre-release) 676. The shared-authorization code (#3058, #3059) first appears in v1.10.3, a pre-release.
Trial merges into kogany give 127, 129 and 135 conflicted files for v1.9.3, v1.10.2 and v1.11.0: input for ZS, which owns the target and the re-pin.

| Option | Verdict |
|---|---|
| (a) move the pin alone | No. `kogany-legacy` must equal the pin (`scripts/bootstrap.sh:108`), `make diff` would show upstream's commits reversed, and the citations of mapping.md §24 were read at `b44ec121d`. The pin moves with the sync, as on 2026-11-02 |
| (b) a second checkout `ref/zakura-nu8` | Works, but it changes `repos.yaml`, `AGENTS.md` (layout, counts), `docs/mapping.md` and the code-workspace file, and ZS would undo all of it |
| **(c) the upstream tags inside the existing clone** | **Chosen.** A fresh `make bootstrap` is a full clone and already has them; an older one needs one fetch. `git -C ref/zakura grep <text> v1.10.2` and `show v1.10.2:<path>` then read any release. Pin, working tree, `make diff` and the pin check stay the same |

This replaces the earlier choice of (b), which assumed the sync would come after beta7. If ZS is dropped or moves past beta7, use (b).

### RF-1: Upstream tags readable in `ref/zakura`
- Repo / base branch / worktree and branch name: workspace / `upgrade/pqready` / `wt/b7-rf1`, `rf/zakura-tags`
- Goal: citations `zakura@<tag>:path:line` can be checked in the workspace, before and after ZS-11 re-pins the reference.
- Depends on: CI-3. / Can run beside: all but RN-2 in `AGENTS.md` (merge RF-1 first).
- Owns files: `AGENTS.md` (one sentence in rule 1: fetching upstream tags into `ref/zakura` is allowed, a checkout is not), `docs/mapping.md` (one sentence at the head of §24 on the citation form). No change to `repos.yaml`, `Makefile`, scripts or CI.
- Contract used or provided: the citation form `zakura@v1.10.2:path:line`; `zakura@v1.11.0:` for shared authorization.
- Steps: 1. `git -C ref/zakura fetch --no-tags origin tag v1.10.2 tag v1.11.0` on each machine that lacks them. 2. The two sentences. 3. Check the beta7 sections' citations against the tags. 4. After ZS-11 the pin is `v1.8.9`, which has no NU8, no Bonsai and no shared authorization. So the tags and both sentences **stay**; only the words "until the sync" go.
- Acceptance criteria: `git -C ref/zakura rev-parse v1.10.2^{commit}` gives `7df154ade45d...`; HEAD is still `b44ec121d`; `make status` passes; `make diff` for kogany is unchanged.
- Reviews: one.
- Risks / traps: a plain `grep` in the directory still searches the old pin. Name the tag in every search.

## M.6 Open decisions

None. The sync question is ruled (ZS). For ZS: the guards of the 2026-12-11 study belong before its merge (script flag bit 10, the two `OP_CHECKPQSIG` bytes, Sprout, fee constant 150 against 160, legacy network stack, state format 30 against 35).

## M.7 Not verified
- That kogany and the 0.6.0 Yugen vectors still agree (the list's finding of 2026-12-04; not re-run).
- Yugen's scheme name for the label (CI-8 step 3): the specification repository was not read.
- The semgrep finding count after CI-1 in the 15 repositories other than ycash6.
