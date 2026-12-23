# beta7: test and release (TR)

Package IDs used: SS (shared-signatures.md), MS (falcon-multisig.md), BZ (bonsai.md), IN (00-integration.md, the foundation), CL (clients.md), RN, KG, CI, RF (maintenance.md), ZS (zakura-sync.md).
Code read 2026-12-23 at ycash6 `70063b524`, ycash-dd `4f25f8fb5`, kogany `a3fae43dd`, workspace `6238c6768`. Nothing was built or run.
**Line** means one of the three node programs: ycash6, ycash-dd, kogany. **beta6** is ycashd 6.25.0-beta6 and koganyd v1.9.0-ycash.beta6.

## T.0 Facts that shape this plan

1. **A replay "to the tip on every line" is not possible on ycash-dd.** It has no Yugen, and Yugen is active on the fast testnet from 513,488. ycash-dd can follow the chain only to **513,487**. Its replay covers 510,400 to 513,487 (3,088 blocks).
   Everything later on that line rests on the shared vectors and the mixed regtest runs. The ruling's text ("a full replay on every line") should be read this way.
2. **kogany has no `gettxoutsetinfo`** (search of the tree: no hit), so its coin set cannot be compared by one hash. T.1.5 says what is compared.
3. **Script checks run in a replay from 510,248 on.** The highest fast-testnet checkpoint is 510,247 (ycash6 `src/chainparams.cpp:611`) and `-ibdskiptxverification` is off by default (`src/main.h:164`). Nothing skips the range that matters.
4. **The fast testnet applies the standardness rules** (`fRequireStandard = true`, ycash6 `src/chainparams.cpp:597`, inherited by the fast profile). This closes SS §8 item 1: a beta6 node refuses a relayed shared spend with score 0, and splits only at the first **block** that holds one.
5. No single section tests the three features **in one transaction**. TR-5a and TR-5b do.
6. "SN-n" is an item of the security notes, a private file that is not published before the fixes ship.

## T.1 Contract

### T.1.1 Version numbers
| Item | Value | Reason |
|---|---|---|
| ycashd | **6.25.0-beta7** (client version build 6) | 6.25.x is the PQREADY line; the release workflow accepts only 6.25 there (`yellowback-release.yml:154`), and so does ycash-dd's guard (`qa/yellowback-release-heights.sh:77`). 6.26 would need three tool changes and gives nothing |
| koganyd | **v1.9.0-ycash.beta7** | same crate version line; the tag form is checked by the workflow |
| ycash-dd pairing tag | `vault-params/v6.25.0-beta7` | first of the tags |
| YecWallet | v6.25.0-beta7 | bundles the ycashd above |
| `rpcversion` | **15** on all lines, bumped once by IN-1, IN-3, IN-6 | also `YUGEN_RPC_VERSION` (ycash6 `src/rpc/yugen.cpp:42`; kogany `crates/kogany-rpc/src/yugen.rs`), which the train check compares |

No feature package edits `YELLOWBACK_RPC_VERSION`, `YUGEN_RPC_VERSION` or `YED_RPC_VERSION`. The foundation packages write the comment text for all features.

### T.1.2 First-use height (`H_U`) and peer minimum
Consensus for all three features applies from 510,400, as ruled. Two things wait for one later height, `H_U`:

- **the peer minimum**: from `H_U` a fast-testnet node disconnects peers below protocol version **270400**;
- **relay, templates and wallets**: below `H_U` a beta7 node does not accept a spend of a new form into its mempool, so does not mine it, and tells wallets not to make one. **A block that holds one is always accepted.** This is policy, never consensus.

| Name | ycash6 and ycash-dd | kogany | Fast testnet | Elsewhere |
|---|---|---|---|---|
| version constant | `PQ_FEATURES_PROTOCOL_VERSION = 270400` (`src/version.h`) | `PQ_FEATURES_PROTOCOL_VERSION_FAST` | advertised at once | not advertised |
| parameter | `nPQFeaturesProtocolVersion` | with the height, as `pq_coinbase_peer_min_version` today | 270400 | 0 |
| height `H_U` | `nPQFeaturesUseHeight` | `PQ_FEATURES_USE_HEIGHT_FAST` | `H_U`, set at the cut | 0 = from PQREADY |
| helper | `bool IsPQFeatureUsable(params, feature, nextHeight)` = the feature is active by consensus and `nextHeight >= nPQFeaturesUseHeight` | `is_pq_feature_usable` | | |
| regtest | `-pqfeaturesuseheight=<h>`, `-pqfeaturesprotocolversion=<v>` | config `pq_features_use_height`, `pq_features_protocol_version` | | also gives the missing test of the 270300 step |
| params-tool keys | `pq_features_protocol_version`, `pq_features_use_height` | same | compared on three lines | |

