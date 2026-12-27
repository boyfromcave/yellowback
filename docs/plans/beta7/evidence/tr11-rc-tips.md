# TR-11: release-candidate checks on the branch tips (6.25.0-beta7, koganyd v1.9.0-ycash.beta7)

Run 2026-12-27 07:36 UTC, workspace `b7/ecosystem` (`qualify/rc-tips.py`), against the `upgrade/pqready` tips
(`upgrade/vault` for hawkeye and wyec, `upgrade/yugen` for yugen-bundler). Command:

```
qualify/rc-tips.py --bundler-image ghcr.io/boyfromcave/yugen-bundler@sha256:d908f1b8cb8b0f71635e9d4e5f9af0f919cf82a7688095984d4424f944e81cf9
```

The image is the deployed fast-testnet bundler's (the one the 6.25.0-beta6 train names); the train check
reads only its form. Exit 1: 4 failures, all owned by the release cut (TR-12).

| Check | Result |
|---|---|
| Train filled from the tips, `release-train.py check --online` | PASS: every commit on its line; rpcversion 15 in ycash6 (`YELLOWBACK_RPC_VERSION`, `YUGEN_RPC_VERSION`, contract), kogany (`YED_RPC_VERSION`, `YUGEN_RPC_VERSION`) and ycash-dd; crate-fork revs; wyec pin; fast-testnet heights agree on ycash6, kogany and yew (all unset); `extract_spec.py --check-beta7`: 9 contract and spec copies match (ycash-dd, ycash6, kogany, yecwallet-dd, lightwalletd-dd) |
| ycash6 version | FAIL: `src/clientversion.h` says 6.25.0-beta6 (BUILD 5; beta7 is BUILD 6) |
| kogany version | FAIL: `crates/zakurad/Cargo.toml` says 1.9.0-ycash.beta6. The release guard passes, because it compares only the numeric part, but `koganyd --version` would print beta6 |
| ycash6 release guard (`yellowback-release-heights.sh --release-version 6.25.0-beta7`, ycash-dd at its tip) | FAIL: R12, `nPQFeaturesUseHeight` unset; R10, no `doc/release-notes/release-notes-6.25.0-beta7.md` |
| kogany release guard (`kogany_vault_params.py release v1.9.0-ycash.beta7`) | FAIL: R12, `PQ_FEATURES_USE_HEIGHT_FAST` unset; R10, no `doc/release-notes/v1.9.0-ycash.beta7.md` |
| Clients at their tips accept 15 | PASS: lightwalletd-dd 9 to 15, yecwallet-dd 9 to 15, yew core (web, app, yewd) 9 to 15, chain-viz models 9 to 15; x402-ycash, hawkeye and yolo have no upper gate |
| Clients of the 6.25.0-beta6 train with a beta7 node | lightwalletd-dd, yecwallet-dd and yew (9 to 14) refuse 15 with a named error, so they go before the nodes in the deploy order; chain-viz, x402-ycash, hawkeye and yolo are not affected |

Notes: ycash6 pins librustzcash6 at `97476c8f` (fork tip `fff4a7d9`), and kogany pins zakura-common-ycash at
`8da60c95` (fork tip `621dd2bd`). The train takes the pins. yugen-bundler's `upgrade/yugen` tip is `31217c51`,
the 6.25.0-beta6 train's commit.

## Log

