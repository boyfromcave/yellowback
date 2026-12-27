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