- `MinPeerProtoVersionAt` (ycash6 `src/main.cpp:8724-8731`, ycash-dd `:6450-6457`) takes the larger of the existing value and this one. `PushVersion` (`src/net.cpp:464` on both) advertises the largest. kogany: `crates/zakura-network/src/ycash.rs:58-75`. Serialization stays at 270200.
- One parameter for all three features. The earlier names `nPQSharedRelayHeight`, `IsPQSharedUsable` and `PQ_BONSAI_PROTOCOL_VERSION` are withdrawn. The feature packages call the helper and add no parameter. The full contract is 00-integration.md §2.
- Mempool refusal, score 0: `pq-shared-signature-not-yet`, `pq-multisig-not-yet`, `pq-bonsai-not-yet`. **Outputs** to the new forms are non-standard below `H_U` too (`scriptpubkey`), and wallets do not make them: one rule for both, and nobody parks a coin that cannot move. In a block both are always accepted. A coinbase or bundle payee at a scheme-3 address below `H_U` is refused by template builders and relay: beta6 rejects such a block from step 2 on, and the chain is past step 2.

Options for `H_U`: raise the peer minimum at once (the first upgraded host would cut itself off from the hosts not yet upgraded, on a network of few nodes); enforce only by telling people (anyone could split the network early); one later height. **Choice: one later height.**
Limit: a miner with its own software can still put a new spend in a block before `H_U`. Such a block is valid. So our own nodes are updated before anything is published, and the pool and the node that gives it templates come last (T.4.2).

### T.1.3 RPC: one object for all three features
`getblockchaininfo.pqfeatures`, all lines, present where PQREADY has a height. The contract is 00-integration.md §2.5:
```json
"pqfeatures": {
  "peerminimum": 0,
  "sharedsignatures": {"height": 510400, "useheight": 510400, "nextblock": true},
  "multisig":         {"height": 510400, "useheight": 510400, "nextblock": true, "maxk": 5, "maxn": 16},
  "bonsai":           {"height": 510400, "useheight": 510400, "nextblock": true}
}
```
`height` is the consensus height, `useheight` the first-use height of that feature (here `H_U` is unset). **`nextblock` is "a wallet may use it in the next block"**: `IsPQFeatureUsable(tip + 1)`. A feature with no height on the network, or not built on the line, has no entry (Bonsai on mainnet, the slow testnet and ycash-dd). Wallets decide by `nextblock` only. The object is absent on beta6: treat as "not available".

### T.1.4 Vector files: the oracle on every line
Rule: a verdict in a vector file decides. If a line disagrees, the line is wrong until the specification says otherwise.

| File | Made by | ycash6 (master, except the static multisig file) | ycash-dd | kogany | yew, others |
|---|---|---|---|---|---|
| `pq_shared_vectors.json` | SS-0 | `src/test/data/` | copy, manifest row | copy, PIN row | CL-7 |
| `pq_multisig_static.json` (master in the workspace, `scripts/data/`), `pq_multisig_spends.json` | MS-1, MS-2 | same | same | same, and the common fork | CL-7 |
| `pq_bonsai_vectors.json` | BZ-1 | same | the whole file. It runs each row without the Bonsai flag, and must refuse every row that needs it | same | CL-7 |
| `pq_bonsai_kat.json` | BZ-1 | same | none | same | CL-7 |
| `sapling_no_deposit_vectors{,_2}.json` | RN | same | none | same | none |
| `pq_combined_vectors.json` | **TR-5a** | same | same | same | CL-7 |

Every copy is byte-identical: `qa/yellowback-cross-line.manifest` for ycash-dd, `testdata/yellowback/PIN` (sha256) for kogany. The names here and in 00-integration.md §2.7 are the only ones.

### T.1.5 What a replay compares
At heights 510,399, 513,487, 527,007, 535,071, 536,223 and the chosen final height `H_R` (below the tip, more than 100 blocks deep):

| Value | ycash6 beta6 against beta7 | ycash-dd beta6 tag against beta7 (first two heights only) | kogany beta7 against ycash6 beta7 |
|---|---|---|---|
| block hash at **every** height | equal | equal | equal |
| `gettxoutsetinfo`: `txouts`, `total_amount`, `hash_serialized` | equal | equal | not offered by kogany; instead ZS-10a's state digest, koganyd beta6 against beta7, equal except the rows its tool names |
| `vault_getinfo.statehash`; `yed_getstatehash` where served | equal | equal | equal |
| `valuePools`, `transparentPools` | equal, apart from the new ids, which are zero | equal | equal |
| Yugen state (`yugen_getinfo` roots and pool) | equal | none | equal |
| `getaddressutxos` for a fixed list of 200 addresses | equal | equal | equal |

`hash_serialized` is compared only between builds of the same line.

## T.2 Order

| Wave | Packages |
|---|---|
| after the rename | the foundation (IN-1, IN-3 and IN-6 were TR-1 to TR-3), TR-4, TR-5a, TR-8a |
| after the last consensus merge | TR-5b, TR-7, TR-8b |
| after the last feature merge, ZS-9 to ZS-11 included | TR-6, TR-9, TR-10, TR-11, CL-24 |
| freeze | TR-12, with the final replay on the release-candidate binaries |
| release | TR-13 |

This section and SS-12, SS-13, MS-10, CL-24 overlap. **Split:** SS-12, MS-10 and BZ-6 prove one feature each. TR proves them together, and runs the scan, the replay and the rollout **once** for all. SS-13 and MS-10 steps 1 and 2 are therefore done by TR-8b and TR-13; their criteria are carried over below.

## T.3 Packages