```
note ycash6: Cargo.toml pins librustzcash6 at 97476c8f4190; the fork's tip is fff4a7d951a1 (the train takes the pin)
note kogany: Cargo.toml pins zakura-common-ycash at 8da60c95b795; the fork's tip is 621dd2bd4503 (the train takes the pin)
note testnet-yb-fast's first-use height is unset at ycash6's tip: the train names neither it nor the peer minimum (the guards refuse the tag until the cut sets it)
pin  ycash6               cb10a3536a53490a57e3fb34e96ae0a60a31d5ee  (tip of upgrade/pqready)
pin  librustzcash6        97476c8f4190bcf6ef394548d540b27a54d58fe7  (ycash6's Cargo.toml pin)
pin  lightwalletd-dd      0ae6a6a0347948584576d8d2da9481f1669d6f9e  (tip of upgrade/pqready)
pin  yecwallet-dd         593d3834bab5dde5e8b1c81e2e7a822360953636  (tip of upgrade/pqready)
pin  yew                  9ddc3d600d36f80b35c93fbaf66711a5ff10c852  (tip of upgrade/pqready)
pin  yolo                 d5c44680cbf482bc9a7b2a69f65110952d18275c  (tip of upgrade/pqready)
pin  chain-viz            703c1ed3345b06bb4583a7e2c7b1823911f70599  (tip of upgrade/pqready)
pin  x402-ycash           b6c0211daf1137093b80067650cd9015c3007568  (tip of upgrade/pqready)
pin  hawkeye              cef190351a4e81c65215a973013dea601d292668  (tip of upgrade/vault)
pin  wyec                 e9ea41aa185c348c4f6c72085b18bff8eda49bb5  (hawkeye's eth/tools/fetch-wyec.sh)
pin  kogany               2dc4f38ca299b2172de9425e394d5e7332ecce93  (tip of upgrade/pqready)
pin  zakura-common-ycash  8da60c95b79510bb75eec72ad60360c7d179ab85  (kogany's Cargo.toml pin)
pin  yugen-bundler        31217c5107c47e7c4e43d893431ebb7fc2b6b557  (tip of upgrade/yugen)
pin  workspace            8070c87194be8ae4d9d36c3fb8e4d09b94049c47  (tip of upgrade/pqready)
pin  fast-pq-use-height   none  (ycash6's nPQFeaturesUseHeight at its tip)
== 1. train: release-train.py check --online <out>/v6.25.0-beta7.yaml
     | ok   <out>/v6.25.0-beta7.yaml: release 6.25.0-beta7 (shape)
     | ok   ycash6               cb10a3536a53 on upgrade/pqready or release/*
     | note ycash6               v6.25.0-beta7 is not tagged yet (a train is written before its tag)
     | ok   librustzcash6        97476c8f4190 on upgrade/pqready or release/*
     | ok   lightwalletd-dd      0ae6a6a03479 on upgrade/pqready or release/*
     | ok   yecwallet-dd         593d3834bab5 on upgrade/pqready or release/*
     | ok   yew                  9ddc3d600d36 on upgrade/pqready or release/*
     | ok   yolo                 d5c44680cbf4 on upgrade/pqready or release/*
     | ok   chain-viz            703c1ed3345b on upgrade/pqready or release/*
     | ok   x402-ycash           b6c0211daf11 on upgrade/pqready or release/*
     | ok   hawkeye              cef190351a4e on upgrade/vault or release/*
     | ok   wyec                 e9ea41aa185c on upgrade/vault or release/*
     | ok   kogany               2dc4f38ca299 on upgrade/pqready or release/*
     | note kogany               v1.9.0-ycash.beta7 is not tagged yet (a train is written before its tag)
     | ok   zakura-common-ycash  8da60c95b795 on upgrade/pqready or release/*
     | ok   yugen-bundler        31217c5107c4 on upgrade/yugen or release/*
     | ok   rpcversion 15 (ycash6, kogany, ycash6's contract), crate-fork revs, wyec pin
     | ok   testnet-yb-fast first-use height none, peer minimum none (ycash6, kogany, yew)
     | note ycash-dd             vault-params/v6.25.0-beta7 is not tagged yet: compared at the tip of upgrade/pqready, e74fcc065119
     | ok   contract and spec copies (extract_spec.py --check-beta7 at workspace 8070c87194be)
ok   release-train.py check --online on the tips (exit 0)
== 2. version
FAIL ycash6 cb10a3536a53: src/clientversion.h names 6.25.0-beta6, the release is 6.25.0-beta7
FAIL kogany 2dc4f38ca299: crates/zakurad/Cargo.toml version 1.9.0-ycash.beta6; the guard passes (numeric part 1.9.0) but koganyd would report it, not 1.9.0-ycash.beta7
== 3. guard
note ycash-dd             vault-params/v6.25.0-beta7 is not tagged yet: compared at the tip of upgrade/pqready, e74fcc065119
     | mainnet Yellowback: UPGRADE_VAULT height NO_ACTIVATION_HEIGHT, pqFalconHeight 0, nVaultMinSetMaturity 16128, attestorSetId unset
     | testnet-yb-fast: UPGRADE_VAULT height 510400, nVaultMinSetMaturity 48, attestorSetId unset, YDF mandate end 512417
     | testnet-yb-slow: UPGRADE_VAULT height NO_ACTIVATION_HEIGHT, nVaultMinSetMaturity 16128, attestorSetId unset, YDF mandate end 2275000
     | testnet-legacy: UPGRADE_VAULT height NO_ACTIVATION_HEIGHT, nVaultMinSetMaturity 16128, attestorSetId n/a, YDF mandate end 2275000
     | testnet-yb-fast: post-quantum features' first use at height unset, peer protocol version 270400 from the tip below it
     | protocol: PROTOCOL_VERSION 270200, UPGRADE_VAULT.nProtocolVersion 270200, MIN_PEER_PROTO_VERSION 270013
     | release stage: beta
     | skipped: only one line has pq_bonsai_height
     | skipped: only one line has sapling_no_deposit_height
     | problem: R12: testnet-yb-fast's first-use height of the post-quantum features (nPQFeaturesUseHeight) is unset; set it at the release cut
     | problem: R10: no release notes for 6.25.0-beta7: neither doc/release-notes/release-notes-6.25.0-beta7.md nor a section 'Changes in 6.25.0-beta7 (ycash-dd tag `vault-params/v6.25.0-beta7`)' in doc/release-notes.md
     | refusing to release (doc/yellowback-release.md, Network parameters)
FAIL ycash6 cb10a3536a53: release guard refuses 6.25.0-beta7 (exit 1)
     | REFUSED v1.9.0-ycash.beta7: R12: testnet-yb-fast's first-use height of the post-quantum features (PQ_FEATURES_USE_HEIGHT_FAST) is unset; set it at the release cut, the same value as ycash6's
     | REFUSED v1.9.0-ycash.beta7: R10: no release notes: doc/release-notes/v1.9.0-ycash.beta7.md is missing (the release would carry the workflow's built-in notes)
FAIL kogany 2dc4f38ca299: release guard refuses v1.9.0-ycash.beta7 (exit 1)
== 4. clients
ok   lightwalletd-dd 0ae6a6a03479 (tip): accepts 9 to 15, 15 included
note lightwalletd-dd 562c5bfc850a (6.25.0-beta6 train): accepts 9 to 14, refuses 15 by name: update it before the node
ok   yecwallet-dd 593d3834bab5 (tip): accepts 9 to 15, 15 included
note yecwallet-dd 0c866b982d0d (6.25.0-beta6 train): accepts 9 to 14, refuses 15 by name: update it before the node
ok   yew 9ddc3d600d36 (tip): accepts 9 to 15, 15 included
note yew 82d84bd11445 (6.25.0-beta6 train): accepts 9 to 14, refuses 15 by name: update it before the node
ok   chain-viz 703c1ed3345b: models 9,10,11,12,13,14,15, 15 included (another version warns, never refuses)
ok   x402-ycash b6c0211daf11: no upper rpcversion gate under packages/ycash/src/ (accepts 15)
ok   hawkeye cef190351a4e: no upper rpcversion gate under crates/ (accepts 15)
ok   yolo d5c44680cbf4: no upper rpcversion gate under src/ (accepts 15)
deploy order: lightwalletd-dd, yecwallet-dd, yew at the 6.25.0-beta6 train refuse rpcversion 15; update them before (or with) the node
```

