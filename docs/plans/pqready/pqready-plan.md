# PQREADY plan: three upgrades, PQREADY → VAULT → YUGEN

> **Note (beta7).** The rule this plan calls "Sapling withdraw-only" is named **Sapling no-deposit** after 6.25.0-beta6, and
> the names made from it (option, RPC field, reject reason, train key) follow. Only the name changed, no height and no
> rule: `docs/mapping.md` §26. The text below is the record of a finished run and keeps the old name.

**Revision 6 (2026-12-13). For the Yellowback lead architect, whose decisions of 2026-12-12 and 2026-12-13 it records
(§2.1, §3). `upgrade/pqready` is pushed in the node repositories; the slot is merged on every node line and in both crate forks,
and the coinbase rule on every node line; Sapling withdraw-only is in review on ycash6 (#227) and kogany (#79) (§2). The
release is 6.25.0-beta6, held so that the step heights and W ship together; its checklist is §15.**
Written for the Ycash developers and the reviewers of a consensus change. The plan splits what the
`upgrade/vault` and `upgrade/yugen` lines carry today into three network upgrades that activate in
order, and adds one new rule: mining rewards move to post-quantum transparent addresses in two
steps ([the decision record](decision-coinbase-to-pq-2026-12-12.md)). Its status block (§2) is
the record once work starts. Items are numbered **PQ-D\*** (decisions, §3), **R-\*** (requirements,
§6), **V-\*** (verification tasks, §8 V) and by chunk letter (work packages, §8).

**What revision 6 changes.** It writes the M-4 map of Sapling withdraw-only (§8 M-4, after the code, as the
lead architect agreed), the PQ-D13 decision record
([decision-sapling-withdraw-only-2026-12-13.md](decision-sapling-withdraw-only-2026-12-13.md)) with the decisions of
2026-12-13 (W at or above step 2 and at or above the Yugen height, both refused at start-up, W = Y and W = B allowed;
keyed on W alone, no branch ID; the order waiver of N-6 before M-4), the lead architect's later decisions of the same
day (the fast testnet's heights, the peer minimum on the fast testnet, the release held for W, the pool's post-quantum
address), the merged pull requests in the status block, and six new release-checklist items (§15, RC-11..RC-16).

**What revision 5 changed.** It records the lead architect's decisions of 2026-12-13: PQ-D28 confirmed (the
wallet's mining key from step 2 only), PQ-D23..PQ-D25 decided, ycash-dd moves to `rpcversion` 14 (PQ-D16, in
progress), koganyd's tag `v1.9.0-ycash.beta6`, Sapling withdraw-only stays in 6.25.0-beta6, the time-limited advisory
ignores, and YecWallet's send from a post-quantum address on the Balances tab staying blocked, and the approval of the AGENTS.md
amendment (applied in workspace #91; only `repos.yaml` and the GitHub default wait for the release). The status block
follows the merged and open pull requests; §15 gains three items.

**What revision 4 changed.** It records the lead architect's later decisions of 2026-12-12: PQ-D14
(branch ID `0x50515231` confirmed, the slot directly before Vault), PQ-D15 (ycash-dd's `upgrade/pqready` from
`upgrade/vault`, with the slot and the mining rule only), PQ-D16 (`rpcversion` 14, release 6.25.0-beta6), PQ-D18 (the
forced-shielding exemption is keyed on the spend's height), PQ-D21 (after the release `upgrade/pqready` becomes the
line), PQ-D26 (the peer protocol version stays 270200 until the step 2 height is set), and two new ones: PQ-D28 (the
wallet's post-quantum mining key) and PQ-D29 (the fast testnet's staged heights). The status block carries the merged
and open pull requests. Work packages no longer carry size classes. §15, the release checklist, is new.

**What revision 3 changed.** It records the lead architect's decisions of 2026-12-12: PQ-D9
(a real slot), PQ-D13 (the conflict with Sapling withdraw-only is resolved through step 2, as an
ordering of heights), PQ-D11 and PQ-D12 (no exceptions at step 2) and part of PQ-D21 (local
branches until the slot work is reviewed). PQ-D5 and PQ-D8 are amended to match, and Sapling
withdraw-only gets its own height. Proposals not named in those decisions (PQ-D14, PQ-D15,
PQ-D23..PQ-D25) are still proposals.

**What revision 2 changed.** Every place that waited for a map is filled from the three reports
below. New entries in §3 are marked "proposed by the lead agent 2026-12-12, awaiting the lead
architect" unless they say decided. Where the reports disagree, or mark a statement inferred or
unverified, the plan says so and creates a verification task (§8 V); it does not choose silently.
§13 lists the disagreements in one place.

| Input | Path (workspace tree, untracked, internal) | State |
|---|---|---|
| ycash6 map and regtest prototype | `reports/pqready-split-ycash6-map-2026-12-12.md` | done |
| kogany map | `reports/pqready-split-kogany-map-2026-12-12.md` | done; map only, nothing built or run |
| Clients inventory | `reports/pqready-split-clients-inventory-2026-12-12.md` | done; read-only survey |

**How the reports are cited.** "ycash6 map §n", "kogany map §n", "inventory §n". Their task
lists use overlapping numbers, so task ids carry a prefix: **Y6-T0..Y6-T12** (ycash6 map §8),
**KG-T0..KG-T11** (kogany map §5), **CI-§n** (the inventory section for a repository). The kogany
map's table rows keep their own ids (K1..K83, T1..T25 for test files, Z1..Z20 for the common
fork) and are always written with the word "row". Prototype questions and findings are **Q1, Q2**
and **F1..F4** (ycash6 map §5).

## 1. Goal and non-goals

**Goal.** Ycash gains post-quantum signatures and addresses as an upgrade of its own, PQREADY,
that can be reviewed, tested and activated without the vault primitive or the Yugen pool. VAULT
and YUGEN follow as separate upgrades, each reviewable on its own. One branch, `upgrade/pqready`,
in each repository carries all three.

Sapling is safe today. PQREADY is preparation: it gives every holder and every miner a
post-quantum place to keep and move coins well before anyone needs one.

**PQREADY is done when:**

1. A node on `upgrade/pqready` with only PQREADY active validates and builds post-quantum
   spends and both coinbase steps, and refuses every vault and every Yugen transaction, on all
   three node lines, with the three lines agreeing block for block.
2. VAULT and YUGEN activate after it on the same branch with the rules they have today, plus the
   changes named in §4.
3. The gates of §10 are passed before any mainnet height is set.

**Non-goals.**

- No mining to Yugen (PQ-D3).
- No change to either signature scheme, to the address formats or prefixes, or to
  `OP_CHECKPQSIG`'s byte (0xc2). They move between upgrades; they are not redesigned.
- No change to the vault primitive, the set opcodes, the YED module's rules or Yugen's rules
  beyond what §4 names.
- No tidying of consensus code while moving gates (AGENTS.md rule 7).
- No mainnet activation height in this plan. Heights are set by a gate-passing release (§10).
- No new shielded pool rule in PQREADY. Sapling is untouched until YUGEN.

## 2. Execution status (authoritative; update as work lands)

Legend: `[ ]` not started, `[~]` in progress, `[x]` merged, `[-]` dropped by the lead architect.
"done (report)" marks a map delivered as an internal report; a report is not merged anywhere.