### Former TR-1, TR-2 and TR-3, moved to the foundation
TR-1 is **IN-1** (ycash6), TR-2 is **IN-3** (ycash-dd), TR-3 is **IN-6** (kogany), all in 00-integration.md §7. They own the version numbers, the first-use height, the peer minimum, the RPC object and the parameter tools.
Goals, steps, the DISCONNECTED and REFUSED criteria and the traps of the first draft were carried over. No package here owns those files.

### TR-4: Workspace: spec and train tools for version 15
- Repo / base branch / worktree and branch name: workspace / `upgrade/pqready` / `wt/b7-tr4`, `b7/tools`
- Goal: `make spec-check` and the train check know the release.
- Depends on: RN-2. / Can run beside: the foundation packages.
- Owns files: `scripts/extract_spec.py`, `scripts/extract-spec.sh`, `scripts/release-train.py`, `scripts/test_release_train.py`, `releases/README.md`, new skeleton `releases/v6.25.0-beta7.yaml`.
- Contract used or provided: new `testnet:` keys, required from 6.25.0-beta7: `fast-pq-use-height`, `fast-peer-minimum`. An optional key `yugen-bundler.image` with a digest (the ruling of 2026-12-15 that the train names the bundler image).
- Steps: 1. A title of 15 is read as the line its constant reports, as the bridge does for 14. 2. Accept `rpcversion` 15. 3. `check --online` reads the two heights from the nodes' params tools at the pinned commits, and the first-use height from yew's height table (`core/src/params.rs`), and compares: the online check does not compare any height today (`releases/README.md`). 4. Skeleton train.
- Acceptance criteria: tool tests pass; a train whose use height differs from the compiled one is REFUSED; one without the keys is REFUSED; `releases/v6.25.0-beta6.yaml` still passes.
- Reviews: one.
- Risks / traps: contract copies in clients move only with their own pull requests (CL-5, CL-22).

### TR-5a: Combined vectors: the file
- Repo / base branch / worktree and branch name: ycash6 / `upgrade/pqready` / `wt/b7-tr5a`, `b7/combined-vectors`
- Goal: one file where the three features meet, made by the Python models, not by a node.
- Depends on: SS-0, MS-1, BZ-1. / Can run beside: the node packages.
- Owns files: `qa/rpc-tests/test_framework/gen_pq_combined_vectors.py` (new), `src/test/data/pq_combined_vectors.json` (new).
- Contract used or provided: the `cases` format of `pq_shared_vectors.json`, plus `features` and `reasonClass`.
- Steps: generate with SS-0's model, MS-1's `evaluate` and `sign`, and BZ-1's vectors. Cases, which cover rows X-1 to X-9 and X-16 of 00-integration.md §3:
  - valid: a Falcon group, a multisig input and a P2PKH input together; two groups of different schemes; a group of Bonsai coins; a group beside a vault input; each with a Sapling output below the no-deposit height, and with a Sapling spend after it.
  - invalid: an empty scriptSig on a **multisig** coin; `0x11` as a multisig signature byte; a member of scheme 3 behind a leader of scheme 2; a Bonsai group with the Bonsai flag off; a multisig signature reused as a leader; the same input in two roles.
- Acceptance criteria: the file regenerates byte for byte; the models give the recorded verdict per input and in total; a single flipped byte in any valid case is REJECTED by the models.
- Reviews: two (it is the oracle), one of them not an author of the models.
- Risks / traps: a model and a node written by the same agent can share an error: the models' author does not write the node code.

### TR-5b: Combined vectors: every line runs them
- Repo / base branch / worktree and branch name: ycash-dd (with a pin twin on ycash6), ycash6, kogany / `upgrade/pqready` / `wt/b7-tr5b`, `b7/combined-runners`
- Goal: three nodes, one verdict.
- Depends on: TR-5a, SS-1, SS-6, SS-10, MS-2, MS-7a, MS-9, BZ-3, BZ-5. / Can run beside: SS-12, MS-10, BZ-6.
- Owns files: `src/test/pq_combined_tests.cpp` (stub, both C++ lines), ycash-dd `src/test/data/pq_combined_vectors.json` (copy) and the manifest row; kogany `crates/zakura-script/src/pq_combined_tests.rs` (new), `testdata/yellowback/pq_combined_vectors.json` (its hash in the row IN-7a made).
- Contract used or provided: TR-5a's file.
- Steps: one runner per line; roles, verdict per input, total, error by name.
- Acceptance criteria: every line gives the recorded verdict per input and in total (ycash-dd has no Bonsai: it refuses each row that needs it); a single flipped byte in any valid case is REJECTED on every line.
- Reviews: one.
- Risks / traps: if a line disagrees, the line is wrong until the specification says otherwise. Do not edit the file to make a line pass.