# TR-11 legs: clients, pool and devnet (2026-12-27)

Every binary was built for this run in its own tree. Commits below; `--version` of each node was recorded.

| Binary | Commit | `--version` / source |
|---|---|---|
| ycashd 6.25.0 (beta7 line) | ycash6 upgrade/pqready `5433b023a` (+ the two walk-script commits of ycash6 #297, no `src/` change) | `v6.25.0-beta6-6bb9eb279`; rpcversion 15. The version string is TR-12's bump |
| ycashd (the first walk, and the yolo and kogany legs) | ycash6 `cb10a3536` | `v6.25.0-beta6-cb10a3536` |
| koganyd (beta7 line) | kogany upgrade/pqready `2dc4f38ca`, release, `default-release-binaries ycash yugen` | `1.9.0-ycash.beta6+kogany.905.g2dc4f38ca299`; rpcversion 15 |
| koganyd beta6 | the v1.9.0-ycash.beta6 release asset (macOS aarch64, SHA256SUMS checked) | `1.9.0-ycash.beta6+kogany.gff4bff8bcc71`; rpcversion 14 |
| yewd | yew `9ddc3d600` | built from the tree |
| lightwalletd-dd | tip `0ae6a6a0`; the beta6 train pin `562c5bfc` | |
| chain-viz | tip `703c1ed3`; the beta6 train pin `700951a6` | |
| yolo | tip `d5c44680` | |

## Results per leg

| Leg | Clients × node | Result |
|---|---|---|
| Devnet walk (`rc-qualify.sh walk`) | chain-viz, lightwalletd-dd (fork and baseline) and yolo at their tips × ycashd `5433b023a` | PASS: "WALK PASSED in 965 s at height 619", 272 checks. Needs ycash6 #297 |
| Devnet walk (`yellowback_devnet_upgrade.py`) | ycashd `cb10a3536` | Without the fix: FAIL in the `clients` step, because the walk's rpcversion ladder had no row for 15. With ycash6 #297: PASS (1393 s) |
| Walk cancel step (the ycash-dd flake) | both walks above | PASS: node 7's agent is stopped over the claim, and the log reads "a member co-signs the cancel (nodes refused: none)". ycash6 #297 and ycash-dd #281; ycash-dd was not run |
| YEW devnet suites (`rc-qualify.sh yew`) | yew `9ddc3d600` (core, as the web wallet, app and yewd use it) × ycashd `5433b023a` | PASS: w1, w2, w4, falcon, pqaddr |
| x402 (`rc-qualify.sh x402`, `npm run test:devnet`) | x402-ycash `b6c0211d` × ycashd `5433b023a` | PASS: three devnet runs, 58 + 8 + 20 tests pass, the rest skipped by the suites themselves |
| kogany client legs, lightwalletd-dd | tip × koganyd tip | PASS, 8 of 8 |
| kogany client legs, lightwalletd-dd | beta6 pin × koganyd tip | Named refusal, as expected: "node speaks yed rpcversion 15, this server knows 9 to 14". The Yellowback service is not started; GetLightdInfo and lwdinfo still work (6 of 8) |
| kogany client legs, lightwalletd-dd | tip and beta6 pin × koganyd beta6 | PASS: lightwalletd's log reads "Yellowback service started (node rpcversion 14)", and not-live is 4 of 4. The harness cannot grade this live scenario: it expects rpcversion 15 (`LWD_STARTED`) and reports a stale "No such file" error instead of the mismatch. That is a harness defect, not a client one |
| kogany client legs, chain-viz | tip and beta6 pin × koganyd tip and beta6 | PASS: 10 of 10 in all four cases |
| kogany CI client legs (nightly) | `upgrade/vault` pins × koganyd tip, run 52014360394 | FAIL, hidden because the leg is report-only: lightwalletd `56660e56` refuses rpcversion 15. kogany #126 moves the pins to the tips |
| Pool, `regtest_pq` | yolo tip × ycashd `cb10a3536` | PASS: FN-DSA and SLH-DSA miners are paid across step 1 and step 2; transparent and Sapling usernames are refused at step 2 |
| Pool, kogany mode (`regtest`) | yolo tip × koganyd tip | PASS |
| Pool, `regtest_pairs` | yolo tip × ycashd `cb10a3536` | FAIL, test only: `paired_jobs_pay_each_miner_in_full` asserts the exact key set of `getcoinbasetemplatefor`, and ycash6 also returns `pqcoinbase`, `yugenrun` and `yugenwithheld`. The pool itself reads the answer with serde and ignores extra keys |
| Pool, Bonsai payout and multisig refusal | yolo tip | Unit tests only (vectors of ycash6 55f5f42b8, `bonsai_results.rs`, `multisig_refusal` with its text). No regtest block paid to a Bonsai miner, and no pool-mined block with shared spends of pool rewards |
| YecWallet (CL-24 list) | | Not run here; covered by the CL-24 run of yecwallet-dd #47 ("ALL PASSED"). That run used ycashd `cb10a3536`, koganyd `ea333dac` (a side branch, not the tip), yewd `a52039a` (not the tip) and YecWallet `b7/cl24-fix` `1686eef` |
| Yugen batch on the newest bundler | | Not run. The newest bundler is `31217c51` (the deployed d908f1b8, unchanged since 6.25.0-beta6). A batch needs beta7 nodes on the fast testnet (after TR-13) and rented provers, which is the lead's spend |
| beta6 clients × beta6 ycashd, beta7 clients × beta6 ycashd | | Not run on ycashd. The windows above show it: every tip client accepts 14, and the beta6 clients accept 9 to 14 |
| faucet, explorer | | Not run: the explorer is not a gate (ruling 2026-12-26); the faucet has no harness in the train |

## Deploy order

lightwalletd-dd, yecwallet-dd and yew at their 6.25.0-beta6 pins refuse rpcversion 15 with a named error, so these clients are updated before the nodes. On the fast testnet `yed_*` is not registered (no YED attestor set), so a beta6 lightwalletd there takes the "service not started (-32601)" path instead of the refusal. The TR-13 runbook in ycash-ops #125 (`docs/runbooks/beta7-rollout.md` step 2, "Clients first") already orders the lightwallet and web-wallet layers before the node layers (step 3). YecWallet is a desktop download, so the release notes have to say it.