| Chunk | What | dd | y6 | kogany + common fork | librustzcash6 | clients / infra / workspace |
|---|---|---|---|---|---|---|
| M-1 | ycash6 map and prototype | n/a | done (report) | n/a | n/a | — |
| M-2 | kogany map | n/a | n/a | done (report) | n/a | — |
| M-3 | Clients inventory | n/a | n/a | n/a | n/a | done (report) |
| M-4 | Map of Sapling withdraw-only on ycash6 (Y6-T10 was not mapped) | n/a | [x] (§8 M-4, at #227's head) | checked against the branch in progress (§8 M-4) | n/a | — |
| D-0 | Decisions: PQ-D9, PQ-D11..PQ-D16, PQ-D18, PQ-D21..PQ-D26, PQ-D28, PQ-D29 taken 2026-12-12/13 (PQ-D13's details 2026-12-13, with its record); open: PQ-D10, PQ-D17, PQ-D19, PQ-D20, PQ-D27 | — | — | — | — | [~] |
| S-1 | PQREADY specification (rules, coinbase steps, registry predicate) | — | — | — | — | [ ] |
| B-1 | Branch `upgrade/pqready` cut in each repository | [x] from `upgrade/vault` | [x] | [x] (both) | [x] | [~] workspace, yew, yolo, x402-ycash, chain-viz pushed; lightwalletd-dd, yecwallet-dd, hawkeye, ycash-infra, yb-calibration, wyec not yet |
| N-0 | Shared constants record | — | — | — | — | [ ] |
| N-1 | **Slot**: the upgrade, its branch ID, ordering, schedule rules, activation plumbing | [x] #237 | [x] #225 | [x] kogany #77, common fork #17 | [x] #30 | — |
| N-2 | **Gating split**: script flag, signature schemes, addresses, policy, wallet and RPC gates on PQREADY | [x] #237 | [x] #225 | [x] kogany #77, common fork #17 | n/a | — |
| N-3 | Coinbase step 1 (allow, exempt), own height | [x] #238, #239 (`7f3dafdc9`) | [x] #226 | [x] kogany #78 (`01e7eae94`) | n/a | — |
| N-4 | Coinbase step 2 (require), height unset on every public network | [x] #238, #239 (`7f3dafdc9`) | [x] #226 | [x] kogany #78 (`01e7eae94`) | n/a | — |
| N-5 | VAULT regated after PQREADY; activated, not armed | [ ] | [ ] | [ ] | [ ] | — |
| N-6 | YUGEN regated after VAULT; Sapling withdraw-only at its own height, at or above step 2 and the Yugen height | n/a (no Yugen on this line) | [~] #227 open (withdraw-only; three reviews and a delta review performed) | [~] kogany #79 open (withdraw-only) | [x] #31 (`31e04e18b`, the fast testnet's Yugen activation height in `TEST_NETWORK`) | — |
| N-7 | Mining RPCs and wallet under the new coinbase rules | [x] #238; `rpcversion` 14: #240 (`b3c027fb1`) | [x] #226 | [x] kogany #78 (`01e7eae94`) | n/a | — |
| N-8 | Chain parameters and release tooling | [ ] | [ ] | [ ] | — | [ ] |
| C-1 | Clients (per the inventory) | n/a | n/a | n/a | n/a | [~] merged: yecwallet-dd #29 (`baa459966`), lightwalletd #30 (`f7510796f`, carrying #29, closed as included), chain-viz #15 (`700951a6c`), #16 (`1310519dd`), yolo #27 (`b99dd6707`), #28 (`7f6e02228`), ycash-infra #96 (`18299e846`), #97 (`709ea3010`), x402-ycash #33 (`68b111e1f`), #34 (`9142aba1c`), yew #78 (`ec9569438`), #79 (`00d5aeeed`); owed: hiding shielding into Sapling from W in YecWallet and YEW (§15 RC-16) and the items moved to beta7 |
| T-1 | Tests: unit, functional, cross-line parity | [ ] | [ ] | [ ] | [ ] | [ ] |
| T-2 | Devnet and qualification harness | — | — | — | — | [ ] |
| T-3 | Cost of post-quantum coinbase spends, measured | — | [ ] | — | — | [ ] |
| T-4 | CI | [ ] | [ ] | [ ] | [ ] | [ ] |
| T-5 | Full reindex of the fast-testnet chain | [ ] | [ ] | [ ] | — | — |
| V | Verification tasks V-1..V-16 (§8 V) | [ ] | [ ] | [ ] | [ ] | [ ] |
| W-1 | Docs, `docs/mapping.md`, AGENTS.md amendments, `repos.yaml` | — | — | — | — | [x] mapping rows and the AGENTS.md amendment (approved 2026-12-13) in workspace #91 (`e5a9febfb`); the PQ-D13 decision record with this revision; `repos.yaml` and the GitHub default branch wait for the release (PQ-D21) |
| W-2 | Amend the documents that state D-Q-10 and the one-upgrade order (list in §8 W-2) | — | — | — | — | [ ] |
| X-1 | Testnet migration | — | — | — | — | [ ] |
| P-1 | Pool outreach | — | — | — | — | [ ] |
| G | Gates before any mainnet height (§10) | [ ] | [ ] | [ ] | — | [ ] |

**State in one paragraph.** `upgrade/pqready` is pushed in every node repository, both crate
forks and the workspace (B-1). The **slot and gating split** (N-1, N-2) is merged on all three node
lines and in both crate forks: librustzcash6 #30, zakura-common-ycash #17, kogany #77, ycash-dd #237,
ycash6 #225, each after two independent reviews and green CI. The **coinbase rule** (N-3, N-4, with
the miner and wallet part of N-7) is merged on all three node lines: ycash-dd (#238, #239), ycash6 (#226,
`6767548ec`) and kogany (#78, `01e7eae94`), each with two independent reviews and a review of the fix
commits; ycash-dd reports `rpcversion` 14 (#240). **Sapling withdraw-only** (N-6) is open on ycash6
(#227, head `5734790ee`) and on kogany (#79); its map (M-4) and decision record are written. The
fast testnet's heights are decided (PQ-D29: step 1 525,856, step 2 533,920, W 535,072), and the
release waits for W so that the three heights ship together. The rule's heights are unset on every public network. The client updates listed in
C-1 are merged; the follow-ups are in §15 and the beta7 list. N-5, the rest of N-6, N-8's fast-testnet
heights and the testnet migration (X-1) are not started.

### 2.1 Run log

Rulings and decisions taken during the run, in order. Each is also written into the chunk it
changes.

- 2026-12-12: **maps completed.** The ycash6 map (1,033 references classified, with a regtest
  prototype), the kogany map (map only) and the clients inventory (read-only) are in the
  workspace tree as untracked internal reports. M-1..M-3 done.
- 2026-12-12: **prototype result** (ycash6 map §5, branch `pq/proto-order`, local, not for
  merge). Q1, same height: a chain mined by the unchanged binary with Vault alone reindexes from
  genesis under a binary with PQREADY and Vault at one height, with identical block hashes, UTXO
  set hash and vault and set state. Q2, one after the other: works on a new chain only. Findings
  F1..F4 recorded in §7.
- 2026-12-12: **wave 1 started**: the slot and gating split (N-1, N-2) on ycash6 +
  `librustzcash6` and on kogany + `zakura-common-ycash`, local branches `pq/slot`, unpushed.
- 2026-12-12: **revision 2** of this plan: placeholders filled from the maps; PQ-D9, PQ-D14,
  PQ-D15 and PQ-D23..PQ-D25 proposed; PQ-D22 extended (step 1 has its own height); the two
  conflicts found by the kogany map recorded under PQ-D13 with options, not decided.
- 2026-12-12: **lead architect decisions**, recorded in revision 3.
  - **PQ-D9 decided:** PQREADY is a real slot (own ID, height, script flag); mainnet may activate
    the three upgrades one after the other; the fast testnet gives PQREADY the recorded Vault
    height 510,400; no reset.
  - **PQ-D13 decided in direction:** resolved through step 2, as an ordering constraint: on every
    network the Sapling-withdraw-only height is at or above the step 2 height, and from step 2
    earlier coinbase that is still unspent is released from forced shielding. Sapling
    withdraw-only gets its own height per network. This amends PQ-D5 and PQ-D8.
  - **PQ-D11 and PQ-D12 decided:** at step 2 every value-carrying coinbase output is
    post-quantum, with no exceptions.
  - **PQ-D21 partly decided:** local branches until the slot work has two reviews and passing
    tests, then `upgrade/pqready` is pushed; `upgrade/vault` and `upgrade/yugen` unchanged for now.
  - The coinbase decision record is amended in the same commit (step 1 wording, step 2 release,
    no exceptions).
- 2026-12-12: **lead architect decisions, later the same day**, recorded in revision 4.
  - **PQ-D14 decided:** branch ID `0x50515231` confirmed; the slot sits directly before Vault on
    every line.
  - **PQ-D15 decided for ycash-dd:** its `upgrade/pqready` is cut from `upgrade/vault` and carries
    the slot and the mining rule only (no Yugen, no Sapling withdraw-only). ycash-dd is brought to
    par as far as it goes; ycash6 and kogany are the live nodes.
  - **PQ-D26 decided:** the peer protocol version stays 270200 now; it is raised together with the
    step 2 height.
  - **PQ-D16 decided:** `rpcversion` 14 (13 before) on all three node lines; clients accept 14. The
    release is 6.25.0-beta6 (koganyd matching).
  - **PQ-D18 decided:** the forced-shielding exemption is keyed on the spend's height: a
    post-quantum coinbase coin, whenever mined, spends without shielding from step 1.
  - **PQ-D28 (new):** the node wallet makes a post-quantum mining key (FN-DSA-512) of its own when
    no `-mineraddress` is set. The merged and open code makes it from step 2; whether the decision
    means step 2 or step 1 is **pending the lead architect's confirmation**.
  - **PQ-D29 (new):** the fast testnet's heights are staged: step 1 about one day of blocks above
    the tip at deployment, step 2 about one week of blocks after step 1, Sapling withdraw-only
    after step 2.
  - **PQ-D21 completed:** after 6.25.0-beta6, `upgrade/pqready` becomes the line being built and the
    GitHub default branch in every repository; `upgrade/yugen` and `upgrade/vault` are kept as
    records.
- 2026-12-12: **`upgrade/pqready` pushed** in the node repositories and both crate forks, equal to
  `upgrade/yugen` (ycash-dd: `upgrade/vault`); the work arrives as pull requests. The lead agent may
  merge a pull request into `upgrade/pqready` after two independent reviews and green CI.
- 2026-12-12: **slot merged** on every line: librustzcash6 #30, zakura-common-ycash #17, kogany #77,
  ycash-dd #237, ycash6 #225. Two independent reviews performed on each line; a mixed regtest run of
  ycashd and koganyd across PQREADY below Vault in four schedules found no disagreement.
- 2026-12-12: **coinbase rule**: ycash-dd #238 merged (a port of ycash6 #226 with the line's
  differences recorded in `docs/mapping.md` §19); ycash6 #226 and kogany #78 open. Two independent
  reviews performed on each line, and a review of the fix commits after them. ycash-dd #239 (the
  three refusals' consensus DoS level) open.
- 2026-12-12: **workspace**: `upgrade/pqready` pushed in the workspace repository; revision 4 of this
  plan, the `docs/mapping.md` rows, the contract generator through `rpcversion` 14 and the draft
  release train in one pull request.
- 2026-12-13: **lead architect decisions**, recorded in revision 5.
  - **AGENTS.md:** the amendment of workspace #91 (rule 2: `upgrade/pqready` as the line being built,
    the three branch IDs, `rpcversion` 12 to 14) is approved and applied with it; only `repos.yaml`
    and the GitHub default branch wait for the release.
  - **PQ-D28 confirmed:** the wallet's automatic post-quantum mining key is created from step 2
    only, as the merged code does.
  - **PQ-D23, PQ-D24, PQ-D25 decided** as built: on regtest a Vault height alone implies PQREADY;
    CSV and BIP68 stay with VAULT; the start-up schedule refusals.
  - **PQ-D16 extended:** ycash-dd moves to `rpcversion` 14 on this line (a node pull request
    follows; in progress). koganyd's tag for the release is `v1.9.0-ycash.beta6`. Sapling
    withdraw-only stays in 6.25.0-beta6.
  - **Advisories:** the time-limited ignores are accepted: orjson (a CI-only requirement of
    checkov) in ycash6 and ycash-infra, and the renewal of the libsqlite3-sys ignore in
    librustzcash6 to 2027-01-25.
  - **YecWallet:** sending from a post-quantum address on the Balances tab stays blocked in this
    release (D-Q-20 stands); a later change lets the node price such sends.
- 2026-12-13: **ycash6 #226 merged** (`6767548ec`): the coinbase rule is on ycash-dd and ycash6;
  kogany #78 open. Later the same day: ycash-dd #239 merged (`7f3dafdc9`); ycash-dd #240
  (`rpcversion` 14) opened. Client pull requests merged: yecwallet-dd #29 (`baa459966`), lightwalletd
  #30 (`f7510796f`, carrying #29, which was closed as included), chain-viz #15 (`700951a6c`) and #16,
  yolo #28; open: yolo #27, ycash-infra #96, #97, yew #78, x402-ycash #33.
- 2026-12-13: **merged later the same day**: kogany #78 (`01e7eae94`), the coinbase rule on the third line;
  ycash-dd #240 (`b3c027fb1`, `rpcversion` 14); librustzcash6 #31 (`31e04e18b`); yolo #27, ycash-infra #96,
  #97, x402-ycash #33, #34, yew #78, #79. Workspace #91 (`e5a9febfb`, revision 5) merged.
- 2026-12-13: **Sapling withdraw-only**: ycash6 #227 opened; three independent reviews and a review of the fix
  commits performed, no consensus defect found. kogany's change in progress.
- 2026-12-13: **lead architect decisions on Sapling withdraw-only** (PQ-D13's details, recorded in
  [the decision record](decision-sapling-withdraw-only-2026-12-13.md)):
  - **W at or above step 2** confirmed as built, refused at start-up otherwise.
  - **W at or above the Yugen height**, refused at start-up otherwise (W set with Yugen unset, or below it);
    W = Y and W = B allowed. This settles §4.3's item (a), which had been left to S-1.
  - **Keyed on W only**: no branch ID, no network upgrade, never upstream's NU8.
  - **Order waiver**: N-6 opened before M-4 and the decision record; both are written after the code
    (revision 6). The waiver covers that order only.
- 2026-12-13: **lead architect decisions, later the same day**:
  - **PQ-D29 heights for the fast testnet:** step 1 **525,856**, step 2 **533,920**, Sapling withdraw-only
    W **535,072**; the deployment target is 2026-12-14 16:00 UTC.
  - **PQ-D26 for the fast testnet:** the minimum peer protocol version is **270300** on the fast testnet
    only, from step 2; mainnet is unchanged (270200). (Moved to step 1 later the same day, below.)
  - **Release held for W:** 6.25.0-beta6 carries the step heights and W together; it is not cut with the
    steps alone.
  - **Pool payout address:** the fast-testnet pool's post-quantum payout address is generated in the pool
    wallet during the deployment.
  - kogany's withdraw-only change is kogany #79 (open).
- 2026-12-13: **lead architect decisions, later still**:
  - **PQ-D26 moved to step 1:** the fast testnet's minimum peer protocol version 270300 applies from
    **step 1** (525,856), not step 2, so that nodes older than 6.25 drop off before they could split from
    the network on spends of post-quantum coinbase that step 1 frees from shielding. The parameter is renamed
    `nPQCoinbaseProtocolVersion` (C++ lines) / `PQ_COINBASE_PROTOCOL_VERSION` (kogany): ycash6 #230,
    ycash-dd #243, kogany #81. Mainnet is unchanged (270200).
  - **ycash-dd gets the fast-testnet step heights too** (#243), but no W (it has no Yugen); the cross-line
    parameter comparison skips W for ycash-dd and compares the peer-minimum key on all three lines.

## 3. Decisions

Each decision that changes a consensus rule or a design gets a decision record (options
considered, trade-offs, reasons, what would reverse it) in this directory before its chunk opens.

| # | Decision | State | Record |
|---|---|---|---|
| PQ-D1 | Three upgrades in order, PQREADY → VAULT → YUGEN, on one branch `upgrade/pqready` cut from `upgrade/yugen` in each repository. **This reverses quantum plan decision D-Q-10** ("ride `UPGRADE_VAULT`: no new branch ID, no `librustzcash6` change; quantum ships with vault or not at all"); the documents to amend are work package W-2 | **decided** 2026-12-12 (the brief for this plan) | this plan §4; a full record is owed (W-1) |
| PQ-D2 | PQREADY's scope: the two signature schemes (`OP_CHECKPQSIG` 0xc2), the post-quantum addresses, the two-step coinbase rule | **decided** 2026-12-12 (the brief for this plan) | this plan §4 |
| PQ-D3 | No mining to Yugen: no Yugen destination in `z_shieldcoinbase`, not a requirement | **decided** 2026-12-12 | [coinbase record](decision-coinbase-to-pq-2026-12-12.md) §4 |
| PQ-D4 | Coinbase step 1, at the step-1 height (own parameter per network, PQ-D22; PQREADY activation where none is already active): a coinbase output to the post-quantum pay-to-key-hash script with any registered scheme is valid and exempt from shield-before-spend; legacy and Sapling coinbase stay valid under today's rule | **decided** 2026-12-12 | coinbase record §1 |
| PQ-D5 | Coinbase step 2, at a later separately set height: every value-carrying coinbase output is such an output; Sapling coinbase ends; zero-value data outputs stay allowed. **Amended 2026-12-12 (with PQ-D13):** coinbase created before the height keeps the old rule only until the step 2 height; from step 2, earlier coinbase that is still unspent is released from forced shielding. The earlier wording was "coinbase created before the height keeps the old rule" | **decided** 2026-12-12, amended the same day | coinbase record §1; §4.3 |
| PQ-D6 | The coinbase rule refers to the scheme registry; a new script shape joins a short list of coinbase-eligible shapes in the upgrade that introduces it | **decided** 2026-12-12 | coinbase record §1 |
| PQ-D7 | VAULT's scope: the vault primitive, the set opcodes, the YED module; activated but not armed | **decided** 2026-12-12 (the brief for this plan); what "armed" means and what arms it is PQ-D19 | this plan §4 |
| PQ-D8 | YUGEN's scope: as today. **Amended 2026-12-12 (with PQ-D13):** Sapling withdraw-only belongs to the Yugen step in scope, with its own height parameter per network | **decided** 2026-12-12, amended the same day | this plan §4, §4.3 |
| PQ-D9 | Activation shape: PQREADY is a real slot (own branch ID, own height, own script flag); mainnet may activate the three upgrades one after the other; the existing fast testnet gives PQREADY the recorded Vault height 510,400, the only height that keeps that chain (F2); no testnet reset | **decided** 2026-12-12 (the lead architect; proposed by the lead agent the same day) | §7 (options, evidence, what is unverified, what would reverse it) |
| PQ-D10 | How and when the step 2 height is set. PQ-D13 now bounds it from one side: the Sapling-withdraw-only height is never below it | **open** (the gates and the number); its order against withdraw-only is decided | §4.3, §10 |
| PQ-D11 | Yugen prover fee payouts fall under step 2: any prover payout that is a coinbase output must be post-quantum. No exception. V-4 stays, to size the work, not to decide scope | **decided** 2026-12-12 | coinbase record §1, §8 q.1; §4.4 |
| PQ-D12 | Voluntary development-fund payments fall under step 2: a fund output in a coinbase must be post-quantum. No exception | **decided** 2026-12-12 | coinbase record §1, §8 q.2; §4.4 |
| PQ-D13 | The conflict between Sapling withdraw-only and coinbase is resolved through step 2 of the mining rule (option A of §4.3), stated as an ordering constraint: on every network the Sapling-withdraw-only height is at or above the step 2 height; from step 2, coinbase created earlier that is still unspent is released from forced shielding. Sapling withdraw-only has its own height parameter per network | **decided in direction** 2026-12-12; details **decided** 2026-12-13: W ≥ step 2 and W ≥ the Yugen height, each refused at start-up (W = Y and W = B allowed); keyed on W alone, no branch ID; N-6 allowed to open before M-4. [Decision record](decision-sapling-withdraw-only-2026-12-13.md) | §4.3 |
| PQ-D14 | Upgrade identity: branch ID `0x50515231` for PQREADY; a separate ID for the slow testnet profile; PQREADY sits directly before Vault in every line's upgrade list; `pqFalconHeight` stays a separate parameter, read relative to PQREADY. F1 is an ordering constraint: `librustzcash6` and the common fork know the ID before any block is built in a PQREADY-only epoch (met: librustzcash6 #30, zakura-common-ycash #17) | **decided** 2026-12-12 (the lead architect confirmed the ID and the slot before Vault). The collision check against other Zcash-family chains is still owed (§15) | §5 |
| PQ-D15 | The base branch where a repository has no `upgrade/yugen`. ycash-dd: `upgrade/pqready` cut from `upgrade/vault`, carrying the slot and the mining rule only (no Yugen, no Sapling withdraw-only; N-6 does not apply). ycash-dd is brought to par as far as it goes; ycash6 and kogany are the live nodes. The other repositories without `upgrade/yugen` (hawkeye, ycash-infra, yb-calibration, the two sites) stay open: the inventory finds most of them need no code change | ycash-dd: **decided** 2026-12-12; the rest **open** | §8 B-1; inventory §4, §12 |
| PQ-D16 | Release version and `rpcversion`. The release is **6.25.0-beta6** (koganyd matching), carrying the slot, both mining steps, Sapling withdraw-only and the client updates, with VAULT and YUGEN included. `rpcversion` steps from 13 to **14** on all three node lines (the `pqcoinbase` object in `getblocktemplate` and `getcoinbasetemplatefor`, the `PQReady` upgrades entry, the changed messages; no `yed_*`, `vault_*`, `set_*` or `yugen_*` shape change); every client accepts 14. ycash-dd moves to 14 too (decided 2026-12-13; ycash-dd #240, merged `b3c027fb1`). Sapling withdraw-only stays in this release; koganyd's tag is `v1.9.0-ycash.beta6` | **decided** 2026-12-12, extended 2026-12-13 | §8 N-7; §13 item 7; `rpc-contract-delta.md` §4.17 |
| PQ-D17 | Pool outreach: who is contacted, what commitment is sought before step 2 has a height | **open** | §8 P-1 |
| PQ-D18 | Which coins the step 1 exemption covers: by the **spend's height** alone. Any post-quantum coinbase coin, whenever mined, spends without shielding once the spending block (or, in the mempool, the next block) is at or above step 1; no coin-height test | **decided** 2026-12-12 | coinbase record §8 q.6; §8 N-3 |
| PQ-D19 | "Activated but not armed" for VAULT: the exact meaning for the primitive, the wYEC template and the YED module, and the act that arms each | **open** | — |
| PQ-D20 | kogany's coinbase rule diverges from upstream Zakura's (shield-first for post-quantum coinbase): how each upstream sync is checked for it | **open** | coinbase record §3.2 |
| PQ-D22 | The grace period: the span between the step 1 and step 2 heights exists to let pools get ready **and** to preserve fast-testnet history; the two heights are separate consensus parameters per network; a network with no step 2 height never enforces step 2; on an existing testnet the step 2 height is set above the tip. **Step 1 has its own height parameter per network:** it is never below the PQREADY height, equals it on a network that activates PQREADY in the future, and on a chain where Vault is already active it is set above the tip, so that binaries already running there are not forked off by a relaxation that applies from a past height | **decided** 2026-12-12 (the step 1 height with the grace period) | coinbase record §1 item 4, §1.1; §8 N-3. The record's step 1 sentence was amended to match on 2026-12-12 (record §1.2) |
| PQ-D21 | Branches. `upgrade/pqready` is pushed equal to `upgrade/yugen` (ycash-dd: `upgrade/vault`) and the work arrives as pull requests. After the 6.25.0-beta6 release `upgrade/pqready` becomes the line being built and the GitHub default branch in every repository; `upgrade/yugen` and `upgrade/vault` are kept as records. AGENTS.md names `upgrade/pqready` as the line being built from 2026-12-13 (the amendment approved that day); `repos.yaml` and the GitHub default branch move with the release, not before | **decided** 2026-12-12; AGENTS.md part 2026-12-13 | §8 B-1, W-1; §15 |
| PQ-D23 | Regtest convenience, built into the merged slot work (N-1) on all three lines. On regtest, setting the Vault height alone implies PQREADY at the same height, so the harness entry points the inventory lists (about 40 files across 11 repositories) stay unchanged; on every other network "Vault set, PQREADY unset" is refused at start | **decided** 2026-12-13 (as built) | §5.2 |
| PQ-D24 | What moves with the signatures, as built in the merged slot work: `OP_CHECKSEQUENCEVERIFY` and the BIP68 sequence locks stay with VAULT; the `TX_PQCHANNEL` template moves to PQREADY with `TX_PQPKH` (both node maps agree: its lock is `OP_CHECKLOCKTIMEVERIFY`) | **decided** 2026-12-13 (as built) | §4.1.4 |
| PQ-D25 | Schedule rules for the new slot, as built in the merged slot work: the v4-only rule (quantum spec R-A3) starts at PQREADY; PQREADY requires Sapling at or below it and excludes NU5 and later; Vault requires PQREADY at or below it; two activation heights are equal or far enough apart for wallets (F3; the minimum gap is set in S-1) | **decided** 2026-12-13 (as built); the minimum gap is still S-1's | §5.3 |
| PQ-D26 | The minimum peer protocol version for PQREADY: it stays **270200** (as Vault and Yugen) now, and is raised when the step 2 height is set, in the same release. **2026-12-13:** on the fast testnet only, **270300** from **step 1** (525,856), so that nodes older than 6.25 drop off before they could split on spends of post-quantum coinbase freed from shielding; first set from step 2 and moved to step 1 the same day. Parameter `nPQCoinbaseProtocolVersion` / `PQ_COINBASE_PROTOCOL_VERSION` (ycash6 #230, ycash-dd #243, kogany #81). Mainnet unchanged | **decided** 2026-12-12; the fast-testnet value and height 2026-12-13 | §5.4; §15 |
| PQ-D27 | What `getblockchaininfo.upgrades` shows for PQREADY when it shares a height with Vault: ycashd lists both entries, kogany omits a collapsed one | **open** until V-6; the three lines must agree | §13 item 2 |
| PQ-D28 | The node wallet's mining key: with no `-mineraddress` set, the wallet makes one post-quantum key (FN-DSA-512) of its own, once, kept under the purpose `mining`, and mines to it. The merged code (ycash-dd #238, ycash6 #226) makes it **from step 2**; before step 2 the wallet mines as today | **decided** 2026-12-12; **step 2 confirmed** 2026-12-13 | §8 N-7 |
| PQ-D29 | The fast testnet's heights, staged: step 1 about one day of blocks above the tip at deployment; step 2 about one week of blocks after step 1; Sapling withdraw-only after step 2 (PQ-D13). PQREADY stays 510,400 (PQ-D9). The heights are compiled into both live nodes' fast-testnet parameters. **2026-12-13:** step 1 **525,856**, step 2 **533,920**, W **535,072**; deployment target 2026-12-14 16:00 UTC; the release ships the three together | **decided** 2026-12-12; the numbers 2026-12-13 | §8 N-8, X-1; §15 |

## 4. The three upgrades and what moves

Today (ycash6 `origin/upgrade/yugen`, `f1585c409`, `src/consensus/params.h`): `UPGRADE_VAULT`
carries the vault primitive, the set opcodes, the YED module **and** the post-quantum schemes,
which "ride" it (FN-DSA-512 additionally behind `pqFalconHeight`); `UPGRADE_YUGEN` "requires Vault
active at or below its height". kogany orders its upgrades `Canopy, Shadow, Vault, Yugen, Nu5…`.

| Upgrade | Carries | Moves from | New in this plan |
|---|---|---|---|
| **PQREADY** | SLH-DSA-SHA2-128s and FN-DSA-512 under `OP_CHECKPQSIG` (0xc2); the post-quantum pay-to-key-hash script and its addresses (`sqf…` / `sqs…` and the testnet and regtest forms); coinbase step 1; the definition of coinbase step 2 with its own height | the post-quantum parts of `UPGRADE_VAULT` | the upgrade itself; both coinbase steps; the registry predicate |
| **VAULT** | The vault primitive (`OP_CHECKSETSIG` 0xc0, `OP_CHECKSETDORMANT` 0xc1, `OP_CHECKSEQUENCEVERIFY` 0xb2, signer sets, templates), the wYEC template, the YED module and its addresses (`ybf…` / `ybs…`); **activated but not armed** | `UPGRADE_VAULT`, less the post-quantum parts | the "not armed" state (PQ-D19) |
| **YUGEN** | The Yugen pool as today | `UPGRADE_YUGEN` | Sapling withdraw-only, in YUGEN's scope with its own height, never below the step 2 height (§4.3) |

### 4.1 What "moves" means

A rule that moves keeps its bytes and its tests and changes only the upgrade that switches it on.
The line-by-line lists are in the reports; this section names what decides the design and where
the full list is.

#### 4.1.1 ycash6 (base `origin/upgrade/yugen` @ `f1585c409`)

Full list: ycash6 map Appendix A (every one of 1,033 matching lines, with its class). Counts
(ycash6 map §2.1): 227 lines move to PQREADY, 398 stay with VAULT, 205 must be split, 203 are
ordering, parameters or tooling. In the consensus-gated source the numbers are 25, 47, 15 and 4.
The non-test node source (271 lines) was read line by line; tests, docs and tooling were classed
by what the file exercises and need a human pass when ported.

The sites that decide the design (ycash6 map §2.2):

| Site | Today | After the split |
|---|---|---|
| `src/script/interpreter.cpp:1080` | `OP_CHECKPQSIG` is a bad opcode without `SCRIPT_VERIFY_VAULT` | gated on a new flag, `SCRIPT_VERIFY_PQ`, alone |
| `src/script/interpreter.cpp:1017`, `:1061`, `:416` | the set opcodes under `SCRIPT_VERIFY_VAULT`; CSV under its own flag | unchanged |
| `src/main.cpp:846-851` `IsPQFalconActive` | Vault active and height ≥ `pqFalconHeight` | tests PQREADY |
| `src/main.cpp:853-860` `GetVaultScriptFlags` | nothing before Vault, then CSV + VAULT (+ Falcon) | the PQ flags from PQREADY, CSV and the set flag from Vault; the 16 callers outside tests need no edit if it keeps returning the union |
| `src/main.cpp:1233-1241` | under Vault a non-v4 transaction is invalid (R-A3) | the rule starts at PQREADY (PQ-D25) |
| `src/policy/policy.cpp:126`, `:141`, `:165` | one `vaultActive` gates the vault templates, `TX_PQPKH`, `TX_PQCHANNEL` and the larger scriptSig | a `pqActive` beside it; the vault templates stay on `vaultActive` |
| `src/wallet/rpcwallet.cpp:192`, `:205`, `:294`; `src/rpc/mining.cpp:1160` | post-quantum address payable, spendable, creatable, and a `pq` payout, only under Vault | test PQREADY; three messages name "the vault upgrade" |
| `src/vault/node.cpp:258-280` `RecheckMempool` | the Falcon-boundary eviction lives in the vault module | must run when PQREADY is active and Vault is not |
| `src/yellowback/index.cpp:1171-1180` | the YED module's Falcon mirror = max(Vault, `pqFalconHeight`) | value unchanged; the documented invariant "equal to `IsPQFalconActive` at every height" holds only from Vault, and its tests must say so |
| `src/yellowback/txbuilder.cpp:40` and hand-built flag sets in tests | `CSV \| VAULT \| PQ_FALCON` | gain the PQ flag: vault owner branches execute `OP_CHECKPQSIG` |
| `src/consensus/upgrades.cpp:172` | previous-epoch walk special case | handles the new slot and skips a lower slot at the same height |
| `src/init.cpp:1619`, `:1636-1659` | back-fill exclusion; Vault needs Sapling and excludes NU5..NU6.2; Yugen needs Vault | the same rules for PQREADY, plus "Vault requires PQREADY" |
| `src/rust/src/history.rs:51-66`, `src/rust/src/builder_ffi.rs:258` | the Rust side must know the branch ID of every epoch | `librustzcash6` change first (F1) |

The prototype made this split in 34 added and 14 removed lines in nine source files (ycash6 map
§3). It is not the implementation: it accepts either flag for `OP_CHECKPQSIG`, uses a borrowed
branch ID, and leaves out the schedule checks, R-A3, the mempool recheck and the coinbase rule.

#### 4.1.2 kogany and the common fork (bases `0fd9a4e87` and `2747b184`)

Full list: kogany map §2 (rows K1..K83, non-test code), §2a (rows T1..T25, tests by file) and §2b
(rows Z1..Z20, `zakura-common-ycash`). Three facts shape the split there (kogany map §1):

1. **One helper.** `Network::is_vault_active(height)` is the only gate, with 13 non-test call
   sites; a source-scanning test forbids ordinal comparisons. The split adds `is_pqready_active`
   and `pqready_activation_height` beside it (rows K5, K7) with a twin of the guard.
2. **One upgrade per height.** The schedule is a map from height to upgrade, so two upgrades at
   one height cannot both have an entry; the later one wins. PQREADY at Vault's height therefore
   has no entry of its own and is read as active through a fallback (own height, else Vault's,
   else Yugen's), as Vault collapsed into Yugen is read today.
3. **One script flag for three opcodes.** `Flags::Vault` makes 0xc0, 0xc1 and 0xc2 decodable in
   the common fork (rows Z12, Z13); `script_flags` sets CSV, Vault and `PqFalcon` in one branch
   (row K33). The split gates each opcode on its own flag.

Marked **inferred** in the kogany map, each with a verification task: which script kinds the
relay policy's `kind.is_pq()` covers (row K43), `PoolClass` (row K54), two common-fork hits (rows
Z19, Z20), and the test files, which were classed from grep hits (V-9). Nothing was built or run
on this line.

One structure note to carry (kogany map §4 item 6): the `TX_PQPKH` and `TX_PQCHANNEL` codecs
live in the YED crate (`kogany-yellowback`), although plain YEC uses them. The coinbase rule and
the PQREADY gates reach into the module's crate for a signature-level template. It works, and
moving the code would be tidying (AGENTS.md rule 7), so the split leaves it; what is given up is
a dependency that points from the signatures to the module.

#### 4.1.3 ycash-dd (base `origin/upgrade/vault` @ `2cb8e5ee6`)

The inventory read this line directly (inventory §4), so the gate list no longer has to be
derived: its table gives each site with `file:line`. The shape is the same as ycash6's (the same
helpers, flags and gates), with different line numbers and nothing after VAULT to keep in order.
The crosswalk to ycash6 stays `docs/mapping.md` §19. No prototype ran on this line (V-11).

#### 4.1.4 What stays with VAULT although it looks shared (PQ-D24, proposed)

Both node maps answer the same question the same way (ycash6 map §4a, kogany map §3a; the
inventory had flagged it as a design question, §4): no post-quantum script path uses
`OP_CHECKSEQUENCEVERIFY`. `TX_PQCHANNEL`'s refund lock is the absolute
`OP_CHECKLOCKTIMEVERIFY`, enforced at every height already. The only producer of 0xb2 is the
vault template.

- **Options.** (1) CSV and BIP68 stay with VAULT, `TX_PQCHANNEL` moves to PQREADY. (2) CSV and
  BIP68 move to PQREADY with the signatures. (3) `TX_PQCHANNEL` stays with VAULT.
- **Trade-offs.** (1) PQREADY adds one opcode and leaves the meaning of `nSequence` alone: the
  smaller consensus footprint. (2) makes PQREADY change sequence-number semantics for no
  post-quantum use. (3) splits the two post-quantum templates across upgrades and withholds
  channels from PQREADY-only networks with no technical reason.
- **Proposal and reason.** Option 1, the smallest footprint that meets R-1 and R-2.
- **Coupling to record.** The channel matcher is consensus-reachable through the YED rule
  TOK-PQ; that rule is the module's and stays with VAULT.
- **Unverified.** No `TX_PQCHANNEL` spend ran under the prototype; the statement rests on the
  code read on both lines (V-10).
- **What would reverse it.** A post-quantum template that needs a relative lock, or a
  `TX_PQCHANNEL` spend that fails on a PQREADY-only schedule in V-10.

### 4.2 Dependencies between the three

- **VAULT needs PQREADY.** Vault owners are post-quantum keys, and YED addresses carry a scheme.
  Both maps make it a start-up rule: a schedule with Vault and without PQREADY at or below it is
  refused (ycash6 map §2.2; kogany map row K15). Regtest is the stated exception (PQ-D23).
- **YUGEN keeps "requires VAULT".** Both maps find the requirement real and unaffected by the new
  slot: on ycash6 the three assumptions Yugen makes about Vault (enum neighbour, previous epoch,
  the init rule) all stay true (ycash6 map §2.1, Appendix A.2); on kogany the Yugen record rules
  read the vault output shapes (kogany map row K16). It is not changed to "requires PQREADY".
- **Where a PQREADY-only node needs code that lives with the vault or the module.** Found by the
  maps; none blocks a PQREADY-only node, each is handled in N-2:
  - ycash6: the Falcon-boundary mempool recheck sits in the vault module; the v4-only rule is
    keyed on Vault; the YED module keeps its own Falcon mirror.
  - kogany: the post-quantum script codecs sit in the YED crate (§4.1.2).
  - Both: the price tag and the fee payees are the YED module's and stay with VAULT; a v2 tag
    needs only the address format and the scheme registry from PQREADY (ycash6 map §4c).
- **The crate forks.** A PQREADY epoch that is ever in force needs the new branch ID in
  `librustzcash6` (used by ycash6, yew, yewd, x402-ycash `light/`) and in `zakura-common-ycash`
  (used by kogany) before a block can be built or a wallet can sign (F1; kogany map §3e, §4
  item 8).

### 4.3 Sapling withdraw-only and coinbase: the conflicts and the decision (PQ-D13)

Revision 1 stated one constraint. The kogany map (§3d) found that it is two conflicts, and that
the first is wider than stated.

**Conflict 1: legacy coinbase is stranded.** A legacy (non-post-quantum) coinbase coin may only
be spent by a transaction with no transparent output. On Ycash that means into Sapling. From
YUGEN, Sapling takes no deposits. A Yugen bundle deposit refuses coinbase coins (rule N-D13).
So from YUGEN every legacy coinbase coin, old or newly mined, has no valid spend, unless a rule
makes room. The ycash6 documentation says such coins "deposit by a leaf, where the shielding
rule applies unchanged"; no test exercises that path on either line, the kogany map did not read
it, and the ycash6 map did not map withdraw-only at all. Whether the leaf path works is V-5.

**Conflict 2: Sapling coinbase adds value to Sapling.** A coinbase that pays a Sapling address
has a negative Sapling value balance: it deposits. If YUGEN activates before step 2, then between
the two heights either the coinbase is exempt from withdraw-only, or Sapling coinbase ends at
YUGEN and not at step 2 as PQ-D5 states.

**Decision (the lead architect, 2026-12-12, in direction): the conflict is resolved through
step 2 of the mining rule.** It is stated as an ordering of heights, not as "at Yugen
activation":

1. **Sapling withdraw-only has its own height parameter per network.** It belongs to the Yugen
   step in scope (PQ-D8). On a new network it may equal the Yugen activation height. On a
   network where Yugen is already active (the fast testnet) it is set above the current tip, as
   the step 1 and step 2 heights are.
2. **On every network the Sapling-withdraw-only height is at or above the step 2 height.** A
   schedule that breaks the order is refused at start. Because a network with no step 2 height
   never enforces step 2 (PQ-D22), a network with no step 2 height cannot set a withdraw-only
   height.
3. **From the step 2 height, coinbase created earlier that is still unspent is released from
   forced shielding.** It spends like any transparent coin once mature. This amends the earlier
   wording of step 2 (PQ-D5: "coinbase created before the height keeps the old rule").

Why this closes both conflicts. From step 2 every new value-carrying coinbase output is
post-quantum, so no Sapling coinbase exists at or after the withdraw-only height (conflict 2).
From step 2 no coinbase coin, old or new, needs a shielded hop, so none depends on a Sapling
deposit when deposits end (conflict 1). In effect forced shielding of coinbase ends at the step 2
height: the rule then binds no coin.

**Consequence for the fast testnet: no block already mined is affected.** With the step 1, step 2
and withdraw-only heights all set above the tip, everything on that chain predates all three:
Sapling deposits made after the Yugen activation, legacy and Sapling coinbases, and prover
payouts to any address type. Acceptance: a full reindex of the fast-testnet chain passes on all
three node lines with the three heights set above the tip (T-5).

**Trade-offs accepted.** A decided rule (PQ-D5) is amended. Forced shielding ends for every
coinbase coin at step 2, a larger relaxation than step 1 alone. Sapling keeps taking deposits
after Yugen activates, until the withdraw-only height, on any network where the two heights
differ; pages that describe Yugen must say "from the withdraw-only height", not "from Yugen".
One more consensus height per network. Withdraw-only now waits for step 2, and step 2 waits for
the pool gates (G-9).

**What would reverse it.** Pools that cannot meet step 2 while withdraw-only is wanted sooner
(then a carve-out, option B, would have to be reopened); or a finding that releasing old
coinbase at step 2 breaks a rule another component relies on (N-7 reads the wallet and vault
RPC sites that assume the shielding rule).

**Decided 2026-12-13** ([decision record](decision-sapling-withdraw-only-2026-12-13.md)). (a) The
withdraw-only height is never below the Yugen activation height: a schedule with W set and Yugen
unset, or W below it, is refused at start-up; W equal to the Yugen height, and W equal to step 2,
are allowed. Below the Yugen height there is no other shielded destination. W is keyed on its own
height alone, with no branch ID.

**Left to the specification (S-1), flagged, not decided here.** (b) The exact form of the release on the spend side: one height
test in the coinbase branch of the input check.

The options as they were recorded before the decision (the decided rule takes option A's
release and option C's separate height):

| Option | What it is | Resolves | Trade-offs |
|---|---|---|---|
| **A. Step 2 at or before YUGEN, and release at step 2** | The step 2 height is at or below the YUGEN height on every network. From the step 2 height, coinbase coins created before it are released from forced shielding (they spend like any transparent coin after maturity) | Both. No Sapling coinbase exists after YUGEN; no coin depends on a Sapling deposit | Changes PQ-D5 ("coinbase created before the height keeps the old rule"), a decided rule. Ties YUGEN's height to the pool gates of step 2 (G-9): YUGEN cannot activate before miners can follow step 2. Ends forced shielding for all coinbase from step 2, which is a larger relaxation than step 1. The fast testnet already has YUGEN active (513,488), so there the conflicts exist today and step 2 can only be above the tip: the option needs a statement of what the fast testnet does in the meantime |
| **B. A Sapling deposit carve-out for coinbase** | Withdraw-only exempts (i) a transaction whose transparent inputs are all coinbase coins, and (ii) the coinbase transaction itself until step 2 | Both, with PQ-D5 unchanged | Sapling is then not withdraw-only: value keeps entering it for as long as legacy coinbase coins exist, which has no end. Adds a named exception to a consensus rule and diverges from upstream's form of the rule (kogany map §3d). The statement "Sapling is withdraw-only from YUGEN" would need a qualifier on every page |
| **C. Withdraw-only at a later height than YUGEN** | Sapling withdraw-only gets its own height parameter, set after step 2 plus a period in which holders shield or move legacy coinbase | Conflict 2 fully; conflict 1 only for coins moved in time | One more consensus height per network. Coins not moved in the period are stranded unless A's release or B's carve-out is added anyway. Changes PQ-D8 ("YUGEN: as today, plus Sapling withdraw-only") |
| D. Let Yugen deposits take coinbase coins | A bundle deposit, or a verified leaf deposit, accepts a coinbase coin | Conflict 1 only | Named by the kogany map. Changes Yugen's deposit rules (N-D13); conflict 2 remains. Depends on V-5 |

### 4.4 What step 2 changes for those who build coinbases

Step 2 is a rule on coinbase outputs. From the maps and the inventory, the producers it reaches:

| Producer | Today | Under step 2 | Source |
|---|---|---|---|
| The node's own miner | `-mineraddress` refuses a post-quantum address ("P2SH and post-quantum addresses are not supported") | `-mineraddress`, the built-in miner, `generate` and `getblocktemplate` must pay a post-quantum address, or the node builds invalid blocks | ycash6 map §4d; kogany's own template payout path was not read (V-9) |
| `getcoinbasetemplatefor` | builds a `pq` coinbase already, gated on Vault | `pq` from PQREADY; a kind the height no longer allows is refused with a new error | ycash6 map §2.2; kogany map row K57; inventory §11 |
| yolo, swap path | P2PKH and P2SH miners: yolo writes the miner's script into the node's coinbase | ends for miners (its only kinds become invalid); every miner is on the paired path, one `getcoinbasetemplatefor` per payout address per template, so concurrency and node RPC threads need re-sizing | inventory §11 |
| yolo, Sapling paired jobs | a Sapling miner is paid in full at a Sapling address | end: a Sapling payout is invalid | inventory §11 |
| yolo, knowing the height | yolo holds no heights and no branch ID | needs a signal from the node (a template field or the call's error) to refuse a miner at authorization | inventory §11 |
| The contract `docs/plans/beta3/getcoinbasetemplatefor.md` | §3.1 kinds, §5.1 outputs by kind, §7 error 8, §8.1 paths | those four sections change | inventory §11, §14 |
| Yugen record run (prover pay) | provers are paid at their payee scripts; the payee script is not restricted to post-quantum in the code read | any prover payout that is a coinbase output must be post-quantum, no exception (PQ-D11). Provers need post-quantum payout addresses before step 2; bundler and prover payout registration must accept them, and from step 2 require them | kogany map §3c; **not read on ycash6** (V-4 sizes the work) |
| Development-fund outputs | mandates end at 2,275,000 (mainnet), 512,417 (fast testnet), 5 (regtest); most later mainnet blocks still pay the fund voluntarily (coinbase record §8 q.2) | a fund output in a coinbase must be post-quantum, no exception (PQ-D12). The fund needs a post-quantum payout address before step 2, or those payments stop. The ycash6 map infers a start-up rule: the step 2 height is not below the end of a mandate (V-13) | kogany map row K83; ycash6 map §4e (inferred) |
| YED price tag | carried in the coinbase scriptSig, not in an output | untouched | ycash6 map §4c |
| YED fee payees | outputs of MINT and other YED transactions, not of the coinbase | untouched | ycash6 map §4c; the inventory marks the same statement "not verified in the node"; not read on kogany (V-4) |
| Miner recipes | pool and miner recipes validate an address by shape | accept post-quantum only | inventory §11, §12 |

**The two node maps must be reconciled on one point** (V-4): the kogany map reads prover
payouts as coinbase outputs; the ycash6 map's answer on coinbase producers covers the price tag
and the fee payees and does not mention the record run, because Yugen was outside its phase. The
coinbase record (§8 q.1) cites the Yugen node document for "plain outputs of an ordinary
coinbase". PQ-D11 is decided whatever V-4 finds: a prover payout that is a coinbase output is bound
by step 2. V-4 reads the record run on both lines to size the work (payee registration, the
record format, templates).

## 5. Upgrade identity and schedule rules (PQ-D14, PQ-D23, PQ-D25, PQ-D26)

### 5.1 The branch ID and the slot (PQ-D14, decided)

**Decided (the lead architect, 2026-12-12).** PQREADY's consensus branch ID is `0x50515231`. The slow testnet profile gets a
separate PQREADY ID, as it has a separate Vault ID (`0xe1f1cc08`), by the shadow-fork rule that a
shadow testnet signs under IDs mainnet never uses; its value is allocated in N-0. Vault keeps
`0x6d5b7a31` and Yugen `0x59474e30`. PQREADY sits directly before Vault in each line's list
(ycash6 and ycash-dd: after `UPGRADE_SHADOW`; kogany and the common fork: between `Shadow` and
`Vault`; `librustzcash6`: before `Vault` in `UPGRADES_IN_ORDER`). `pqFalconHeight` stays a
separate parameter and is read relative to PQREADY.

- **Options for the ID.** (1) A fresh ID, `0x50515231`. (2) Reuse an ID the Rust crates already
  know (the prototype borrowed the slow profile's Vault ID to get past F1). (3) Give PQREADY a
  network-specific alias of the Vault ID.
- **Trade-offs.** (1) needs the crate change first (F1) and a collision check. (2) and (3) avoid
  the crate change and make two upgrades indistinguishable to a signer, which defeats a real
  slot; the ycash6 map says the borrowed ID "must not be the real ID" and recommends against an
  alias (§3, §7).
- **Reason.** A real slot (PQ-D9, decided) needs an ID of its own. `0x50515231` is the value the
  prototype's first build used; it is ASCII "PQR1".
- **Still to check (N-0 acceptance, §15).** That it collides with no Zcash or Ycash branch ID, no
  network magic and none of the shadow IDs (Y6-T0), and with no branch ID of another Zcash-family
  chain. The check has not been run.
- **What would reverse it.** A collision; or PQ-D9 being reversed to shape 1 everywhere
  (§7.5), in which case no ID is ever in force and the choice is cosmetic.

**F1 as an ordering constraint.** With an ID unknown to Rust, `getblocktemplate` fails at the
first PQREADY-only height ("Unknown consensus branch ID"): the coinbase builder and the history
tree both convert the ID through the crate. So the crate work packages come first: `librustzcash6`
and `zakura-common-ycash` know the ID, the node lines re-pin, and only then can a PQREADY-only
block be built or tested. The same holds for wallets that sign through `librustzcash6` (yew,
yewd, x402-ycash `light/`). §8.0 states the order.

**Effect on `librustzcash6`** (inventory §5; Y6-T0): `NetworkUpgrade::PqReady`, `BranchId::PqReady`
and the slow twin, the ID conversions both ways, the height range chained before Vault, v4 only
(no Orchard, v5 not valid), the V1 history-leaf arm, test heights (mainnet none, the fast testnet
510,400). `LocalNetwork` gains a `pqready` field, so **every consumer that builds a
`LocalNetwork` literal stops compiling at the re-pin**. Inferred, to check (V-12): that an empty
height range for PQREADY at a shared height is not treated as an error.

**Effect on the common fork** (kogany map §2b; KG-T1, KG-T2): the same enum, ID and arms (rows
Z1..Z11), a `LocalNetwork` field (row Z10), the per-opcode script flag (rows Z12..Z18), and one
existing test that asserts `Vault == Canopy + 1` and breaks on the insert (row Z9). With the
`ycash` feature off the crates must still equal upstream's. kogany's pin is one commit behind
the common fork's tip, so the re-pin also picks up a dependency bump (kogany map §0).

**Order differs by line and that is known.** ycash6 and `librustzcash6` order the Ycash upgrades
after NU6.2; kogany orders them between Canopy and NU5 (kogany map §4 item 1; kogany plan
decision "Vault between Canopy and Nu5"). PQREADY goes directly before Vault in both.

### 5.2 Regtest convenience (PQ-D23, proposed)

**Proposal.** On regtest, a schedule that sets Vault and not PQREADY means PQREADY at Vault's
height. On every other network it is refused at start.

- **Options.** (1) The proposal. (2) Refuse everywhere: every harness passes the PQREADY height.
  (3) Imply everywhere.
- **Trade-offs.** (1) keeps the harness entry points of 11 repositories unchanged (inventory §13,
  about 40 files, plus the functional scripts that activate through them) and keeps recorded
  regtest chains valid; a regtest schedule can then be written in two ways. (2) is the strictest
  and touches every file in inventory §13 for no change in what they test. (3) would let a public
  network's configuration omit a consensus height silently.
- **Reason.** The cost of (2) is spread across every repository and buys nothing on regtest; the
  refusal elsewhere keeps public schedules explicit.
- **Cross-line note.** On kogany "set at the same height" and "unset" are the same thing inside
  the schedule map (one upgrade per height, §4.1.2), and its fallback helper gives the implied
  meaning on every network by construction (kogany map §4 item 3). The refusal for non-regtest
  networks must therefore be made where the configuration is read, before the collapse; and the
  built-in fast testnet, where PQREADY has no entry of its own on kogany and an explicit 510,400
  on the C++ lines, must be the same schedule on all three (N-0, V-6).
- **What would reverse it.** A regtest or devnet split between lines caused by the two spellings;
  then option 2.

### 5.3 Schedule rules (PQ-D25, proposed)

Each is a start-up refusal with a test, the same on all three lines:

1. PQREADY requires Sapling at or below its height and excludes NU5 and later, as Vault does
   today: `OP_CHECKPQSIG` is defined over the v4 (ZIP-243) sighash only.
2. **The v4-only rule (quantum spec R-A3) starts at PQREADY.** Today a non-v4 transaction is
   refused only under Vault. If the rule were left there, `OP_CHECKPQSIG` would be reachable on a
   PQREADY-only height from a transaction format its sighash was not defined over (ycash6 map
   §2.2, risk 5). kogany and both crate forks refuse v5 under PQREADY the same way (row K38,
   rows Z7, Z11; inventory §5).
3. Vault requires PQREADY at or below its height (regtest: PQ-D23).
4. Yugen requires Vault at or below its height (unchanged).
5. PQREADY does not back-fill NU5..NU6.2 on `-nuparams`, as Vault and Yugen do not.
6. **Two activation heights are either equal or far enough apart (F3).** The wallet caps a
   transaction's expiry below the next activation height and the mempool refuses a transaction
   within three blocks of its expiry, so two activations N blocks apart leave N − 3 usable
   blocks for wallet-built transactions; with a one-block gap the wallet cannot send in the
   PQREADY epoch at all. The minimum gap for a public network is set in the specification (S-1);
   inputs are the three-block expiry window and the 1,728-block peer-preference window the ycash6
   map cites. Regtest may use any gap.

- **Options for rule 2.** Move R-A3 to PQREADY (proposed); or leave it at Vault and rely on
  rule 1's schedule check alone. The second leaves a rule incomplete on a PQREADY-only node and
  saves two lines.
- **What would reverse rule 6's form.** A decision that no network ever uses distinct heights.

### 5.4 Peer protocol version (PQ-D26, decided)

Each upgrade slot carries a minimum peer protocol version that disconnects older peers once it is
the current epoch. Vault and Yugen both use 270200. **Decided (the lead architect, 2026-12-12):**
PQREADY uses 270200 too, and the version is raised when the step 2 height is set, in the release
that sets it, on all three lines (kogany takes ycashd's value, row K62). A node that cannot follow
step 2 is then disconnected at the step, not before. Not run on any line yet (V-14).

## 6. Requirements

| # | Requirement |
|---|---|
| R-1 | With only PQREADY active, every vault act, every set opcode, every `YED` module rule and every Yugen transaction is refused exactly as before any of them existed |
| R-2 | The post-quantum rules under PQREADY are byte-for-byte the rules that ride `UPGRADE_VAULT` today. A signature valid there is valid here and the reverse, apart from the branch ID it commits to |
| R-3 | Coinbase step 1 and step 2 are as the decision record states them. Step 2 has its own height, unset on every public network until its gates pass |
| R-13 | **The mining rule and its grace period.** The end rule is that a coinbase may pay only post-quantum addresses. Step 1 (at its own height: PQREADY's on a network that activates PQREADY in the future, above the tip on a chain where Vault is already active) allows it and exempts it from forced shielding; step 2 (a separately set, later height) requires it; the span between is the grace period. The two heights are separate consensus parameters per network, and a network with no step 2 height never enforces step 2. On every existing testnet, the fast testnet above all, the step 2 height is set above the chain's tip, so every block already mined (legacy, Sapling and post-quantum coinbase, and post-quantum coinbase that was shielded under the old rule) stays valid and the chain validates from genesis with a reindex on all three node lines. Step 1 only loosens a rule and invalidates no past block (PQ-D22) |
| R-4 | The coinbase rule calls one registry predicate and one list of eligible shapes. The predicate is the same on all three node lines |
| R-5 | With PQREADY, VAULT and YUGEN all active, the chain accepts and refuses the same blocks as `upgrade/yugen` does today, except for the differences this plan names (coinbase steps, Sapling withdraw-only, "not armed") |
| R-6 | No coin is stranded by the combination of the coinbase rules and Sapling withdraw-only: on every network the withdraw-only height is at or above the step 2 height, and from step 2 no coinbase coin needs a shielded hop (PQ-D13) |
| R-16 | At step 2 every value-carrying coinbase output is post-quantum, with no exceptions: the miner payout, any prover fee payout that is a coinbase output, any development-fund payment (PQ-D11, PQ-D12) |
| R-7 | One change on every node line: ycash-dd, ycash6 and kogany, with `librustzcash6` and the common fork in the same change set where they implement the layer (§9) |
| R-8 | Every consensus change passes the consensus review gate (§9) |
| R-9 | A miner who finds a block is rewarded in full, at any address kind valid at that height. No rule in this plan lets a pool pay less |
| R-10 | Clients reach the node only through the interfaces AGENTS.md rule 2 names. PQREADY adds no private interface |
| R-11 | The smallest consensus footprint that meets R-1..R-6: an existing template before an opcode, an opcode before a transaction field, no new state where existing state answers the question. What was given up is recorded |
| R-12 | No activation height on mainnet is set by this plan. On the fast testnet PQREADY is 510,400 (PQ-D9: it records where that chain already is and activates nothing new there), and the step 1, step 2 and Sapling-withdraw-only heights are staged above its tip (PQ-D29) |
| R-14 | Every signer follows the node's next-block branch ID (`getblockchaininfo.consensus.nextblock`, or `nextBlockBranchId` from lightwalletd) and never a compiled constant (F4) |
| R-15 | The three node lines report the same schedule for the same network: the same branch ID in force at every height and the same `upgrades` listing (PQ-D27) |

## 7. The activation shape (PQ-D9, decided)

**Decided by the lead architect, 2026-12-12** (proposed by the lead agent the same day). Build PQREADY as a real
slot: its own branch ID, its own height, its own script flag, its own start-up rules. Mainnet may
then activate the three upgrades one after the other. On the existing fast testnet, set the
PQREADY height to 510,400, the recorded Vault height. No testnet is reset or re-mined.

### 7.1 Options

| Option | What it is |
|---|---|
| **Shape 1 everywhere** | PQREADY and VAULT always share a height. PQREADY's ID is never in force on any network |
| **Shape 2 everywhere** | Three distinct heights on every network. The fast testnet is reset or replaced |
| **Decided: a real slot in the code, shape 1 on the existing fast testnet** | The code supports both shapes. Mainnet's heights are set later by the gate-passing release and may differ. The fast testnet takes the only height that keeps its chain. The slow and legacy profiles and mainnet have no Vault height and are free |

### 7.2 Evidence

All from the ycash6 regtest prototype (ycash6 map §5; two nodes; logs under
`reports/pqready-split-ycash6-logs-2026-12-12/`), unless another report is named.

- **Q1, same height: passed.** A chain mined by the unchanged binary with Vault alone at 200 (a
  set, three vaults, a post-quantum owner spend, a `TX_PQPKH` payment and spend) was restarted on
  the prototype with PQREADY and Vault both at 200 and reindexed from genesis. Every block hash
  from 0 to the tip, the UTXO set hash, and the vault and set listings were compared and are
  identical. New transactions signed for the Vault ID verify. The ID in force from 200 is Vault's;
  the PQREADY ID is in force at no height, and a spend signed for it is refused. Two more runs:
  with Yugen activated later (same result; empty blocks only), and with both slots at 200 from
  genesis (passes).
- **Q2, one after the other: works on a new chain only.** PQREADY at h and Vault at h+10 and at
  h+1 activate correctly; each epoch signs under its own ID and a signature for the neighbouring
  epoch is refused at each boundary; post-quantum spends, address creation and wallet sends work
  from h; the set opcodes are bad opcodes until Vault; a reindex of the two-epoch chain ends at
  the same tip.
- **F1.** No block can be built in a PQREADY-only epoch unless the Rust crates know the new ID
  (§5.1).
- **F2.** A chain that already has Vault cannot take PQREADY at a lower height: the reindex stops
  one block after the PQREADY height, because that block commits to the previous epoch's history
  tree. For the fast testnet (Vault 510,400, Yugen 513,488) only PQREADY = 510,400 keeps the
  chain. The kogany map reaches the same conclusion from the code (§3b, inferred, not run), and
  the inventory from the signing rule (§1, inference).
- **F3.** One-block gaps: the wallet could not send in a one-block PQREADY epoch
  (`tx-expiring-soon`); raw transactions with no expiry were accepted (§5.3 rule 6).
- **F4.** Between h and Vault a post-quantum spend signed for the Vault ID is refused, so every
  signer must follow the node's next-block ID (R-14). The inventory read the clients: yewd,
  hawkeye and the x402-ycash TypeScript and Python paths already do; the YEW core hard-codes the
  Vault ID in five builders; x402-ycash `light/` and yew need the `librustzcash6` re-pin
  (inventory §6..§10).

### 7.3 Still unverified

| What | Why it matters | Task |
|---|---|---|
| The real fast-testnet chain. Q1 was shown on regtest, not by syncing testnet data | The decision rests on that chain staying valid | T-5, V-1 |
| Yugen transactions. The Yugen run mined empty blocks, with a verifier binary older than the tip's pins | The fast testnet has Yugen transactions since 513,488 | V-2 |
| kogany's one-block epoch, and a new history-tree epoch in general. Inferred from the code; nothing was built or run on kogany | Shape 2 on a network with all three lines | V-3 |
| Falcon spends, `TX_PQCHANNEL` spends and any YED transaction under the split | The prototype used SLH-DSA and `TX_PQPKH` only | V-10 |
| The existing unit and functional suites against the split | Only the two prototype scripts ran | V-11 |
| Peer behaviour across the new boundary | Read, not run | V-14 |

### 7.4 The criteria of revision 1, answered

| # | Criterion | Answer |
|---|---|---|
| 1 | Are the existing testnet chains still valid block for block under shape 1? | Yes on regtest (Q1). On the fast testnet: expected by all three reports, not yet run (T-5). The slow and legacy profiles have no Vault height, so the question does not arise there |
| 2 | Does shape 1 leave a PQREADY-only rule untested on a public network? | Yes on the fast testnet: the PQREADY-only epoch is never seen there. Regtest and the devnet cover it (T-1, T-2); the slow profile or a new network can show it in public later. This is what the decision gives up |
| 3 | What does each shape cost operators and users? | Shape 1 on the fast testnet: no reset, no resync, no new snapshot bundle; no client release is needed to keep signing (inventory §3 item 1). Shape 2 there: a reset or a new network. Under both, the coinbase rule costs the same (inventory §3 item 6) |
| 4 | Which shape matches mainnet? | The decision lets mainnet take distinct heights. A lead architect decision at height-setting time (G-4) |
| 5 | Can clients tell the upgrades apart at one shared height? | They do not need to: nothing is signed under the PQREADY ID there. ycashd lists both entries in `upgrades`; kogany omits a collapsed one. The lines must agree (PQ-D27, V-6) |
| 6 | Does kogany allow two upgrades at one height? | Not as two entries: its schedule holds one upgrade per height. It needs the fallback helper (kogany map §1, rows K5, K7, K20), as Vault collapsed into Yugen has today |
| 7 | Where does the step 2 height sit? | The number is open (PQ-D10); its order is decided: never above the Sapling-withdraw-only height (§4.3) |

### 7.5 Trade-offs, reason, and what would reverse it

- **Given up:** a public PQREADY-only epoch on the fast testnet; and the simplicity of "one
  height, no new ID" (a `librustzcash6` change, a common fork change, re-pins and client releases
  are needed before any network uses distinct heights).
- **Reason:** it is the only option that keeps the fast-testnet chain (F2) and still lets mainnet
  review and activate post-quantum signatures without the vault primitive, which is the goal (§1).
- **Reversed if:** T-5 fails on the real chain on any line (then the fast testnet's migration is
  redesigned before anything else); V-3 shows kogany cannot run a separate PQREADY epoch (then
  shape 1 everywhere until it can); or the lead architect decides mainnet will always activate
  PQREADY and VAULT together (then shape 1 everywhere, PQ-D14's ID is never in force, and the
  crate changes lose their urgency but stay correct).

**The two coinbase heights are a separate matter** (PQ-D22): always two parameters per network.
On the fast testnet PQREADY's height is in the past, so step 1 gets a height above the tip there,
as do step 2 and Sapling withdraw-only when they are set (§4.3)
(ycash6 map §4e, risk 3; kogany map §6 risk 2): a relaxation applying from a past height would
fork off binaries already running on that network at the first exempt spend.

## 8. Work packages

Acceptance criteria are what a reviewer checks. Work packages carry no size, effort or date. Each chunk
names the report tasks it absorbs, so a reviewer can trace it back.

### 8.0 Dependency order

```
D-0 (PQ-D9, PQ-D14, PQ-D23..PQ-D25 decided)
  └─ N-0 shared constants record
       └─ N-1a crates know the ID (librustzcash6, zakura-common-ycash)      ← F1
            └─ re-pins (ycash6 Cargo.toml, kogany [patch.crates-io])
                 └─ N-1b slot, walk, schedule rules (all three node lines)
                      └─ N-2 gating split
                           ├─ N-8 chain parameters, release tooling ── T-5 ── X-1
                           ├─ N-3 step 1   (needs PQ-D18)
                           │    └─ N-7 wallet and mining RPCs
                           │         └─ N-4 step 2   (needs V-4, PQ payout addresses for miner, provers, fund)
                           ├─ N-5 VAULT      (needs PQ-D19)
                           └─ N-6 YUGEN      (needs N-4, M-4, V-4: withdraw-only is ordered after step 2)
C-1 signers: after N-1a (the librustzcash6 re-pin).  C-1 yolo: after N-7's contract change.
T-1 runs with every N chunk.  W-2 follows the decisions, not the code.
```

Wave 1 (in progress) is N-1 and N-2 on ycash6 with `librustzcash6` and on kogany with the common
fork. ycash-dd takes the same chunks from the ycash6 change through `docs/mapping.md` §19 and
inventory §4; no chunk is done until all three lines carry it (§9).

### M. Maps

- **M-1 ycash6 map, M-2 kogany map, M-3 clients inventory.** Done.
  *Acceptance (met, with the limits each report states in its "not verified" section):* each
  report lists, with `file:line` at a named commit, every place that reads the Vault or Yugen
  upgrade, classified; names every dependency that crosses a new boundary; and states what it did
  not establish.
- **M-4 Map of Sapling withdraw-only on ycash6**. Y6-T10 says the rule was "not mapped in
  this phase"; the kogany map placed it for kogany (§3d).
  *Acceptance:* the site of the rule on ycash6, its reject reason, the mempool and miner sites,
  and the tests it touches, each with `file:line`; the same statement checked against kogany's
  placement; feeds N-6.

  **Done 2026-12-13.** Written after the code, as the lead architect agreed (the order waiver in
  [the decision record](decision-sapling-withdraw-only-2026-12-13.md)). ycash6 citations are at #227's head
  `5734790ee` (branch `pq/sapling-withdraw-only`, base `upgrade/pqready` `6767548ec`). kogany citations are
  at `900a811c2` on its local branch `pq/sapling-withdraw-only`, work in progress with no pull request
  yet, so its line numbers may still move; what it does not have yet is marked **owed**.

  | Site | ycash6 (#227, `5734790ee`) | kogany (`900a811c2`, in progress) |
  |---|---|---|
  | Parameter W | `src/consensus/params.h:274-284` (`nSaplingWithdrawOnlyHeight`, unset on every network until a release sets it); regtest setter `src/chainparams.cpp:1091-1092`, `:1313-1315`, `src/chainparams.h:263-267` | `crates/zakura-chain/src/parameters/ycash.rs:62-65` (`SAPLING_WITHDRAW_ONLY: None` on mainnet); `parameters/network/testnet.rs:878`, `:2481`; `parameters/network_upgrade.rs:673` |
  | Predicate | `src/main.cpp:893-897` `IsSaplingWithdrawOnlyActive`, declared `src/main.h:572-577` | `parameters/network_upgrade.rs:687` `is_sapling_withdraw_only_active` |
  | The rule | `src/main.cpp:1309-1319`, top level of `ContextualCheckTransaction`: `GetValueBalanceSapling() < 0` at h ≥ W is invalid | `crates/zakura-consensus/src/transaction/check.rs:367-410` (`sapling_withdraw_only`, `sapling_withdraw_only_at`, the test at `:404`), called at `transaction.rs:584-588` beside the Sprout and Orchard pool checks, where the kogany map placed it (§3d); keyed on W, not on "Yugen is active" |
  | Reject reason, DoS | `bad-txns-sapling-withdraw-only`, `REJECT_INVALID`, `dosLevelConstricting` (100 in a block, 10 in the mempool), `src/main.cpp:1315-1318` | `crates/zakura-consensus/src/error.rs:199-205` (`SaplingWithdrawOnly`), metric `:618`, score 10 `:777-779`; ycashd string in `crates/zakura-rpc/src/methods/types/ycash_reject.rs:282-283` |
  | Block path | `ContextualCheckBlock` checks every transaction, coinbase included, at the block's height, `src/main.cpp:6576` | the same verifier with `req.height()` = the block's height |
  | Mempool admission | `AcceptToMemoryPool` at the next height, `src/main.cpp:2114`; the Yugen bundler pre-check, `src/rpc/yugen.cpp:560` | the same verifier with `req.height()` = the next block's height; peer cooldown `crates/zakurad/src/components/mempool.rs:403-406` |
  | Mempool at W | `ConnectTip` drops deposits when the block before W connects, `src/main.cpp:5220-5224`; `CTxMemPool::removeSaplingDeposits` (with descendants, a log line that is always on), `src/txmempool.cpp:979-1004`, `txmempool.h:514`; reorg forward across W, `removeForReorg`, `txmempool.cpp:710-714` | `crates/zakurad/src/components/mempool/storage.rs:1380-1431` `remove_sapling_deposits` (with descendants), called at block commit, `mempool.rs:1440-1446`; a reorg re-verifies every transaction at the new tip |
  | Miner | no check of its own: the template is built from the mempool, which the boundary removal cleans (the comment at `src/main.cpp:5220-5221` says the template is not re-checked per transaction) | the same: the template draws from the cleaned mempool |
  | Start-up order | `src/init.cpp:1743-1779`: `-saplingwithdrawonlyheight` regtest-only; W without step 2, W below step 2, W without Yugen, W below Yugen refused; W = step 2 and W = Yugen allowed; help `:585` | `parameters/network/testnet.rs:730-742` `check_sapling_withdraw_only_schedule_of`; compiled heights checked at build time, `ycash.rs:262-269`; regtest-only setting, `crates/zakura-network/src/config.rs:1636-1642`, carried into the regtest heights `:1241-1242` |
  | Changed-height guard | `src/init.cpp:2622-2657` with `src/txdb.cpp:814-819`, `txdb.h:146-149`: a changed or unrecorded W with the chain at or above it refuses and names `-reindex` | `crates/zakura-state/src/service/pq_coinbase_guard.rs:36-68` (the heights record gains W); errors `crates/zakura-state/src/error.rs:350-388` (delete the state cache and sync again) |
  | RPC | `getblockchaininfo.saplingWithdrawOnly {height, nextblock}`, only where W is set, `src/rpc/blockchain.cpp:1707`, `:1773-1779`; `rpcversion` stays 14 | `crates/zakura-rpc/src/methods.rs:2735`, `:6218-6245` |
  | Wallet refusals, before any proof | `SaplingWithdrawOnlyRefusal` and its message, `src/wallet/wallet_tx_builder.cpp:1347-1361`, applied in `ApproveAndBuild` `:1383-1384`; change steered out of Sapling where the Sapling notes spent do not cover it, `:354-399`, `:459-464`; `z_sendmany` at the call, `src/wallet/rpcwallet.cpp:7766-7781`; Yugen to Sapling at the call `:7547-7549`, and the rethrow naming the hop address `:7450-7462`; post-quantum coinbase shielded into Sapling `:8135-8136`; `z_shieldcoinbase` `:8289-8297`; `z_mergetoaddress` `:8933-8934`; `yed_redeem`, `yed_claim` (also when its pending claim completes) and `yed_withdrawbond`, `src/rpc/yellowbackwallet.cpp:663-697`, `:1097`, `:1199`, `:1446`; the Sprout-to-Sapling migration stops, `src/wallet/wallet.cpp:2377-2393` | kogany has no node wallet; the wallet side is yewd's (`yew/yewd`), **owed** with the client follow-up (§15 RC-16) |
  | Shared vectors | `src/test/data/sapling_withdraw_only_vectors.json` (seven cases, verdicts at heights 19, 20, 21 with W = 20), checked by the gtest `SharedVectors` | pinned byte for byte at `testdata/yellowback/sapling_withdraw_only_vectors.json` (`testdata/yellowback/PIN`), replayed by `check/sapling_withdraw_only_tests.rs:59` |
  | Unit tests | `src/gtest/test_sapling_withdraw_only.cpp:127-329` (DoS 100 and 10, below W and with no W, withdrawals and transfers, the predicate, mempool removal with a child, the sign boundary, the shared vectors); `src/Makefile.gtest.include:47`, `:119-120` | `check/sapling_withdraw_only_tests.rs` (the sign boundary `:157`, the mempool score `:202`, no height on the built-in networks `:212`, keyed on the height alone `:239`); `parameters/sapling_withdraw_only_tests.rs`; `crates/zakura-network/src/config/tests/vectors.rs`; `mempool/storage/tests/vectors.rs`; `crates/zakura-rpc/src/methods/tests/vectors.rs` |
  | Functional tests | `qa/rpc-tests/sapling_withdraw_only.py` (the boundary in both mempools, mempool and block refusal, the wallet refusals, Sapling to Sapling, to transparent with a Sapling change note and to post-quantum, the stranding test: a legacy coinbase coin from before step 2 spent to transparent after W, bundled deposits into Yugen after W, a reorg across W); `qa/rpc-tests/sapling_withdraw_only_heights.py` (the start-up refusals and the guard); registered `qa/pull-tester/rpc-tests.py:356-357`, nightly tier `.github/workflows/yellowback-tests.yml:208`, `:2116` | `crates/kogany-rpc/qa/sapling_withdraw_only_mixed.py` (a mixed ycashd and koganyd run), in progress; the stranding test on kogany is **owed** |
  | Contract | `doc/yugen-node.md:1246-1415` "Sapling withdraw-only": the cross-line contract `:1264`, operators and releases `:1389` | `docs/kogany.md` and `testdata/yellowback/CHECKLIST.md` in the branch |

  **Checked against kogany's placement.** The kogany map placed one check beside the Sprout one,
  keyed on "Yugen is active" (§3d). The branch places it there, keyed on W alone as PQ-D13
  requires, with the same reject string, the same mempool score and the same start-up refusals,
  and it replays ycash6's vectors. **Owed on kogany** before N-6 is ticked there: the pull
  request and its reviews, the stranding test, the mixed run, and yewd's wallet refusals (a
  client item).

### S. Specification

- **S-1 PQREADY specification**. The rules that move, the two coinbase steps at byte
  level, the registry predicate, the schedule rules of §5.3 with the minimum gap, the reject
  reasons, the test vector list.
  *Acceptance:* every open question of the coinbase record §8 is either answered by a decision
  or marked as blocking a named chunk; the four-part check and the in-tier ladder answer are in
  the document; `make spec` (or the line's generator) carries it into the node trees; two
  independent reviews.

### B. Branches

- **B-1 Cut `upgrade/pqready`**. From `upgrade/yugen` in each repository that has one;
  ycash-dd from `origin/upgrade/vault` (PQ-D15, proposed). Local branches exist, unpushed, in
  ycash6 (`f1585c409`), kogany (`0fd9a4e87`) and `zakura-common-ycash` (`2747b184`). By PQ-D21
  nothing is pushed until the slot work (N-1, N-2) has two reviews and passing tests.
  *Acceptance:* the branch exists in each repository that needs a change, at a recorded commit;
  `repos.yaml` and `make status` are changed only when the lead architect moves the branches of
  record (W-1); `upgrade/vault` and `upgrade/yugen` are untouched.

### N. Node lines: ycash-dd, ycash6, kogany + zakura-common-ycash, librustzcash6

Each N chunk is one change set across the lines (§9). For this plan ycash6 is the mapped and
prototyped line; ycash-dd follows it through `docs/mapping.md` §19 and kogany through §24.

- **N-0 Shared constants record**. Absorbs KG-T0, the allocation half of Y6-T0 and the
  decision in Y6-T2.
  One written record, agreed before code on a second line: the PQREADY branch ID and the slow
  profile's; the upgrade's name in configuration and RPC (the prototype printed `PQReady`); its
  minimum peer protocol version (PQ-D26); the PQ script flag bit (the prototype used bit 13; the
  common fork takes the bit the C++ lines pick); the regtest rule (PQ-D23) and the `-nuparams`
  back-fill position; the names of the step 1, step 2 and Sapling-withdraw-only height parameters (the ycash6 map
  suggests `nPQCoinbaseOnlyHeight` for step 2); the reject strings of the three new rules (step
  1, step 2, withdraw-only); what `upgrades` lists at a shared height (PQ-D27).
  *Acceptance:* the record exists in this directory; the ID passes the collision check of §5.1;
  each value is cited by the PRs that implement it on each line; no line picks a value alone.

- **N-1 The slot**. Absorbs Y6-T0 (crate half), Y6-T1, Y6-T2; KG-T1, KG-T3, KG-T5; inventory §4 rows
  for `params.h`, `upgrades.cpp`, `upgrades.h`, `init.cpp`, and §5.
  - *N-1a crates.* `librustzcash6` and `zakura-common-ycash`: the upgrade, the ID, v4 only, the
    history-leaf arm, the `LocalNetwork` field. Then the pins in `ycash6/Cargo.toml` and kogany's
    `[patch.crates-io]`.
  - *N-1b node lines.* The enum slot and its info entry; the previous-epoch walk handles the slot
    and skips a lower slot at the same height (so a Canopy-signed transaction at a shared
    boundary is still refused as `old-consensus-branch-id`, ycash6 map §4b); the schedule rules
    of §5.3; on kogany the two helpers with the fallback, the configuration field, the
    back-fill, the ordered chain so that Vault wins a shared height, and the mechanical match
    arms.
  *Acceptance:* the crates' branch-ID tests pass with the new ID, and with the `ycash` feature
  off the common fork's crates equal upstream's; a regtest block is mined in a PQREADY-only
  epoch with the real ID and its history-tree commitment checks out; `getblockchaininfo` reports
  the upgrade on all three lines with the same ID; unit tests pin PQREADY directly before Vault
  and Yugen directly after it, and the previous-epoch ID for separate and for equal heights; each
  refused schedule of §5.3 has a start-up test; a configuration that names only Vault behaves as
  before on regtest and is refused elsewhere; on the fast testnet the branch ID at every height
  equals today's on every line; a regtest chain with PQREADY at h and Vault at h+1 syncs between
  two kogany nodes (V-3) and between ycashd and koganyd; a guard forbids ordinal comparisons
  against the new upgrade on kogany; no public network gains a height except as §6 R-12 states;
  consensus review gate.

- **N-2 The gating split**. Absorbs Y6-T3, Y6-T4, Y6-T6; KG-T2, KG-T4; inventory §4
  rows for `interpreter.h`, `interpreter.cpp`, `main.cpp` flags, policy, wallet RPC gates and the
  orphan limit.
  `SCRIPT_VERIFY_PQ` gates `OP_CHECKPQSIG` alone; the Vault flag gates the set opcodes alone; the
  Falcon flag is set beside the PQ flag; the helper returns the union by height; every hand-built
  flag set classed BOTH gains the PQ flag (the YED transaction builder's above all: if it is
  missed, vault owner spends fail to sign, ycash6 map risk 4); the v4-only rule and the
  Falcon-boundary mempool recheck run from PQREADY; standardness, the larger scriptSig bound, the
  larger orphan limit, the three wallet gates and their messages, and `getcoinbasetemplatefor`'s
  `pq` gate test PQREADY; on kogany the relay policy's single bool is split in two (row K43,
  after V-9).
  *Acceptance:* R-1 and R-2 hold in tests; `OP_CHECKPQSIG` is a bad opcode under the Vault flag
  alone and the set opcodes are bad opcodes under the PQ flag alone, on the C++ lines and in the
  common fork; with neither flag all three are bad opcodes as upstream; the post-quantum script,
  channel and signature-cache unit tests pass with PQREADY active and Vault not; the vault,
  template, vector and YED builder tests pass with both, and the golden vectors are unchanged; a
  v5 transaction is refused at a PQREADY-only height; the Falcon eviction test passes on a
  PQREADY-only schedule; between PQREADY and Vault a `TX_PQPKH` and a `TX_PQCHANNEL` spend
  verify and relay, each scheme (V-10), while a vault template, a set opcode,
  `OP_CHECKSEQUENCEVERIFY` and a relayable act do not; from Vault everything behaves as today;
  no line under `src/script/` changes beyond the gate (rule 7); consensus review gate.

- **N-3 Coinbase step 1**. Absorbs the consensus half of Y6-T5; KG-T6.
  One predicate, beside the rule, that decodes the scheme number and asks the scheme registry
  (not the two opcode literals every existing matcher writes; ycash6 map §4e, kogany map §3c);
  the exemption, per input, in the coinbase branch of the input check (ycash6 `CheckTxInputs`;
  kogany `coinbase_spend_restriction` and `transparent_coinbase_spend`); the step 1 height
  parameter (PQ-D22).
  *Acceptance:* on a network with the shielding rule on (regtest must turn it on: it is off by
  default on both lines), a mature post-quantum coinbase coin spends to a transparent output
  from the step 1 height and not before, each scheme; a legacy coinbase coin still cannot; an
  immature one of either kind cannot; a transaction with one legacy and one post-quantum coinbase
  input and a transparent output is refused; a test registers a third scheme in a test build and
  the rule accepts it with no rule change, and a unit test fails if the predicate ever disagrees
  with the registry; a step 1 height below PQREADY's is refused at start-up; a registered scheme
  that is not yet active (Falcon behind a later `pqFalconHeight`, regtest only) is exempt and
  still unspendable until its flag is on, with a test that says so; PQ-D18 is implemented as
  decided; the three lines agree on a shared vector set with the same reject reasons;
  consensus review gate.
  *Reconciled:* KG-T6 and the kogany map's design key the exemption on PQREADY being active;
  Y6-T5 adds the step 1 height. PQ-D22 decides for the height, so kogany's restriction carries
  "step 1 is active at the spend height", not "PQREADY is active".

- **N-4 Coinbase step 2**. Absorbs
  the consensus half of Y6-T7; KG-T7.
  A height parameter that is not an upgrade (no branch ID, no epoch), plumbed like
  `pqFalconHeight`; one check on the coinbase (ycash6: the coinbase section of
  `ContextualCheckTransaction`; kogany: beside `subsidy_is_valid`). No new state. The maps designed
  step 2 with no spend-side branch, under the earlier wording of PQ-D5; the amended rule adds
  one: from the step 2 height the shielding test no longer applies to any coinbase coin
  (PQ-D13). No exception list: the miner payout, record-run prover payouts and fund payments are
  all bound (PQ-D11, PQ-D12).
  *Acceptance:* from the height, a coinbase with a value-carrying legacy output, or with a
  Sapling output, is refused; one with post-quantum outputs and zero-value data outputs is
  accepted; a YED price tag, v1 and v2, still validates after it; a mature legacy coinbase
  coin created below the height cannot be spent to a transparent output at the block before the
  height and can from the height on, on a network with the shielding rule on; a coinbase whose
  record run pays a prover at a legacy or Sapling payee is refused from the height, and so is
  one with a legacy fund output, each with a test (PQ-D11, PQ-D12); payout registration for
  bundlers and provers accepts post-quantum payees before the height and requires them from it; the height is a consensus parameter of its
  own on each network; a network with it unset never enforces step 2, at any height (tested);
  the start-up refusals for the height are as S-1 states them (revision 1 says "at or below
  PQREADY's height is refused"; the kogany map says "at or above PQREADY"; with a step 1 height
  the natural rule is "above the step 1 height": §13 item 9), and V-13 settles whether "not below
  the end of the development-fund mandate" is one of them; the height is unset on every public
  network and the release workflow refuses to guess one; consensus review gate.

- **N-5 VAULT after PQREADY**. The "not armed" part waits for PQ-D19. The 398 VAULTS-class lines on ycash6 and the VAULTS rows on kogany do not
  change. What remains after N-2: the YED module's Falcon mirror and its "equal at every height"
  invariant, restated as "from Vault" with its tests; the vault RPCs' flag set; and "not armed"
  as PQ-D19 decides.
  *Acceptance:* the vault and YED suites pass with PQREADY and VAULT active at one height and at
  separate heights; R-1 holds between the two heights; the YED golden vector is unchanged or its
  change is reviewed as a rule change; `vault_getinfo.branchid` and `yed_getinfo.branchId` still
  report Vault's ID; an unarmed network refuses what PQ-D19 says it refuses; consensus review
  gate.

- **N-6 YUGEN after VAULT** (ycash6 not yet mapped, M-4). Absorbs Y6-T10; KG-T8.
  Yugen's own gates need no edit for the new slot (both maps). The new rule is Sapling
  withdraw-only, keyed on its own height parameter (the kogany map placed it on "Yugen is
  active"; PQ-D13 gives it a height of its own): on kogany one check beside the Sprout one, with a
  new error, its ycashd reject string and a peer-penalty class (kogany map §3d); upstream's form
  is the reference (a non-negative Sapling balance, and no Sapling outputs in a coinbase).
  *Acceptance:* does not open before PQ-D13's decision record is written and M-4 and V-4 are
  done (**waived by the lead architect 2026-12-13 for M-4 and the record**: the ycash6 change was built
  first and both are written after it; V-4 is not covered by the waiver); the Yugen suites pass with all three active; the withdraw-only height is a consensus
  parameter of its own on each network; a schedule with it below the step 2 height, or with it
  set and step 2 unset, is refused at start-up, and so is one with it below the Yugen height or with
  the Yugen height unset (W ≥ Y, decided 2026-12-13); between the Yugen height and the withdraw-only height a Sapling deposit is
  still accepted; from the withdraw-only height a transaction that adds value to Sapling is
  refused with the same reason on both lines, and Sapling spends, withdrawals and
  Sapling-to-Yugen movement pass; the stranding test passes on ycash6 and kogany: a legacy
  coinbase coin created before step 2 is spent to a transparent output after the withdraw-only
  height, on a network with the shielding rule on; consensus review gate. ycash-dd has no Yugen and no part in this chunk.

- **N-7 Mining RPCs and the node wallet**. Absorbs the miner half of Y6-T7, the wallet
  half of Y6-T5, KG-T7's template part, KG-T9; inventory §4 wallet rows.
  The eight wallet and vault-RPC sites that assume one network-wide answer to "must coinbase be
  shielded" take the per-coin test (ycash6 map §4d); `z_shieldcoinbase`, the balance split and
  the refusal texts of the beta3 and beta4 work relax with step 1, and from step 2 the shielding rule binds no coin at all (PQ-D13), which the
  same sites must follow; `-mineraddress`, the built-in
  miner, `generate` and `getblocktemplate` pay a post-quantum address; `getcoinbasetemplatefor`
  refuses a kind the height no longer allows; the node gives a pool a signal for step 2 (§4.4);
  the `rpcversion` step (PQ-D16).
  *Acceptance:* after step 1 a wallet spends a mature post-quantum coinbase coin with an
  ordinary send, and the two wallet functional scripts for post-quantum coinbase are updated and
  pass; a node with a post-quantum `-mineraddress` mines across the step 2 height; after step 2
  a template for a legacy or Sapling miner address is refused with a clear error, never built
  wrong; kogany's own template payout path is read first (V-9) and then held to the same test;
  the contract `docs/plans/beta3/getcoinbasetemplatefor.md` §3.1, §5.1, §7 and §8.1 is amended
  and the RPC contract copies are regenerated; no `yed_*` shape changes without the version step.

- **N-8 Chain parameters and release tooling**. Absorbs Y6-T8; kogany map rows K11,
  K32, T25; inventory §4 (chain parameters, release guard) and §13 (release train).
  Heights per network (mainnet unset; fast testnet PQREADY 510,400, with step 1, step 2 and Sapling withdraw-only
  staged above the tip as PQ-D29 says, compiled into kogany's default testnet parameters and ycashd's fast-testnet
  chain parameters; slow and legacy unset); the protocol-version value, 270200 until the release that sets step 2
  (PQ-D26); the release guard rules
  gain PQREADY (set or unset together with Vault's rules, never above Vault); the ceremony,
  profile and container entry files; the release train's `testnet:` keys and its rule "a Vault
  height needs a PQREADY height at or below it".
  *Acceptance:* the parameter tests pin the heights per profile on each line; the cross-line
  parameter comparison passes, kogany's dump included; the release workflow refuses a tag whose
  heights break the new rules; T-5 passes.

### C. Clients

- **C-1 Clients.** PQ-D9 means clients keep working on the fast testnet with no
  change, and must be ready for distinct heights before any network uses them. So each row's
  work is the inventory's "one after the other" column, and none of it blocks the fast-testnet
  migration except where a row says so.

  | Repository | Work | Source |
  |---|---|---|
  | `librustzcash6` | in N-1a | inventory §5 |
  | yew core, app, web | the PQREADY ID in the tables and the accepted-ID list; the five builders that refuse post-quantum unless the ID is Vault's; the signing rule's second boundary; the re-pin | inventory §6 |
  | yewd | the post-quantum gates keyed to the Vault height get a PQREADY twin; the compiled-height check; the re-pin | inventory §7 |
  | x402-ycash | `light/`: re-pin and `--upgrades pqready`; TypeScript and Python: none | inventory §8 |
  | lightwalletd-dd | no code change; one behaviour to verify (V-7); `rpcversion` window if PQ-D16 steps | inventory §9 |
  | hawkeye | none (it acts only on vaults and signs under the node's next-block ID) | inventory §10 |
  | yolo | step 2: address kinds, the end of the swap path and of Sapling paired jobs, the node signal, sizing, miner guidance, tests | inventory §11 |
  | chain-viz | README text | inventory §12 |
  | yecwallet-dd | labels and texts; a new bundled node | inventory §12 |
  | ycash-infra | the value-pools key, chart values, kogany's activation map and its fail check; miner recipes at step 2 | inventory §12 |
  | yb-calibration | none; one vendored constant if its devnet ever runs a PQREADY-only epoch | inventory §12 |
  | the explorer (Inzyght fork) | none | inventory §12 |
  | kogany-site, ycash-team-site | text, after the plans change; dated announcements are added to, not rewritten | inventory §12 |
  | ycash-ops | none | inventory §12 |
  | workspace tooling and the release train | in N-8 and T-2 | inventory §13 |
  | wyec | not read by the inventory; nothing in it is a node dependency (AGENTS.md rule 2) | inventory §15 |

  *Acceptance, common to all:* each client signs or verifies for the branch ID the node reports
  for the next block (R-14); accepts the new `rpcversion` if there is one; is tested against
  each node line on a separate-heights regtest and on the fast testnet; reaches the node only
  through its documented interface (R-10).
  *Acceptance, pool (yolo):* pays a post-quantum miner in full under step 1; under step 2
  refuses a miner whose payout kind is no longer valid, at authorization or with the node's
  error, with a message that says why; its stock-coinbase checks accept a post-quantum first
  output; needs no node change beyond the signal N-7 adds; V-8 is done.
  *Acceptance, wallets:* show a post-quantum coinbase coin as spendable after maturity under
  step 1, and not before (the inventory infers YEW would show an immature reward as spendable);
  never offer a miner a payout address kind that step 2 has ended.

  **Tracked note, unrelated to the split but found by it** (inventory §6): the YEW core's
  accepted-ID list and its five Vault-ID gates have no Yugen ID, so the phone app and the web
  wallet cannot send once Yugen is active. yewd does not have the gap. It is not a PQREADY task;
  it is recorded here so that it is not lost, and it belongs to the YEW backlog.

### V. Verification tasks

Each settles a statement a report marks inferred, unverified or in conflict. None is chosen
silently; the chunk named in "Blocks" does not close before it.

| # | What to settle | Why (source) | Acceptance | Blocks |
|---|---|---|---|---|
| V-1 | The real fast-testnet chain validates under PQREADY = 510,400 | Q1 ran on regtest only (ycash6 map §9) | T-5 passes on all three lines | X-1, PQ-D9 |
| V-2 | Yugen transactions under the three-slot schedule | The Yugen run had empty blocks and an older verifier (ycash6 map §3, §9) | A regtest chain with deposits and Yugen transfers, mined by the unchanged binary, reindexes to the same tip and state under the split, with the tip's verifier | N-6, X-1 |
| V-3 | kogany's one-block epoch and new history-tree epoch | Inferred, not run (kogany map §3b, §7) | PQREADY at h, Vault at h+1 and at h+10 on kogany regtest: blocks build, sync, and survive a restart; the block commitments match ycashd's on the same chain | N-1 |
| V-4 | Are prover payouts coinbase outputs, and how are payees registered, on each line. **Scope is decided (PQ-D11); this sizes the work** | The kogany map says coinbase outputs, unrestricted; the ycash6 map did not read the record run; the coinbase record cites the Yugen node document | The record run and payee registration read on ycash6 and kogany with `file:line`; one statement both lines agree on; the list of changes needed for post-quantum payees; the same for "fee payees are not coinbase outputs" on kogany | N-4, N-6 |
| V-5 | Does a Yugen leaf deposit accept a coinbase coin under the shielding rule. **No longer decides anything** (PQ-D13 removes the dependency); kept so the documented path is either tested or its claim corrected | The node document says yes; no test exists; kogany did not read it (kogany map §3d, §7) | A regtest test on ycash6 and kogany with the shielding rule on, or the document corrected | nothing |
| V-6 | `getblockchaininfo.upgrades` at a shared height, and the fast-testnet schedule, on all three lines | ycashd lists both entries (Q1 log); kogany omits a collapsed upgrade; the kogany map did not check ycashd (kogany map §3e, §4 item 2) | The outputs compared on one regtest schedule and on the fast testnet; a decision for PQ-D27; clients that read `upgrades` by ID checked against it | N-0, N-1 |
| V-7 | What a node in a PQREADY-only epoch answers to `yed_getinfo` | lightwalletd registers the service that carries the next-block ID only when the node answers it; x402 reads the Falcon height from it (inventory §3 item 3, §8, §9) | The answer on each line; if it is an error, light clients get the next-block ID and the Falcon height another way, by a decision | C-1 |
| V-8 | yolo's fixed `--payout` path accepts a post-quantum script today | Marked "not verified" (inventory §11) | A regtest run | C-1 |
| V-9 | The kogany rows marked inferred: `kind.is_pq()` (K43), `PoolClass` (K54), Z19, Z20, the test files; kogany's own template payout path and miner address handling | kogany map §7 | Each read and its row confirmed or corrected in the kogany map | N-2, N-7 |
| V-10 | Falcon spends, `TX_PQCHANNEL` spends and YED transactions, on a PQREADY-only schedule and with all active | Not exercised by the prototype (ycash6 map §9) | Functional tests on ycash6, matched on the other lines | N-2, N-5 |
| V-11 | The existing unit and functional suites against the split, per line | Only two prototype scripts ran; nothing ran on ycash-dd or kogany | The full tier green once on each integration branch after N-2 | N-2 |
| V-12 | `librustzcash6`: an empty height range for PQREADY at a shared height; yew: the later table row wins a height tie | Both marked inference (inventory §5, §6) | A unit test for each | N-1a, C-1 |
| V-13 | The step 2 height cannot be below the end of the development-fund mandate | Inferred (ycash6 map §4e) | The fund output code read on both lines; a start-up rule or a statement that none is needed | N-4, PQ-D12 |
| V-14 | Peer behaviour across the PQREADY boundary: the protocol-version cut-off and the peer preference | Read, not run (ycash6 map §9) | A two-version regtest or devnet run | PQ-D26, X-1 |
| V-15 | How yewd obtains the branch ID from kogany | Not traced (kogany map §3e, §7) | The path read; R-14 holds for it | C-1 |
| V-16 | The fast-testnet chain holds no transparent spend of a post-quantum coinbase coin, and binaries already on that network reject the first one | Inferred (ycash6 map §4e); the reason for the step 1 height | Covered by T-5's listing of coinbase kinds; the step 1 height on that network is set above the tip | X-1 |

### T. Tests, devnet, CI

- **T-1 Tests**. Absorbs Y6-T9, KG-T10, KG-T11. Unit, functional and cross-line parity
  for every N chunk; the boundary matrix: nothing active, PQREADY only, PQREADY + VAULT at one
  height and at separate heights, all three, and each coinbase step on each side of its height.
  The harness holds the PQREADY ID and the activation argument in one place; signers take the
  node's next-block ID (F4); the prototype's two questions become permanent tests (same height
  with an old-binary chain as a release check, separate heights in the full tier); kogany's
  recorded mixed-shape chains get a second recording with PQREADY below Vault (row T11); the
  lint rules that name the branch-ID literals learn the new one (row K80; inventory §5).
  *Acceptance:* the matrix runs on all three lines; a shared vector file is consumed by all
  three; every functional run fails on a skipped test; the stranding test of N-6 runs on ycash6 and kogany; the scripts in the cross-line
  manifest stay byte-identical on both C++ lines, so harness changes land on both in one change
  set (ycash6 map risk 7); a mixed regtest network of ycashd and koganyd follows one chain
  through PQREADY, Vault, step 1, step 2, Yugen and Sapling withdraw-only at separate heights and at shared heights.
- **T-2 Devnet and qualification harness**. The devnet activates the three upgrades in
  either shape of §7; the harness in the workspace `qualify/` covers `upgrade/pqready`.
  *Acceptance:* one command brings up a network in each shape; the role walk mines to each
  address kind and crosses each boundary.
- **T-3 Cost of post-quantum coinbase spends**. Measured, not estimated: a pool-style
  consolidation of coinbase coins with each scheme (FN-DSA-512: 897-byte key + 666-byte
  signature per input; SLH-DSA-SHA2-128s: 32 + 7,856), the fee under the current fee rules, the
  wallet's input limit.
  *Acceptance:* a short report with transaction sizes and fees from a devnet run; it feeds P-1
  and the step 2 gate.
- **T-4 CI**. The integration branch runs CI on push; PR runs as today; one
  full tier on the integration branch after batched merges, never per PR.
  *Acceptance:* `upgrade/pqready` has the tiers `upgrade/yugen` has; the consensus-delta report
  prints for it; no job waits or polls on a billed runner.

- **T-5 Full reindex of the fast-testnet chain**. With PQREADY at
  510,400 (PQ-D9) and the three later heights (step 1, step 2, Sapling withdraw-only) set above
  the tip, the existing fast-testnet chain is validated from genesis.
  *Acceptance:* a full reindex of the fast-testnet chain passes on ycash-dd, ycash6 and kogany
  and ends at the same tip hash on all three; the chain used contains legacy, Sapling and
  post-quantum coinbases, at least one post-quantum coinbase coin shielded under the old rule, a
  Sapling deposit made after the Yugen activation and a prover payout, each named by height in
  the result; the same run with the three heights unset passes;
  the same is done for each other existing testnet before it migrates. The run is niced and
  local, not on a billed runner.
  *Not reconciled:* ycash-dd carries no Yugen, and the fast testnet has Yugen active from
  513,488. "All three node lines" can hold for ycash-dd only up to the block before that height
  unless ycash-dd gains Yugen. The lead architect's criterion is recorded as given; how ycash-dd
  meets it needs a ruling.

### W. Workspace documents

- **W-1 Docs and working rules**.
  *Acceptance:* `docs/mapping.md` gains a section for the split, with a row for each mismatch
  found, cited at the pins; `docs/plans/README.md` lists this plan; the decision records for
  PQ-D1 and for every open decision as it is taken are in this directory; `repos.yaml` moves
  branches of record only on the lead architect's word; **the AGENTS.md amendments below were
  proposed here and applied, with the lead architect's approval, in workspace #91 (2026-12-13)**:

  | AGENTS.md today | Proposed amendment |
  |---|---|
  | Rule 2: `upgrade/vault` is the line being built | `upgrade/pqready` becomes the line being built; `upgrade/vault` and `upgrade/yugen` as PQ-D21 decides |
  | Rule 3: new opcodes "are gated on the Vault branch ID (`UPGRADE_VAULT`)" | `OP_CHECKPQSIG` is gated on PQREADY; the set opcodes and `OP_CHECKSEQUENCEVERIFY` stay on VAULT; never 0xbb–0xbf stands |
  | "Both lines carry the same branch ID (`0x6d5b7a31`)" | three branch IDs, the same on every line |
  | Client rules: "the new branch ID `0x6d5b7a31` for signing or verifying" | the branch ID active at the height, of three |
  | Rule 2, the pool paragraph: `getcoinbasetemplatefor` "so that a pool can pay a Sapling or post-quantum miner" | under step 2, a post-quantum miner only; the node's step 2 signal is part of the pool's interface |
  | Rule 6: the post-quantum prefixes | add which upgrade activates them (PQREADY) |
  | The librustzcash6 paragraph (`NetworkUpgrade::Vault` / `BranchId::Vault`) | add `PqReady` |
  | Release line numbering | as PQ-D16 decides |
  | Rule 4, rule 7, rule 8, the consensus review gate, the shared-defect rule | stand, unchanged |

- **W-2 Amend the documents that state D-Q-10 and the one-upgrade order**. PQ-D1
  reverses quantum plan decision D-Q-10. **Nothing is edited by this plan**; the list below is
  the work package, taken from inventory §14 (line numbers there are at workspace
  `origin/upgrade/vault` @ `b6605ac`).

  | Document | Sections to amend |
  |---|---|
  | `docs/plans/yellowback-quantum-plan.md` | the execution status and its line "No `librustzcash6` branch (no new branch ID)"; §1; §2 decisions **D-Q-10** (reversed) and D-Q-2 (Falcon "from the vault activation"); §4.1, §4.3, §4.8 ("ride `UPGRADE_VAULT`: no new upgrade"); §7; §9 |
  | `docs/plans/yellowback-quantum-spec.md` | the header block; R-A1..R-A4 (R-A3 must also bind PQREADY); §2.1; §4.1; §5.2 (where the flags are assembled); a new section for the two-step coinbase rule and the shielding exemption |
  | `docs/plans/yellowback-upgrade-plan.md` | execution status rows P2, P4, devnet and clients, CI/CD; §8; §12; §15.0 decisions U-9..U-20; §15.1; §15.2; §15.5; §15.10 |
  | `docs/plans/beta3/getcoinbasetemplatefor.md` | §3.1, §4.4, §5.1, §7 error 8, §8.1 and D-6, §9, §11, §12 |
  | `docs/plans/role-pool-regtest-plan.md` | §6 and the miner address kinds |
  | `docs/plans/kogany/kogany-yellowback-plan.md` | §0 decisions ("Vault between Canopy and Nu5", "Vault stays v4"); §1.2; §2.1, §2.3, §2.4; waves W2, W3, W5, W8; S1; §9 findings log; §10 |
  | `docs/plans/yellowback-testnet-plan.md`, `yellowback-testnet-shadow-fork-plan.md` | the networks and their heights; the per-network branch IDs; the upgrade index order; the stage-aware release rules §5.1 |
  | `docs/plans/yellowback-wallet-plan.md`, `x402-agent-payments-plan.md`, `chain-viz-plan.md` | no line names the order; re-read their "client update" paragraphs once AGENTS.md rule 2 changes |
  | `docs/plans/yellowback-quantum-attestors-design.md`, `docs/plans/explorer/explorer-plan.md`, `docs/plans/beta3/value-pools.md` | a few lines each tie post-quantum to the Vault height. The kogany surveys are records and are not amended |
  | `docs/mapping.md` | §2 (the `OP_CHECKPQSIG` row), §16, §17, §19, §22 (split into PQREADY and VAULT rows), §24, and a new section for the split |
  | `AGENTS.md`, `README.md`, `releases/README.md` | as the W-1 table; the components table; the `testnet:` schema |
  | Generated copies | not hand-edited: `make spec` after the plans change |

  *Acceptance:* every section in the table either carries the three-upgrade order or a dated note
  that points to this plan; D-Q-10 is marked reversed with the date and a link to PQ-D1's
  record; `docs/spec/yellowback-risk-profile.md` is confirmed to need no change (the inventory
  found none); `make spec-check` passes; no document says the vault upgrade carries the
  signatures; public pages keep the plain, positive tone and say nowhere that Sapling is unsafe
  today.

### X. Testnet migration

- **X-1 Testnets** (no reset, PQ-D9). The public testnets move to
  `upgrade/pqready` binaries. On the fast testnet PQREADY is 510,400; step 1, step 2 and Sapling
  withdraw-only are staged above the tip (PQ-D29: step 1 about one day of blocks above the tip at
  deployment, step 2 about one week of blocks after it, withdraw-only after step 2), compiled
  into both live nodes and announced. The fast testnet already has YUGEN active; under PQ-D13 its
  Sapling-withdraw-only height is a parameter of its own and never below step 2, so no mined
  block is affected.
  *Acceptance:* a written runbook before any node is touched; on each existing testnet the
  step 2 height, when it is set, is above that chain's tip at the time, and T-5 has passed for
  that chain; every node line stays in
  consensus across the move, checked by tip hash on each line; pools, explorer, light-wallet
  server and hosted wallet work after it; if the shape needs a reset or a new network, the
  runbook says what users lose and how they are told; snapshot bundles are republished if the
  chain changes.

### P. Pool outreach

- **P-1 Pool outreach** (scope per PQ-D17). The measurement found 32 distinct miner
  payout addresses in the last 100,000 blocks, the top ten at 99.81%.
  *Acceptance:* a plain, positive note for miners and pools (what changes at step 1: nothing
  unless they choose; what changes at step 2; how to make a post-quantum payout address; what
  a spend costs, from T-3); a record of which operators were reached and what each needs,
  without naming any operator in a public repository unless they agree; provers and the development fund are told they need post-quantum payout addresses before
  step 2 (PQ-D11, PQ-D12); the input-cost question of the coinbase record is answered with their
  input; the result is an input to the step 2 gate.

## 9. Review and the shared-defect rule

**The consensus review gate.** Every changed line under `src/consensus/`, `src/script/`,
`main.cpp` and `src/primitives/` on the C++ lines, and the corresponding consensus crates in
kogany and the common fork, is reviewed by two people independent of the author. The PR body
carries the four-part check (AGENTS.md rule 4) and the in-tier ladder answer: which rung, and why
a lower one will not do. A consensus PR without them is rejected at the gate. Where DigiByte has
no analogue, as for the coinbase rule, the PR says so and fills the check against the Ycash or
Zcash rule it changes.

| Chunk | Why | Reviews |
|---|---|---|
| S-1 | Defines the rules the others implement | Two independent |
| N-0 | Fixes the constants every line must share | One independent per line |
| N-1, N-2 | Which upgrade switches signature validity on | Two independent, four-part check |
| N-3, N-4 | Which coinbase transactions and coinbase spends are valid | Two independent, four-part check, vectors read line by line |
| N-5, N-6 | Regating of the vault rules, the YED module and Yugen; Sapling withdraw-only | Two independent, four-part check |
| N-8 | Sets heights and the rules a release is refused by | One independent, the fast-testnet height read against the chain |
| N-7 | Builds the transaction that pays miners | One independent plus the coordinator's own, the exact-amount tests read line by line |
| C-1 (signing paths) | A client that signs for the wrong branch ID loses nothing but fails; one that verifies wrongly can accept a bad payment | One independent per repository |

**The shared-defect rule.** A rule change is one change on every node line. An N chunk is
merged on ycash-dd, ycash6 and kogany together, with `librustzcash6` and the common fork in the
same change set where they implement the layer, and it is not done until the cross-line parity
tests (T-1) pass on the merged tips. A defect found on one line during this plan is checked on
the others before its fix merges anywhere.

## 10. Gates before any mainnet height

None of the three upgrades, and not step 2, gets a mainnet height until every gate that applies
to it is passed and recorded in §2. The heights are set by the gate-passing release, as on the
vault line.

| # | Gate | Applies to |
|---|---|---|
| G-1 | All decisions the upgrade depends on are taken and have decision records | each |
| G-2 | Every consensus chunk of the upgrade passed the consensus review gate on every line | each |
| G-3 | The boundary matrix (T-1) is green on all three lines at the release commits, and one full test tier ran on each integration branch | each |
| G-4 | The upgrade's boundary was crossed on a public testnet with all three node lines in consensus, or the PQ-D9 record says why regtest and devnet coverage stands in for it | each |
| G-5 | An external review of the post-quantum signature integration, findings closed or accepted in writing by the lead architect | PQREADY |
| G-6 | Node operators and the listed exchanges have upgraded, to the adoption bar the vault plan uses | each |
| G-7 | The vault line's own gates (the upgrade plan and the hardening plan) | VAULT and arming |
| G-8 | Yugen's own gates | YUGEN |
| G-13 | The step 2 height is set and is at or below the withdraw-only height; the stranding test (N-6) is green on ycash6 and kogany | Sapling withdraw-only |
| G-9 | Pool outreach (P-1) done; operators mining a stated share of recent blocks have confirmed they can pay to and spend from post-quantum addresses; T-3 shows ordinary payouts are practical | step 2 |
| G-12 | The step 2 height is above the tip of the network it is set on, and the grace period it leaves is the one agreed with pools (P-1) | step 2 |
| G-10 | PQ-D11 and PQ-D12 implemented; a post-quantum payout address exists for every party a step 2 coinbase pays: miners, provers and the fund; bundler and prover payout registration accepts post-quantum payees | step 2 |
| G-11 | Release notes and the miner note are final, plain and positive; no page says or implies that Sapling is unsafe today | each |

The share in G-9 and the adoption bar in G-6 are numbers the lead architect sets (PQ-D10,
PQ-D17).

## 11. Risks

| Risk | What limits it |
|---|---|
| A gate is moved wrongly and a rule switches on with the wrong upgrade | R-1 and R-2 as tests; the boundary matrix; two reviews per moved gate |
| The three lines disagree at a boundary | One change set per rule; shared vectors; parity tests on merged tips |
| An upstream Zakura sync restores shield-first for post-quantum coinbase in kogany | PQ-D20; a parity test that fails if it happens |
| Step 2 is set before pools can follow, or at a height that cuts off mined blocks | G-9, G-12; the height is unset by default, unset means never enforced, and the release workflow refuses to invent it; T-5 |
| Coins stranded between the coinbase rules and Sapling withdraw-only | PQ-D13: the ordering of heights is a start-up refusal on every line; G-13 |
| A prover or the fund has no post-quantum payout address when step 2 arrives | PQ-D11, PQ-D12: no exception exists, so the payment would stop or the block would be invalid; G-10; P-1 covers provers and the fund as well as pools |
| Existing testnets fork or stall during migration | X-1 runbook; tip-hash checks per line |
| The maps find a dependency that makes a clean PQREADY-only node expensive | They did not: the split is mechanical in the node apart from the coinbase rule (ycash6 map §1). The crate forks are the one hard ordering constraint (F1) |
| The fast testnet is given a PQREADY height other than 510,400 | F2: any other value splits the chain at once. N-8 pins it in a parameter test on each line; T-5 before X-1 |
| `librustzcash6` and `zakura-common-ycash` drift, or a consumer is left on an old pin | N-1a lands both in one change set; under distinct heights an old pin computes the wrong ID between the two heights (inventory §5) |
| Same-height semantics differ between the C++ lines and kogany | N-0 fixes them in writing; V-6; the mixed-network parity test in T-1 |
| A production flag set is missed when `OP_CHECKPQSIG` gets its own flag | The implementation does not accept either flag as the prototype did; the BOTH-class list in the ycash6 map Appendix A is the checklist; N-2's signing tests |
| Step 2 silently breaks a coinbase producer (record-run payees, a pool on legacy or Sapling payouts, the node's own miner) | §4.4; V-4; N-7; G-9, G-10 |
| Wave 1 is built partly to proposals the lead architect has not taken (PQ-D14, PQ-D23..PQ-D25) | Local branches only, nothing pushed until two reviews and passing tests (PQ-D21); the affected values are constants named in N-0 |

## 12. Inputs and references

- [Decision record: coinbase to post-quantum addresses](decision-coinbase-to-pq-2026-12-12.md).
- The three map reports named at the top (done; untracked, internal), and the prototype run logs
  under `reports/pqready-split-ycash6-logs-2026-12-12/`.
- `reports/mainnet-coinbase-address-types-2026-12-12.md` and
  `reports/zakura-nu8-bonsai-comparison-2026-12-11.md` (internal).
- [`../yellowback-upgrade-plan.md`](../yellowback-upgrade-plan.md): the vault upgrade, its
  status block, the consensus review gate (§7 G-9, §9) and the tier statement (§10).
- [`../yellowback-quantum-plan.md`](../yellowback-quantum-plan.md) and
  [`../yellowback-quantum-spec.md`](../yellowback-quantum-spec.md): the two schemes and the
  addresses as built; D-Q-10, which PQ-D1 reverses (W-2).
- [`../beta3/beta3-plan.md`](../beta3/beta3-plan.md): the run format this plan reuses.
- ycash6 `doc/yugen-node.md` on `upgrade/yugen`: Yugen's node decisions.

## 13. Where the reports disagree, or one corrects another

Listed so that no difference is settled by silence. Each has a task or a decision.

| # | Point | What each report says | Handling |
|---|---|---|---|
| 1 | Are prover payouts coinbase outputs? | kogany map §3c: yes, at payee scripts not restricted to post-quantum. ycash6 map §4c: covers the price tag and the fee payees only; the record run was not read. Inventory §11: "fee payees are not coinbase outputs", marked not verified in the node | V-4, to size the work; PQ-D11 is decided (no exception) |
| 2 | `upgrades` at a shared height | ycash6 map §5.1: ycashd lists both PQREADY and Vault. kogany map §3e: kogany omits a collapsed upgrade, and "whether ycashd lists it was not checked". Inventory §1: same height is safe for clients only if the nodes keep reporting the Vault entry with the same height | V-6; PQ-D27; R-15 |
| 3 | "Vault set, PQREADY unset" | kogany map §4 item 3: under the fallback it means PQREADY at Vault's height, on every network. ycash6 map Y6-T2: decide between back-fill on regtest and refusal. Inventory §3 item 5: a node design choice | PQ-D23 (proposed): implied on regtest, refused elsewhere; kogany refuses where the configuration is read |
| 4 | Step 1's gate | kogany map §3c and KG-T6: "from PQREADY". ycash6 map §4e and Y6-T5: a step 1 height parameter. kogany map §6 risk 2 names the same hazard without choosing | PQ-D22 (decided): own height; N-3 "Reconciled" |
| 5 | Can a legacy coinbase coin reach Yugen? | kogany map §3d: bundle deposits refuse coinbase coins, the leaf path was not read, so the coin is unspendable from YUGEN unless carved out. Coinbase record §2 (from the ycash6 node document): coinbase coins deposit by a leaf. ycash6 map: withdraw-only not mapped | No longer decides anything: PQ-D13 removes the dependency on any deposit path. V-5 and M-4 remain as tasks |
| 6 | Do the clients sign with a compiled Vault ID? | ycash6 map F4: expected in YEW, x402 and hawkeye (inferred, not read). Inventory §6..§10 (read): true for the YEW core; not for yewd, hawkeye or the x402 TypeScript and Python paths | The inventory is the authority; C-1 table |
| 7 | Is an `rpcversion` step due? | ycash6 map §4d: inferred yes, by the precedent of version 10. Inventory §9, §10: "only if the split bumps". kogany map row K73: move with the C++ lines | PQ-D16 decided: 14 on all three lines |
| 8 | Peer protocol version | ycash6 map §4d: inferred, the version should rise per upgrade. Inventory §4: "decide which upgrade owns 270200". kogany map row K62: needs ycashd's value | PQ-D26 decided: 270200, raised with step 2; V-14 |
| 9 | The lower bound of the step 2 height | Revision 1 of this plan: at or below PQREADY's height is refused. kogany map §3c: "at or above PQREADY". ycash6 map §4e: not below PQREADY, and (inferred) not below the end of the fund mandate | S-1 states it; V-13 |
| 10 | Whether CSV and BIP68 move | Inventory §4: a design question. Both node maps: they stay with VAULT | PQ-D24 (decided 2026-12-13); no conflict remains |
| 11 | The crate a wallet needs | kogany map §3e: yew converts the ID with `librustzcash6`, not the common fork. Inventory §6, §7: the same. ycash6 map risk 1: names `librustzcash6` first | Agreement; both crates in N-1a |
| 12 | The scope of "nothing was run" | The ycash6 map rests on regtest runs for Q1 and Q2 and on code for the rest; the kogany map and the inventory ran nothing | §7.3; V-1..V-3, V-10, V-11 |

## 14. What revisions 2 and 3 could not fill or reconcile

- **N-6 on ycash6.** The ycash6 map did not map Sapling withdraw-only (Y6-T10). M-4 is the task.
- **N-5's "not armed" part.** It has no content until PQ-D19 says what "armed" means.
- **The slow profile's PQREADY branch ID**: allocated in the merged slot work; the collision check
  of §15 covers it with `0x50515231`.
- **The minimum gap between two activation heights** on a public network: S-1.
- **wyec** was not read by the inventory. The common fork was not read by the inventory either,
  and is covered by the kogany map.
- **T-5 on ycash-dd.** The acceptance criterion names all three node lines; ycash-dd has no
  Yugen and the fast testnet has Yugen from 513,488 (noted under T-5).
- **Withdraw-only below the Yugen height.** Not allowed: refused at start-up (decided 2026-12-13, §4.3).

## 15. Release checklist (6.25.0-beta6)

The release that carries PQREADY to the fast testnet (PQ-D16). Each item is checked and recorded
in §2 before the tag; none of them sets a mainnet height.

| # | Item | Acceptance |
|---|---|---|
| RC-1 | **Step 1 sits far enough above the fast-testnet tip** | The step 1 height is chosen so that every node on the fast testnet, and every snapshot bundle the testnet publishes, restarts on the new build before the chain reaches it (PQ-D29 stages it about one day of blocks above the tip at deployment). The release notes say that a node first started on the new build after step 1 has passed must rebuild its chain state (ycashd `-reindex`; kogany: delete the state cache and sync again), because the heights record would otherwise refuse it |
| RC-2 | **The step heights are compiled in on both live nodes** | Step 1, step 2 and Sapling withdraw-only for the fast testnet are in kogany's default testnet parameters and in ycashd's fast-testnet chain parameters, equal on both; ycash-dd carries the two step heights too (#243) but no W, which the comparison skips for it; the cross-line parameter comparison passes with the values; regtest-only flags are not the way they are set |
| RC-3 | **The peer protocol version is raised with the coinbase steps** | The release that sets the step heights raises the minimum peer protocol version from 270200 on all three lines, with the same value and the same height (PQ-D26); a release that sets no step leaves it at 270200. **6.25.0-beta6:** 270300 on the fast testnet only, from step 1 (525,856), in `nPQCoinbaseProtocolVersion` / `PQ_COINBASE_PROTOCOL_VERSION` on ycash6, ycash-dd and kogany; the cross-line parameter comparison checks the key on all three lines; mainnet stays 270200 |
| RC-4 | **A non-post-quantum `-mineraddress` is refused once the next block is at step 2** | A node started with a P2PKH, P2SH or Sapling `-mineraddress` refuses to start when the next block's height is at or above step 2, with the message the contract names, on ycashd and koganyd; before that height it starts and refuses only the template at step 2. A test shows each case on each live node. The release notes tell node operators that a node with a non-post-quantum `-mineraddress` cannot start once the next block is at step 2 |
| RC-5 | **Branch ID collision check** | `0x50515231` and the slow profile's PQREADY ID are compared with the branch IDs of Zcash, Ycash and the other Zcash-family chains, every network magic and every shadow ID in the three lines; the result is recorded in this plan. **Still owed** |
| RC-6 | **A real fast-testnet sync through 510,400** | A node on the release build syncs the existing fast-testnet chain from genesis through 510,400 and on to the tip, on ycash6 and on kogany, ending on the tip hash the running network reports (the chain-level half of T-5). **Still owed**: the evidence so far is regtest (Q1) and the mixed regtest run |
| RC-7 | **`rpcversion` 14 everywhere** | ycash6, kogany and ycash-dd report 14; `make spec-check` passes against the release commits (a node whose `doc/yellowback-rpc.md` title still says 11 for its CI's pinned generator is read as the line its `YELLOWBACK_RPC_VERSION` reports: the bridge in `scripts/extract_spec.py`); every client in the release train accepts 14. ycash-dd's move (#240) sets its title to 14; its `doc/pqready.md` must then say "`rpcversion` is **14**" (the guide's own text, and the documents' fallback where a check has no `src/rpc`), and lightwalletd's fixture `testdata/yellowback/contract.json`, which follows ycash-dd's contract, must move to 14 in the same window, or `spec-copies` on `upgrade/pqready` fails |
| RC-7a | **The lightwalletd image that accepts `rpcversion` 14** | It is deployed before or together with the 6.25 nodes on every network that runs it, so the light-wallet service never meets a node it refuses |
| RC-7b | **ycash-infra's image workflows** | They accept `upgrade/pqready` and the v6.25.x versions before any image of this release is built |
| RC-8 | **The release train** | `releases/v6.25.0-beta6.yaml` has every placeholder filled with a merged commit on `upgrade/pqready` and `scripts/release-train.py check --online` passes (from 6.25 it looks for the commits on `upgrade/pqready`) |
| RC-9 | **Public texts** | Release notes and the two miner guides say: no PQREADY height on mainnet; no step 1 or step 2 height on any public network before this release; the fast testnet's staged heights as compiled; Sapling is safe today; nothing implies otherwise (G-11) |
| RC-10 | **After the release** | `upgrade/pqready` becomes the GitHub default branch in every repository and the branch `repos.yaml` records (PQ-D21; AGENTS.md already names it, 2026-12-13); `upgrade/yugen` and `upgrade/vault` are kept as records |
| RC-11 | **The withdraw-only height ships in a mandatory release well before W** | W has no branch ID (PQ-D13 record): a node without it accepts a block at or above W that holds a Sapling deposit and keeps relaying deposits. W is compiled into a release that every node and miner on the network is told to run, well before the chain reaches W, together with step 2 as planned; the release notes say it is mandatory |
| RC-12 | **Nodes upgraded after W rebuild their chain state** | The release notes say that a node first started on a release with W after its chain has passed W refuses to start until it rebuilds: ycashd `-reindex` (`-reindex-chainstate` is not enough, it does not run the contextual checks again); kogany: delete the state cache and sync again |
| RC-13 | **YEW and lightwalletd images go out before or with the 6.25 nodes** | The YEW (yewd and web) and lightwalletd images that accept `rpcversion` 14 are deployed before or together with the 6.25 nodes on every network that runs them; older images refuse a node that reports 14 (RC-7a covers lightwalletd's image; this item adds YEW) |
| RC-14 | **koganyd for the fast testnet is built with the `yugen` feature** | The koganyd release binary and image for the fast testnet are built with the `yugen` cargo feature, since YUGEN is active there; the build log or the binary's version output shows it |
| RC-15 | **The yew hosted devnet job has a fresh ycash-dd artefact** | Before yew's hosted devnet job is relied on for the release, a push run of ycash-dd's `upgrade/pqready` CI less than three days old exists, so the job finds the artefact it downloads |
| RC-16 | **YecWallet and YEW hide shielding into Sapling from W** (client follow-up) | From the withdraw-only height (`getblockchaininfo.saplingWithdrawOnly.nextblock` on the node; YEW from its configuration or a new field) the wallets no longer offer shielding into Sapling, a transparent send to a Sapling address or YecWallet's Auto-shield, and show a notice before W. W ships in this release (535,072 on the fast testnet), so from that height these actions fail with the node's named refusal until the wallets change. The release notes say so for YecWallet and YEW users; hiding the actions is a client follow-up and does not hold the release |