### TR-6: Mixed-network functional tests
- Repo / base branch / worktree and branch name: ycash6 / `upgrade/pqready` / `wt/b7-tr6`, `b7/mixed`
- Goal: ycashd and koganyd, then all three lines, on one chain that uses everything at once.
- Depends on: SS-12, MS-10, BZ-6. / Can run beside: TR-7, TR-9.
- Owns files: `qa/rpc-tests/pq_beta7_mixed.py`, `qa/rpc-tests/pq_beta7_split.py` (stubs from IN-2a), `qa/kogany-mixed-shards.txt` (rows).
- Contract used or provided: `KOGANY_BIN` harness (`qa/rpc-tests/pqready_mixed.py` as the model).
- Steps:
  1. Regtest, all features from PQREADY, use height later. Each node builds blocks (kogany by its own template) with a random mix from the vectors' builders. Compare the tip, `vault_getinfo.statehash` and pools at each block.
  2. Below PQREADY: each form is REFUSED by both with the same text, as a transaction and in a hand-made block. Between PQREADY and `H_U`: refused for relay by all, accepted in a block by all.
  3. Reorganisation from above PQREADY to below it, and across `H_U`. The mempools agree afterwards. **A block made at `H_U - 1` after the reorganisation holds none of the three forms, on each line**, although the mempool still holds them; the block at `H_U` does.
  4. **The missed node** (`pq_beta7_split.py`): a real 6.25.0-beta6 ycashd and a v1.9.0-ycash.beta6 koganyd beside beta7 nodes. Record: at `H_U` they are cut; the first new block is rejected; they stop at its parent. Then install beta7 on the same directories and bring them back.
     **And before `H_U`:** a hand-made block with each new form, and one with a coinbase to `rqb…` after step 2, while part of the network is still beta6: (a) with most work on the beta6 side, (b) with most work on the beta7 side. In (a) all nodes end on one chain without help. In (b) the beta6 nodes stop at the parent, and the recovery command brings them back after the update.
  5. The full mixed shard run with the pinned kogany.
- Acceptance criteria: zero disagreements over at least 500 blocks per seed for 5 seeds; step 4 writes the exact recovery command that worked, for each node, the ban list included (a beta6 ycashd may have banned the beta7 peers that sent it the block, and it keeps bans in `banlist.dat`). (ycashd stores the failed state of a block, `BLOCK_FAILED_VALID`, `src/chain.h:190`, so a new binary alone is not enough: expected `reconsiderblock <hash>`, to be proved. For koganyd: UNVERIFIED, the test decides.)
- Reviews: one independent.
- Risks / traps: regtest turns standardness off; run the policy cases with `-acceptnonstdtxn=0` and kogany's equivalent.

### TR-7: Fuzzing the new consensus paths
- Repo / base branch / worktree and branch name: ycash6 and ycash-dd, then kogany / `upgrade/pqready` / `wt/b7-tr7`, `b7/fuzz`
- Goal: a whole-transaction target, since the shared rule is about a transaction, not a script.
- Depends on: TR-5b, MS-5. / Can run beside: TR-6.
- Owns files: `src/fuzzing/PQTransaction/` (new), `src/test/pq_tx_fuzz_harness.h` (new), `src/test/gen_pq_tx_corpus.py` (new); kogany `qa/fuzz/vault/verdicts/{PQTransaction,PQMultisig}.tsv` and one row in `src/lib.rs`.
- Contract used or provided: existing targets are extended by their owners: `PQScript` (SS-1), `PQBonsai` (BZ-3), `PQMultisig` and `PQMultisigContainer` (MS-2, MS-5).
- Steps:
  1. The input describes up to 8 coins, scriptSigs and flags. Properties: the verdict equals an independent small model; the verdict is the same with one and four check threads, with a warm and an empty signature cache, and with input checks in any order; the number of signature checks is at most the policy count divided by 20; a transaction with no empty post-quantum scriptSig, no `0xc3` and no scheme 3 has the same verdict as the beta6 code path.
  2. Seed from every vector file.
  3. Record ycash6's verdicts for the corpus and replay them in kogany, as `qa/fuzz/vault` does today.
  4. Add the target to the weekly tier.
- Acceptance criteria: 100 million executions of the target on ycash6, with no finding; the whole corpus gives equal verdicts on three lines; two planted defects (accept `0x11` from a non-leader; skip the policy hash) are found.
- Reviews: one independent.
- Risks / traps: random signatures never verify. The target needs a signing step or a stub verifier for depth, and both are run.

### TR-8a: Scan and compare tools
- Repo / base branch / worktree and branch name: workspace / `upgrade/pqready` / `wt/b7-tr8`, `b7/replay-tools`
- Goal: the two scripts of the replay, tried on beta6 against beta6.
- Depends on: CI-1. / Can run beside: all.
- Owns files: `scripts/scan_pq_forms.py` (new; includes the scan MS-10 needs), `scripts/replay_compare.py` (new).
- Contract used or provided: T.1.5.
- Steps:
  1. **Scan** through RPC, block by block. It asks one ycash6 node with a transaction index for `getblock <hash> 2`. A P2SH redeem script is read from the last push of the spending input. List with height, transaction and index: outputs `20 <32> 53 c2` (scheme 3); vault or intent scripts with an `OP_3` owner; coinbase price tags that name scheme 3; outputs `20 <32> 52 c3`; every script or P2SH redeem script with opcode `0xc3`;
     **spends** of a post-quantum coin with an empty scriptSig; signatures ending in `0x11`.
  2. **Compare** the values of T.1.5 from two nodes and write the table.
  3. First run of the scan: fast testnet from 510,400 to the tip; for the record also the slow testnet and mainnet.
- Acceptance criteria: beta6 against beta6 gives "equal" in every row; a planted difference is found; the scan finds each form in a regtest chain that holds all of them, and prints the tip height and hash. A node without the needed index is REFUSED with a clear text.
- Reviews: one.
- Risks / traps: a scan reads the chain, not the build. It says nothing about whether new code is right.

