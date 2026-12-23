# beta7 plan: smaller, more usable post-quantum payments

Date: 2026-12-23. Status: **approved for implementation by the lead architect, 2026-12-23.** Reviewed twice, independently; all findings applied.
Releases: ycashd 6.25.0-beta7, koganyd v1.9.0-ycash.beta7, the matching ycash-dd parameters tag, YecWallet and YEW.
Line: `upgrade/pqready` (PQREADY, then VAULT, then YUGEN).

This file is the entry point: scope, rules, order of work, how agents pick up work, and the open decisions. The detail is in `sections/`.

> **Before publishing these files:** `sections/PRIVATE-security-notes.md` stays out of git and out of every pull request until the fixes it describes are released. The other files only name its items (SN-1, SN-2, …).

**In one paragraph.** A post-quantum signature is large, up to 8 KB. Today a payment signs every coin separately. beta7 lets one signature cover all coins of an address, adds addresses that need several people to sign, and tries a third signature type on the test network. It also brings our Rust node up to date with its upstream project. Three node programs must agree on all of it, so most of the plan is about doing the same thing three times and proving that it is the same.

## 1. What beta7 delivers

| # | Result | Section |
|---|---|---|
| 1 | **Shared signatures.** One post-quantum signature covers all coins of one address in a transaction. Ten SLH-DSA coins: about 8.4 KB in place of about 79.9 KB (computed) | [shared-signatures.md](sections/shared-signatures.md) (SS) |
| 2 | **Falcon multisig.** k-of-n addresses for ordinary coins, in the node, YecWallet and YEW | [falcon-multisig.md](sections/falcon-multisig.md) (MS) |
| 3 | **Bonsai** as the third post-quantum address type, on the fast testnet only | [bonsai.md](sections/bonsai.md) (BZ), design record [bonsai-pq-scheme-plan.md](bonsai-pq-scheme-plan.md) |
| 4 | **Wallets and clients**: the features above, missed Yugen payments, sends right after a block, only active features shown | [clients.md](sections/clients.md) (CL), design [yecwallet-activation-gated-ui.md](yecwallet-activation-gated-ui.md) |
| 5 | **kogany synced with upstream Zakura**, with kogany's own decisions kept | [zakura-sync.md](sections/zakura-sync.md) (ZS) |
| 6 | **"Sapling no-deposit"** replaces the wrong name "withdraw-only"; kogany fixes; working CI | [maintenance.md](sections/maintenance.md) (RN, KG, CI, RF) |
| 7 | Tests, release, fast-testnet rollout | [test-and-release.md](sections/test-and-release.md) (TR) |

How the parts fit, the frozen contract, file ownership and the full dependency graph: **[00-integration.md](sections/00-integration.md)** (IN).

**Words used below**

| Word | Meaning |
|---|---|
| line | one of the three node programs: **ycash6** and **ycash-dd** (C++, both called ycashd) and **kogany** (Rust, called koganyd) |
| SLH-DSA, Falcon, Bonsai | three kinds of post-quantum signature: 7,856, 666 and 7,812 bytes. The first two are in use, Bonsai is new here |
| fast testnet | the test network on which every feature is active first |
| `H_U`, first-use height | from this height our nodes and wallets use the new features |
| leader | the one coin of a group that carries the shared signature |
| twin | the same change on the other C++ line, merged back to back (00-integration.md §6.1) |
| push tier | the tests that run on every pull request and must be green; the *full tier* adds the nightly ones |
| tier (of a change) | how deep a change goes: wallet, relay rule, consensus rule, new network upgrade. Every consensus change says why a lower one is not enough |
| four-part check | AGENTS.md rule 4: what the reference does, how, what Ycash lacks, so what we do |
| insight node | a node that also keeps an index of addresses, for explorers |

Numbers such as C-1, D1, N-1, X-1 or G-1 belong to the section they stand in.

**Not in beta7:** Yugen bundling and prover speed, a Yugen destination for `z_shieldcoinbase`, hybrid TLS to the bundler, proof pruning, multisig for YED, vault owners or coinbase payouts, Bonsai on mainnet, any mainnet height.

**Small open items from before, and where they went:** the flaky cancel step of the ycash-dd devnet walk is in TR-11; a Yugen leaf deposit of an ordinary matured coinbase coin is tested in BZ-6; the open bundler pull request on leases is merged in its own repository before TR-11 step 5; the record of rented-hardware costs and the backup of the seed node's wallet are operator tasks of the lead, the backup before TR-13.

## 2. Rulings (lead architect, 2026-12-23)

1. Shared signatures, Falcon multisig and Bonsai belong to PQREADY: no new network upgrade, no new branch ID. On the fast testnet their consensus rules apply from 510,400. Each only allows something that was invalid before, so no old block changes; a full replay proves it.
2. Multisig stays in beta7.
3. Bonsai stays off on mainnet until its outside audit gates pass.
4. No script, element or relay size limit is raised.
5. The rename includes the consensus names, as an exception to AGENTS.md rule 7 for that change only.
6. kogany's sync comes sooner rather than later. Its decisions win by default, and nothing kogany does for Ycash may get worse.