### TR-8b: Replay
- Repo / base branch / worktree and branch name: workspace / `upgrade/pqready` / `wt/b7-tr8b`, `b7/replay`
- Goal: evidence that switching the rules on at 510,400 changes nothing in the past. **Release gate.** The final run, on the release-candidate binaries, is step 6 of TR-12.
- Depends on: TR-8a, ZS-10a, TR-5b, SS-2, SS-7, SS-11, MS-3, MS-7b, MS-9, BZ-3, BZ-5, IN-11, IN-12, IN-13. / Can run beside: all.
- Owns files: a record under `docs/plans/beta7/`.
- Contract used or provided: T.1.5. For koganyd ZS-10a's digest tool: it hashes every column family, so beta6 and beta7 of kogany **can** be compared although `gettxoutsetinfo` is missing.
- Steps:
  1. **Scan** again up to the tip. **Expected:** zero spends of the new forms. Outputs may exist: anyone may create any script. Each found output is checked by hand: does beta7 read it differently from beta6 (vault state, pools, address index, coinbase rule from step 1)? bonsai.md §5 is the checklist.
  2. **Replay** with beta6 and beta7 from the same block files, in separate directories, `-reindex`, script checks on, `-stopatheight` at each height of T.1.5 (kogany: `state.debug_stop_at_height`, a fresh sync with a release build, features `ycash yugen`).
  3. **ycash-dd:** the baseline is the build of tag `vault-params/v6.25.0-beta6`. Both builds take their blocks over P2P from a **private** ycash6 node and run with `-stopatheight=513487`. It must be private, because from `H_U` a public beta7 node drops the older ycash-dd build.
  4. Compare by script; write the table.
- Acceptance criteria: scan output with tip height and hash; zero spends; a written verdict per found output; every "equal" of T.1.5 holds; a deliberately broken build (opcode `0xc3` accepted without checks) **passes the replay and is caught by the vectors** (TR-5b): both results are recorded, which shows what the replay does not prove.
- Reviews: one independent rerun of the compare script on the recorded data.
- Risks / traps: `-reindex-chainstate` does not run the contextual checks (plan of PQREADY, RC-12): use `-reindex`. A replay passes trivially for rules that no old block uses: it proves "nothing broke", not "the new rule is right". The scan of release day can find new outputs: re-check, do not assume.

### TR-9: Data directory upgrade and downgrade
- Repo / base branch / worktree and branch name: ycash6 and kogany (scripts in the workspace) / `upgrade/pqready` / `wt/b7-tr9`, `b7/datadir`
- Goal: a beta6 node becomes beta7 without `-reindex`, and can go back before first use.
- Depends on: RN-3, RN-5, IN-11, IN-12, IN-13, BZ-4, BZ-5, MS-6b, MS-9, ZS-9, ZS-10c. / Can run beside: TR-6.
- Owns files: `scripts/datadir-updown.sh` (new, workspace), a record.
- Contract used or provided: maintenance.md M.1.2 and M.1.3; ZS-10c's G-11 run, which this package repeats on the release build.
- Steps: 1. Copy a stopped fast-testnet directory past 536,224: ycashd plain, ycashd with the address index, koganyd plain, koganyd used as the insight node. Never the live directory. 2. Start beta7, sync 50 blocks, stop, start again. 3. Start beta6 on the same directory, sync 50 blocks, stop. 4. Start beta7 again. 5. Repeat with a wallet that holds a Bonsai key and a multisig record. 6. A directory created by beta7.
  7. **A regtest directory made by the beta6 binaries that holds unspent outputs of both new forms** (`20 <32> 53 c2`, `20 <32> 52 c3`): update in place, spend them, restart; then the way beta7, beta6 (which mines one more such output), beta7, spend. ycashd with the address index, koganyd plain, and koganyd as the insight node.
- Acceptance criteria: steps 2 to 4 need no `-reindex` and end on the network's tip on both nodes; the old database key is unchanged and the new one present; kogany's state format version is the same or a minor step beta6 opens (today 30.8, `crates/zakura-state/src/constants.rs:103-125`); step 5: beta6 **opens** the wallet, shows the rest of the balance unchanged, and keeps the new records, so that beta7 finds them again; step 6: beta6 REFUSES past 536,224 (expected, for the release notes); step 7: no node stops, none needs `-reindex`, and balances, history and pools equal those of a node synced from genesis (security note SN-1).
- Reviews: one.
- Risks / traps: step 7 needs the real beta6 binaries. A directory made by a beta7 build with a switch off is not the same thing.

### TR-10: Measurements
- Repo / base branch / worktree and branch name: ycash6 / `upgrade/pqready` / `wt/b7-tr10`, `b7/bench`
- Goal: one table, measured, before and after.
- Depends on: SS-12, MS-10, BZ-6 (they supply their rows). / Can run beside: TR-6.
- Owns files: `src/bench/pq_forms.cpp` (stub from IN-2a), the heading "Measurements" in `doc/pqready.md`.
- Contract used or provided: rows for the release notes and CL-24.
- Steps: one named machine, release builds of beta6 and beta7. For 1, 10 and 50 coins of one address and each scheme: size, fee, signing time, verification time, on ycash6 and kogany. Multisig 2-of-3, 3-of-5, 5-of-16. Worst valid 2 MB block for each form: connect time. Mempool admission time for the largest standard transaction.
- Acceptance criteria: sizes equal the computed tables exactly (SS §1: 10 SLH-DSA coins 79,883 to 8,423 bytes; MS §3.4); no worst-case block of a new form takes longer than the worst block that beta6 already accepts, measured in the same run; kogany's verification time per input at most twice ycash6's in the same run. If one of these fails, the lead decides, and the release notes say it.
- Reviews: one.
- Risks / traps: run other heavy jobs at another time; state machine, compiler and flags.

### TR-11: Clients, pool and devnet legs
- Repo / base branch / worktree and branch name: ycash6 devnet and workspace `qualify/` / `upgrade/pqready` / `wt/b7-tr11`, `b7/ecosystem`
- Goal: the programs around the node work with it, old and new.
- Depends on: CL-24, CL-22, CL-23a to CL-23f. / Can run beside: TR-9.
- Owns files: `contrib/yellowback/devnet/upgrade-walk` (one step, and the known flake of its cancel step on ycash-dd: a member of the set that did not sign at the reference height must be there), `qualify/rc-qualify.sh`, `qualify/rc-crossline.py` (feature mix on node 0).
- Contract used or provided: T.1.3.
- Steps:
  1. Matrix: {beta6 clients, beta7 clients} against {beta6 node, beta7 node} for YEW (web, app core), yewd, YecWallet, lightwalletd, yolo, chain-viz, x402-ycash, faucet, explorer.
  2. **Pool:** yolo pays a miner at Falcon, SLH-DSA and Bonsai addresses against both node lines after step 2 (post-quantum coinbase only). A multisig payout address is REFUSED with a clear text. A block with shared spends of matured pool rewards is mined by the pool.
  3. YEW and YecWallet: CL-24's list. YecWallet's activation gate against a PQREADY-only node and a fast-testnet-like node.
  4. The kogany nightly client legs at the new pins (CI-5).
  5. A Yugen batch on the newest bundler with beta7 nodes (the ruling of 2026-12-15).
- Acceptance criteria: beta6 clients with a beta7 node: everything they did before still works, and a refusal for `rpcversion` 15 is named, not a crash (clients that accept 9 to 14 refuse 15: list them for the deploy order); beta7 clients with a beta6 node: the new functions are hidden or refused, and no wallet makes a shared spend; every row of the matrix has a recorded result.
- Reviews: one of the evidence.
- Risks / traps: the hosted yew devnet job needs a ycash-dd build artifact less than three days old.

### TR-12: Freeze and release preparation
- Repo / base branch / worktree and branch name: ycash6, ycash-dd, kogany, yew, yecwallet-dd, ycash-infra, workspace / `upgrade/pqready` / `rel/6.25.0-beta7` in each
- Goal: tag-ready commits, green, with no placeholder.
- Depends on: everything above it in 00-integration.md §8.1, passed once. / Can run beside: nothing that edits a node.
- Owns files: version files; release notes; **`H_U` in both `chainparams.cpp`, in kogany `parameters/ycash.rs` and in yew `core/src/params.rs`**; ycash-dd's `Changes in 6.25.0-beta7` section; pins (kogany `YCASH6_REV` and PIN, client legs, `bundled-ycashd.env`); the train; ycash-infra image gates (`yugen-bundler-image.yml:25` and, if its image changes, `value-pools-image.yml:21` run only from `upgrade/vault`).
- Contract used or provided: the release commits.
- Steps, in order:
  1. Feature freeze. Merge order of the last pull requests: ycash6, ycash-dd, kogany, clients.
  2. Set `H_U` (T.4). One change on all three lines and in yew's height table, merged together. YEW cannot ask a node for it.
  3. Release pull requests. Notes state: mandatory for the fast testnet before `H_U`; no mainnet height; Bonsai is testnet only; the new names of the rename; a directory first made by beta7 cannot be opened by beta6; no going back after first use; **a wallet with new key records must not be encrypted in beta6** (they would stay in plain text); the first start walks once over the coin set; for koganyd the changes of the Zakura sync that a peer or operator sees (zakura-sync.md, group M7), and the line given in SN-2; known issues.
  4. **One full test tier per C++ line** on the release commits (`yellowback-tests.yml`, tier `all`): dispatched once, after the last merge. kogany: its own test workflows plus the mixed and sidecar tiers. Read each job, `nightly` jobs included; run locally the steps after a failed one.
  5. Dry runs that create nothing: ycash-dd release guard, ycash6 release, kogany release (`dry_run`).
  6. The final run of TR-8b, and TR-9, on the **release-candidate binaries**: the artifacts of step 5's dry runs, built from the release commits. `scripts/release-train.py check --online`. Nothing is tagged yet.
- Acceptance criteria: all green; `nPQFeaturesUseHeight` of the fast testnet is above 536,224 and equal on three lines and in yew; a build with it unset is REFUSED by the release guard; `grep -nE 'TBD|placeholder|TO CONFIRM'` finds nothing in the notes, their header comments included; the train has no placeholder; two reviews per release pull request; if any fix lands, steps 4 to 6 are repeated on the new commit.
- Reviews: two per pull request; the lead architect for `H_U`.
- Risks / traps (all happened at beta6): a guard that did not know the version; a missing ycash-dd notes section; the word "TBD" in a hidden comment; image workflows bound to the old branch; pull requests that conflict only in the planned merge order. **Do a trial merge of all open pull requests in the planned order before the freeze.** Never edit a node after its full tier without running it again.