One rule follows from these: **consensus accepts the new forms from 510,400, but relay and wallets use them only from a later height, `H_U`**, at which nodes older than beta7 are also disconnected. This protects the network if one node is missed during the update.

## 3. Order of work

| Wave | What it opens | Who works in parallel |
|---|---|---|
| **0** | CI unblocked (CI-1 first; each repository waits only for its own), vectors and specs, guard tests before the sync, tools | all lines, workspace |
| **1** | The rename, before any feature branch is cut, since it touches the same files | one agent per repository |
| **2** | Foundation (IN): constants, heights, RPC object and empty hooks. kogany's sync merge. YEW and YecWallet build against mocks and vectors | node lines, kogany sync team, clients |
| **3 to 6** | The three features side by side, each in its own files; kogany's foundation once the sync has merged | one agent per feature and line |
| **7 to 8** | Cross-line tests, fuzzing, replay, update and downgrade, client runs | test agents |
| **9 to 10** | Freeze, release, rollout | the lead |

132 packages (00-integration.md §8.1). The longest chain of needs has **21 steps**, through kogany: CI-1, RN-1a, RN-1b, RN-5, ZS-3, ZS-4, ZS-5a, ZS-5b, ZS-7, ZS-8a, ZS-10b, ZS-8b, IN-6, IN-7a, SS-10, SS-11, SS-12, CL-24, TR-11, TR-12, TR-13. Without kogany it is 15.
So the sync sets the release. ycash6, ycash-dd and client features never wait for it, only the joint tests do.

**If the sync gets stuck:** zakura-sync.md Z.6.4 has the stop rule. The foundation then goes onto today's kogany base and the features continue. Under that rule the lead may move the sync to the next release, and reports it to the lead architect.

## 4. For an implementation agent

1. Read AGENTS.md, this file, 00-integration.md §2 (contract) and §6 (files), then your package and the section part it cites. If your package names an SN item, the lead gives you the security notes.
2. Take a package only when everything in its "Needs" column has merged. You may **write** it earlier against the contract and the vectors, but not merge it. Then branch from the branch you need, and rebase when it has merged.
3. Work in `wt/<name>` on the branch the package names, cut fresh from the base branch's current tip on origin.
4. Edit only the files your package owns. If you need another file, stop and report it to the lead. The one exception are the pin files of 00-integration.md §6.1.
5. The contract is frozen. If it is wrong, report it: the lead changes 00-integration.md §2 first, then the code on every line changes.
6. Done means every acceptance criterion is shown by a command and its output, including the cases that must be rejected. A criterion marked "In CL-24" or "checked in ZS-8a" is not yours to show, but you fix it if it fails there.
7. One package, one pull request, base as named. Consensus changes carry the four-part check and the reason for the tier. No AI attribution.
8. A shared defect is fixed on every node line in the same change set.
9. Run heavy jobs with `nice`, never `workflow_dispatch` a test tier for a pull request, and follow the handoff rule: at 400K tokens of context start handing over, and stop by 450K. Push your branch, write the handoff file (state, evidence, next command, decisions, traps) and report it; the lead starts a fresh agent from it.
10. Pull requests are public. Never describe a weakness of released software in one; say "SN-n" and what the change does.

### 4.1 Branches

- Development stays on **`upgrade/pqready`**. Each package has a short-lived branch, cut from its tip and deleted after the merge. There is no beta7 branch.
- One shared branch is temporary: **`b7/zs-merge`** in kogany, for the Zakura sync, with the lane branches `zs/*` under it. It ends with ZS-8b's merge commit.
- Repositories without `upgrade/pqready` keep the branch `repos.yaml` records: `upgrade/yugen` for inzyght; `upgrade/vault` for yb-calibration, wyec, hawkeye, ycash-pq-paperwallet, kogany-site and ycash-team-site; `main` for the private operations repository.
- **An urgent fix for beta6** is branched from the release tag, not from `upgrade/pqready`, which holds unfinished beta7 work: `v6.25.0-beta6` (ycash6), `v1.9.0-ycash.beta6` (kogany), `vault-params/v6.25.0-beta6` (ycash-dd). Branch name `fix/beta6-<name>`. The same fix then goes to `upgrade/pqready` as its own pull request.

### 4.2 Build and test