### TR-13: Rollout on the fast testnet
- Repo / base branch / worktree and branch name: the private operations repository (one pull request per layer), local nodes / the runbook of T.4
- Goal: every node on beta7 before `H_U`, then first use, in a safe order.
- Depends on: TR-12. / Can run beside: nothing.
- Owns files: the image pins of the private operations repository; a filled-in copy of T.4 kept outside public repositories.
- Contract used or provided: the end state.
- Steps: T.4.
- Acceptance criteria: T.4's checks, each with its recorded output.
- Reviews: two per operations pull request; the lead architect's go per step marked GO.
- Risks / traps: hosts are changed only through the operations workflows, never by hand.

## T.4 Rollout runbook

### T.4.1 Setting `H_U`
`H_U` = the expected tip when deployment starts + 1,152 blocks, rounded up to a multiple of 16. 1,152 blocks are one day at 75 seconds. It is compiled in, so it is chosen at the cut. If fewer than 576 blocks remain when the release is published (step 10 of T.4.2), stop: cut a new build with a later height. All three lines carry the same value, the train names it, and the online check compares it.
No miner or prover burst is started before `H_U`: it would bring the height closer.

### T.4.2 Order

**Why the pool is last.** Consensus takes the new forms from 510,400, so from the first beta7 node on there is a time in which beta7 accepts a block that beta6 refuses. As long as the pool and the node that gives it templates run beta6, most of the work follows the beta6 rules. A block with a new form is then left behind, and the beta7 nodes return to the common chain by themselves.
If the pool moved first, such a block would be on the chain with the most work, and every node not yet updated would stop. So the pool and its node move only when all our other nodes run beta7, and nothing is published before that. Our own nodes use the release-candidate binaries of TR-12 step 6.

| # | Step | Go? | Check |
|---|---|---|---|
| 1 | Readers first: faucet (both field names), lightwalletd, address index, YEW web, yewd image: all accept `rpcversion` 15 and still work with beta6 | **GO** per deploy | each answers against the beta6 nodes |
| 2 | The node behind the bundler, and the node images | **GO** | same tip as the seed; `pqfeatures` present, `nextblock` false; a Yugen send is mined |
| 3 | Explorer, pools page, chain-viz if changed; miners need no change (they speak to the pool) | **GO** | addresses of the new kinds are labelled |
| 4 | All local and operator nodes, ycashd and koganyd | no | `getpeerinfo` on two hosts: every updated peer of ours advertises 270400 |
| 5 | **First inventory:** list **every** node that runs this network, by name, with version, tip hash and `useheight`. Compare with the list of beta6's rollout and with the seed's peer list | **GO/NO-GO** | only the seed and the pool's node still run beta6; one tip hash |
| 6 | The seed node that gives the pool its templates (mining pauses while it restarts), then at once the pool image | **GO** | templates come back; a block is found and paid to a post-quantum address |
| 7 | **Second inventory**, as step 5 | **GO/NO-GO** | no node on beta6, one tip hash |
| 8 | Tags: ycash-dd `vault-params/v6.25.0-beta7`; then ycash6 `v6.25.0-beta7` (makes a **draft** release); sign | **GO** for each tag | guard green; checksums, signatures and provenance verified; the tags name the commits our nodes run |
| 9 | Publish ycashd. Then the kogany tag. **Pushing the kogany tag publishes at once**, there is no draft | **GO** | the build log shows features `ycash yugen`; a published file starts, and reports the same commit |
| 10 | Announce, with `H_U`. New snapshot bundles only from beta7 nodes | **GO** | at least 576 blocks to `H_U` |
| 11 | `H_U` passes | no | peers below 270400 are gone; `nextblock` true everywhere; all tips equal 10 blocks later |
| 12 | **First use**, by hand from one wallet: one shared Falcon spend, wait 10 blocks, compare tips on ycashd and koganyd; then SLH-DSA shared; then a 2-of-3 multisig spend; then a Bonsai receive and spend and a coinbase payout | **GO** (point of no return) | each confirmed, `gettxout` agrees, tips equal |
| 13 | Wallets. YecWallet and yewd follow `nextblock` by themselves; YEW follows the `H_U` compiled into it. YecWallet v6.25.0-beta7 is published after the ycashd it bundles | **GO** for publication | one shared send from YEW, yewd and YecWallet each, mined and accepted by both nodes |
| 14 | Public texts, sites, guides | **GO** | facts checked against the release |

Wallets need no switch of their own: `nextblock` is false until `H_U`. **The point from which wallets may use the new features is `H_U`, and by agreement not before step 12 has passed:** the new YEW web and YecWallet are published after step 12; the versions deployed at step 1 wait for `H_U`, and hosted wallets are ours alone until then.
Someone outside may run a node of this network without telling us. From step 9 to `H_U` they have at least 576 blocks to update.