| Repository | Build | One unit suite | One functional script | The rest |
|---|---|---|---|---|
| ycash6, ycash-dd | `./zcutil/build.sh -j<n>` | `src/test/test_bitcoin --run_test=pq_shared_tests`; ycash6 also `src/ycash-gtest --gtest_filter=…` | `qa/pull-tester/rpc-tests.py pq_shared_blocks` | lists of the push tier: `.github/workflows/yellowback-tests.yml`; `doc/yellowback-testing.md` |
| the pair | | `qa/yellowback-cross-line.py` between the two trees | | 00-integration.md §6.1 |
| ycash6 with kogany | | | `KOGANY_BIN=<koganyd>` with `qa/kogany_mixed_shards.py list`, then `run <group> --state report` | header of that script |
| kogany | `cargo build --release --locked -p kogany --features "ycash yugen"` | `cargo nextest run --locked -p <crate> --features ycash` | `crates/kogany-rpc/qa/*.py` | `.github/README-kogany.md`, `docs/kogany.md` |
| zakura-common-ycash | | `cargo test -p zakura-zcash-script --features ycash`, and without the feature | | `.github/README-ycash.md` |
| yew | | `cargo test --workspace`; `cd app && flutter test`; `cd web && npm run check`; `cargo test --manifest-path yewd/Cargo.toml` | `yewd/qa/*.py` | `README.md`, `yewd/README.md` |
| yecwallet-dd | `cmake -S . -B build -G Ninja`, `ninja -C build` | `QT_QPA_PLATFORM=offscreen ctest --test-dir build` | | `README.md` |

These commands were read in the repositories, not run for this plan.

## 5. For the lead

- Merge a package of this plan into its base branch, in every repository of §4.1, after two independent reviews and green CI. Squash, with your own message. **Exception: ZS-8b lands as a merge commit, never a squash.** Twins merge back to back, ycash6 first.
- GitHub deletes a merged branch by itself. Retarget stacked pull requests before merging their base.
- **Release and rollout are delegated** (lead architect, 2026-12-23): when every check of this plan has passed, the lead sets `H_U`, tags, publishes, deploys to the fast testnet and updates the two public sites after a fact check, then reports. This replaces "the lead architect's go" wherever TR-12 and TR-13 ask for it. A check that fails, a change of a ruling, a mainnet height, or spending beyond what was agreed goes back to the lead architect.
- Private repositories run CI only on the project's own runner.
- Up to eight agents at once, fewer when builds load the machine. Every consensus change gets two fresh reviewers.
- One full test tier per C++ line, once, before the freeze (TR-12). None per pull request.

## 6. Decisions

Ruled by the lead architect, 2026-12-23:

| ID | Ruling | Package it releases |
|---|---|---|
| ZS-O1 | "Synced" means a merge up to Zakura `v1.8.9` plus the nine later picks | ZS-3 |
| ZS-O2 | An operator rule of upstream is not used on Ycash: security note SN-2 | ZS-1 step 10 |
| A-3 | Consensus for the new forms stays at 510,400, not at `H_U`. The rollout order makes it safe: pool and seed last, nothing published before our own nodes are updated | TR-13 |
| MS-OD-1 | Multisig addresses start `sqk…` / `tqk…` / `rqk…`; `m` stays reserved for ML-DSA | MS-1 |
| CL-D1 | YecWallet shows a scheduled feature with a countdown and hides one with no height; "show upcoming" is off by default (design D-1 to D-4) | CL-2 |
| CL-D3 | The Yugen engine built for ycashd takes the wallet seed, as the shipped one does; yewd's build keeps refusing | CL-9, CL-10 |
| CL-D2 | The YecWallet bundler setting is in beta7, last in line, first to be dropped | CL-6 |

Still open, blocks only TR-12 step 2: **IN-O1**, the value of `H_U`. Recommendation: the tip at the start of deployment + 1,152 blocks, rounded up to a multiple of 16. The lead sets it at release time.

## 7. Main risks

| Risk | Answer |
|---|---|
| The sync breaks kogany without a merge conflict (Sprout checks off by default is the worst case found) | Guard tests ZS-1 and KG-4 before the merge; ZS-10b and ZS-10c replay both chains and compare |
| The lines disagree on a new rule | One set of vectors, two-node tests, fuzzing of all lines, full replay |
| A shared signature unlocks a coin the signer did not mean | Its own marker and message, which covers every coin and amount; attack review in 00-integration.md §4 |
| A node is missed at the rollout | `H_U` and the peer minimum; two inventories; recovery steps; test-and-release.md T.4 |
| Someone mines a new form before all nodes are updated | The pool moves last, so such a block is left behind; TR-6 step 4 tests it with real beta6 programs |
| A coin of a new form was made while a node still ran beta6 | The node completes its index and pool amounts once at start (IN-11, IN-12, IN-13); TR-9 step 7 tests it with real beta6 directories |
| A pull request is right but cannot go green, because the two C++ lines compare themselves | Twins with one branch name, pin twins, 00-integration.md §6.1 |
| Bonsai turns out to be weak | Fast testnet only; mainnet behind the audit gates |
| Loss of a multisig policy | Backup is part of address creation in every wallet; the coins cannot be spent without it |

Sizes in this plan are computed, not measured. Each section ends with what it could not verify.