### T.4.3 If one node is missed
| When | What it does | What to do |
|---|---|---|
| Before `H_U` | follows the same chain | upgrade it |
| From `H_U`, before first use | loses its beta7 peers; if two missed nodes know each other they may mine their own branch | upgrade it; it follows again |
| After the first new spend is mined | ycashd beta6 marks that block invalid and stops at its parent. If it mines or serves templates, it builds a second chain | stop its mining first; install beta7; clear the stored verdict with the command TR-6 step 4 proved (expected: `reconsiderblock <first refused hash>`; else `-reindex`); **clear the ban list (`clearbanned`)**: it may have banned the beta7 peers that sent it the block (koganyd keeps bans in memory only, so its restart is enough); compare the tip |
| Before `H_U`, but a block with a new form is on the chain with the most work | as the row above: a node still on beta6 stops at its parent | as above, for every node not yet updated; do steps 4 to 7 of T.4.2 at once, then go on |
| A missed **pool or seed** | the worst case: blocks are lost, payouts on a dead branch | as above, ban list included; then check payouts made on that branch |
| A missed light-wallet node | users see an old tip and "missing" payments; no coins are lost | as above, and re-check the wallets' sync |
| A koganyd with custom testnet parameters, or built without `yugen` | has no peer minimum, or left the chain at 513,488 already | use the stock network setting and the release binary |

### T.4.4 Rollback
| When | Possible? | How |
|---|---|---|
| Steps 1 to 10 | Yes, in the reverse order: the pool and its node first | revert that layer's image pin. A beta6 directory opened by beta7 opens again in beta6 (TR-9). A directory first made by beta7 past 536,224 does not: restore a copy or `-reindex`. Keep a copy of each wallet file before the upgrade |
| `H_U` passed, no new spend mined | Yes, but the rolled-back node is alone: beta7 peers refuse it | roll back all or none |
| **After the first new spend is mined** | **No** | fix forward with a 6.25.x release. Brake: a build with a later use height stops relay and wallets again on updated nodes, without changing any block verdict. Blocks already mined stay valid |
| Two lines disagree on a block | | stop our miners at once; find the minority with `getchaintips`; keep both data directories; the vector files decide which line is wrong; `invalidateblock` only with a GO |

### T.4.5 What needs the lead architect's go
Every tag and every publication; every merge into the private operations repository and every deployment; the value of `H_U`; steps 5, 7 and 12; any rollback; anything public (sites, guides, announcements, a repository made public); any spend (rented cards, new hosts, a larger host); `invalidateblock` on a shared host; any change to the slow and legacy testnets or mainnet nodes. Merges into `upgrade/pqready` with two reviews and green CI need no further go.

## T.5 Release gates in one list
1. TR-5b vectors green on three lines. 2. SS, MS and BZ acceptance criteria met, two reviews recorded per consensus pull request. 3. TR-6 zero disagreements; the recovery command is known. 4. TR-7 clean. 5. TR-8b scan and replay on the **release-candidate** binaries; the tags of T.4.2 step 8 name the same commits. 6. TR-9 passed, **step 7 (directories with outputs of the new forms made by beta6) included**. 7. TR-10 table in the notes. 8. TR-11 and CL-24 recorded. 9. One full tier per C++ line and kogany's suites green on the release commits. 10. The train check is green with no placeholder. 11. `H_U` leaves the margin of T.4.1 on the day.

## T.6 Open decision
**TR-OD1 and SS-O1 are one question, IN-O1 (00-integration.md §9): the value of `H_U`.** Recommendation: the formula of T.4.1. Blocked until decided: only step 2 of TR-12. The code can be built with it unset, but not released: the guard of IN-1 refuses it.

## T.7 Conflicts with other sections (all settled)
1. Parameter names, the RPC object, vector names, `rpcversion`: settled in 00-integration.md §2.
2. Merge order in `interpreter.cpp` and `policy.cpp`: none is needed after the foundation.
3. Bonsai: bonsai.md has 510,400, no Bonsai height on ycash-dd, and uses the rollout of T.4.
4. "Replay to the tip on every line": SS-13 and MS-10 now say 513,487 for ycash-dd and point to T.1.5.
5. SS-13 and MS-10 steps 1 and 2 are done once, by TR-8b and TR-13.
6. **The Zakura sync (ZS), settled by zakura-sync.md.** (a) The state format stays 30.8.0 (its P-14, gate G-11), so TR-9 and the rollback rows for koganyd hold as written. (b) kogany's TR-6 to TR-10 legs run on the synced tree only; IN-6, IN-7a and IN-7b are built on it. (c) If ZS is stopped (its Z.6.4), IN-6, IN-7a and IN-7b go onto today's base and nothing here changes but the commit.

## T.8 Not verified
- That koganyd recovers from a block it refused under beta6 rules by a restart with beta7 (TR-6 step 4 tests it; it does have `reconsiderblock`, `crates/zakura-rpc/src/methods.rs:948`).
- That beta6 wallets open a wallet file with new record types (TR-9 step 5).
- Which hosts run today beyond those in the beta6 runbook: step 5 of T.4.2 makes the list.
- That the node-image workflow can take the artifacts of a dry run. Today `node-image.yml` downloads a published release by name (`:147`); TR-12 adds the input or builds the images by hand.
- That no one outside the project runs a fast-testnet node. The peer list of the seed before the announcement is the evidence.
